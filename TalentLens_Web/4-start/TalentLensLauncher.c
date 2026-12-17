typedef unsigned char BYTE;
typedef unsigned short WORD;
typedef unsigned long DWORD;
typedef unsigned long long QWORD;
typedef unsigned short WCHAR;
typedef int BOOL;
typedef void *HANDLE;
typedef void *LPVOID;

typedef struct {
    DWORD cb;
    WCHAR *lpReserved;
    WCHAR *lpDesktop;
    WCHAR *lpTitle;
    DWORD dwX;
    DWORD dwY;
    DWORD dwXSize;
    DWORD dwYSize;
    DWORD dwXCountChars;
    DWORD dwYCountChars;
    DWORD dwFillAttribute;
    DWORD dwFlags;
    WORD wShowWindow;
    WORD cbReserved2;
    BYTE *lpReserved2;
    HANDLE hStdInput;
    HANDLE hStdOutput;
    HANDLE hStdError;
} STARTUPINFOW;

typedef struct {
    HANDLE hProcess;
    HANDLE hThread;
    DWORD dwProcessId;
    DWORD dwThreadId;
} PROCESS_INFORMATION;

typedef DWORD (*GET_MODULE_FILE_NAME_W)(HANDLE, WCHAR *, DWORD);
typedef BOOL (*CREATE_PROCESS_W)(
    WCHAR *,
    WCHAR *,
    LPVOID,
    LPVOID,
    BOOL,
    DWORD,
    LPVOID,
    WCHAR *,
    STARTUPINFOW *,
    PROCESS_INFORMATION *
);

#define CREATE_NEW_CONSOLE 0x00000010
#define STARTF_USESHOWWINDOW 0x00000001
#define SW_SHOWNORMAL 1

static void *get_peb(void) {
    // 取到 Windows 进程环境块。
    void *peb;
    __asm__ volatile ("movq %%gs:0x60, %0" : "=r"(peb));
    return peb;
}

static int same_char(WCHAR value, char target) {
    if (value >= 'a' && value <= 'z') {
        value = (WCHAR)(value - 32);
    }

    if (target >= 'a' && target <= 'z') {
        target = (char)(target - 32);
    }

    return value == (WCHAR)target;
}

static int same_module_name(const WCHAR *wide_name, const char *name, WORD byte_length) {
    // 按名称查找模块时忽略英文字母大小写。
    WORD length = (WORD)(byte_length / 2);
    WORD index = 0;

    while (name[index] && index < length) {
        if (!same_char(wide_name[index], name[index])) {
            return 0;
        }
        index++;
    }

    return name[index] == 0 && index == length;
}

static void *find_module(const char *wanted_name) {
    // 沿着已加载模块的链表查找指定 DLL。
    BYTE *peb = (BYTE *)get_peb();
    BYTE *loader = *(BYTE **)(peb + 0x18);
    BYTE *head = loader + 0x20;
    BYTE *link = *(BYTE **)head;

    while (link != head) {
        BYTE *entry = link - 0x10;
        void *base = *(void **)(entry + 0x30);
        WORD name_length = *(WORD *)(entry + 0x58);
        WCHAR *name_buffer = *(WCHAR **)(entry + 0x60);

        if (name_buffer && same_module_name(name_buffer, wanted_name, name_length)) {
            return base;
        }

        link = *(BYTE **)link;
    }

    return (void *)0;
}

static int same_ascii(const char *left, const char *right) {
    while (*left && *right) {
        if (*left != *right) {
            return 0;
        }
        left++;
        right++;
    }

    return *left == 0 && *right == 0;
}

static void *find_export(void *module, const char *wanted_name) {
    // 从模块的导出表中定位所需的函数地址。
    BYTE *base = (BYTE *)module;
    DWORD pe_offset = *(DWORD *)(base + 0x3c);
    BYTE *optional_header = base + pe_offset + 24;
    DWORD export_rva = *(DWORD *)(optional_header + 112);
    DWORD export_size = *(DWORD *)(optional_header + 116);

    if (!export_rva) {
        return (void *)0;
    }

    BYTE *directory = base + export_rva;
    DWORD name_count = *(DWORD *)(directory + 24);
    DWORD functions_rva = *(DWORD *)(directory + 28);
    DWORD names_rva = *(DWORD *)(directory + 32);
    DWORD ordinals_rva = *(DWORD *)(directory + 36);
    DWORD *functions = (DWORD *)(base + functions_rva);
    DWORD *names = (DWORD *)(base + names_rva);
    WORD *ordinals = (WORD *)(base + ordinals_rva);

    for (DWORD index = 0; index < name_count; index++) {
        const char *name = (const char *)(base + names[index]);

        if (same_ascii(name, wanted_name)) {
            WORD ordinal = ordinals[index];
            DWORD function_rva = functions[ordinal];

            if (function_rva >= export_rva &&
                function_rva < export_rva + export_size) {
                return (void *)0;
            }

            return base + function_rva;
        }
    }

    return (void *)0;
}

static int copy_wide(WCHAR *target, int offset, const WCHAR *source) {
    // 复制路径或命令到指定位置，返回下一处写入下标。
    int index = 0;

    while (source[index]) {
        target[offset + index] = source[index];
        index++;
    }

    target[offset + index] = 0;
    return offset + index;
}

static int append_wide(WCHAR *target, int offset, const WCHAR *source) {
    int index = 0;

    while (source[index]) {
        target[offset + index] = source[index];
        index++;
    }

    target[offset + index] = 0;
    return offset + index;
}

static int append_path(WCHAR *target, int offset, const WCHAR *root) {
    int index = 0;

    while (root[index]) {
        target[offset + index] = root[index];
        index++;
    }

    return offset + index;
}

void entry(void) {
    // 根据启动器的位置找到项目根目录，再启动 Python 服务。
    void *kernel_base = find_module("KERNELBASE.DLL");

    if (!kernel_base) {
        return;
    }

    GET_MODULE_FILE_NAME_W get_file_name =
        (GET_MODULE_FILE_NAME_W)find_export(kernel_base, "GetModuleFileNameW");
    CREATE_PROCESS_W create_process =
        (CREATE_PROCESS_W)find_export(kernel_base, "CreateProcessW");

    if (!get_file_name || !create_process) {
        return;
    }

    WCHAR executable_path[260];
    DWORD path_length = get_file_name((HANDLE)0, executable_path, 259);

    if (!path_length || path_length >= 259) {
        return;
    }

    executable_path[path_length] = 0;

    int index = (int)path_length;

    while (index > 0 && executable_path[index - 1] != '\\' && executable_path[index - 1] != '/') {
        index--;
    }

    if (index > 0) {
        executable_path[index - 1] = 0;
    }

    index--;

    while (index > 0 && executable_path[index - 1] != '\\' && executable_path[index - 1] != '/') {
        index--;
    }

    if (index > 0) {
        executable_path[index - 1] = 0;
    }

    WCHAR project_root[260];
    int root_length = 0;

    while (executable_path[root_length]) {
        project_root[root_length] = executable_path[root_length];
        root_length++;
    }

    project_root[root_length] = 0;

    // 优先使用 py，失败时尝试 python。
    WCHAR command_line[1024];
    int command_length = 0;

    command_length = copy_wide(command_line, command_length, L"cmd.exe /k py -3 \"");
    command_length = append_path(command_line, command_length, project_root);
    command_length = append_wide(command_line, command_length, L"\\3-back\\server.py\" --port 8765 || python \"");
    command_length = append_path(command_line, command_length, project_root);
    command_length = append_wide(command_line, command_length, L"\\3-back\\server.py\" --port 8765");

    STARTUPINFOW startup;
    PROCESS_INFORMATION process;

    BYTE *startup_bytes = (BYTE *)&startup;
    BYTE *process_bytes = (BYTE *)&process;

    for (DWORD i = 0; i < sizeof(startup); i++) {
        startup_bytes[i] = 0;
    }

    for (DWORD i = 0; i < sizeof(process); i++) {
        process_bytes[i] = 0;
    }

    startup.cb = sizeof(STARTUPINFOW);
    startup.dwFlags = STARTF_USESHOWWINDOW;
    startup.wShowWindow = SW_SHOWNORMAL;

    create_process(
        (WCHAR *)0,
        command_line,
        (LPVOID)0,
        (LPVOID)0,
        0,
        CREATE_NEW_CONSOLE,
        (LPVOID)0,
        project_root,
        &startup,
        &process
    );
}
