// TalentLens 前端交互

const state = {
    user: null,
    module: "overview",
    action: "summary",
    candidates: [],
    jobs: [],
    results: [],
    metrics: [],
    users: [],
    demo_status: null,
    dashboard: {},
    profile: "general",
    search: "",
    metric_side: "all",
    selected_candidate_id: "",
    selected_job_id: "",
    selected_result_id: "",
    selected_result_detail: null,
    editing_record: null,
    latest_result: null,
    hard_result: null,
    batch_result: null,
    persona: "hr",
    captcha: {
        login: "",
        register: ""
    }
};

const module_config = [
    {
        id: "overview",
        name: "工作总览",
        icon: "⌂",
        desc: "查看人才、岗位、匹配结果和当前工作状态。",
        actions: [
            ["summary", "系统概况"],
            ["recent", "最近分析"],
            ["flow", "使用流程"]
        ]
    },
    {
        id: "candidates",
        name: "人才档案",
        icon: "◎",
        desc: "维护候选人的能力、经历、成果证据与工作偏好。",
        actions: [
            ["list", "人才列表"],
            ["create", "新增人才"],
            ["import", "导入资料"]
        ]
    },
    {
        id: "jobs",
        name: "岗位管理",
        icon: "▤",
        desc: "定义岗位职责、必备技能、工作条件与组织供给。",
        actions: [
            ["list", "岗位列表"],
            ["create", "新增岗位"],
            ["import", "导入岗位"]
        ]
    },
    {
        id: "matching",
        name: "双向匹配",
        icon: "⇄",
        desc: "同时评估候选人适配岗位，以及岗位适配候选人的程度。",
        actions: [
            ["single", "单组匹配"],
            ["latest", "最近匹配结果"],
            ["reassess", "补证重评"]
        ]
    },
    {
        id: "metrics",
        name: "80项指标体系",
        icon: "◈",
        desc: "查看岗位方42项指标和求职者38项指标。",
        actions: [
            ["all", "全部指标"],
            ["recruiter", "岗位方视角"],
            ["candidate", "求职者视角"]
        ]
    },
    {
        id: "hard",
        name: "硬条件核验",
        icon: "✓",
        desc: "对必备技能、最低经验和学历等硬条件进行三态核验。",
        actions: [
            ["verify", "开始核验"],
            ["explain", "核验规则"]
        ]
    },
    {
        id: "batch",
        name: "批量匹配排序",
        icon: "≋",
        desc: "针对同一岗位批量计算候选人结果，仅对达标结果排序。",
        actions: [
            ["run", "批量分析"],
            ["ranked", "排序结果"]
        ]
    },
    {
        id: "reports",
        name: "评价分析报告",
        icon: "▧",
        desc: "查看匹配记录，生成招聘、求职者、面试官和人才管理者报告。",
        actions: [
            ["saved", "历史报告"],
            ["persona", "角色化报告"]
        ]
    },
    {
        id: "users",
        name: "用户信息管理",
        icon: "♙",
        desc: "管理个人账号、密码；管理员可以管理其他用户账号。",
        actions: [
            ["profile", "我的账号"],
            ["password", "修改密码"]
        ]
    }
];

const module_map = Object.fromEntries(
    module_config.map(item => [item.id, item])
);

const $ = selector => document.querySelector(selector);

const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
}[char]));

const edit_value = value => {
    if (value === null || value === undefined || value === "") {
        return "";
    }

    if (Array.isArray(value)) {
        return value.map(item => {
            if (typeof item === "object" && item !== null) {
                return item.name || JSON.stringify(item);
            }
            return item;
        }).join("、");
    }

    if (typeof value === "object") {
        return JSON.stringify(value);
    }

    return String(value);
};

const show_value = value => {
    if (value === null || value === undefined || value === "") {
        return "—";
    }

    if (Array.isArray(value)) {
        return value.map(item => {
            if (typeof item === "object" && item !== null) {
                return item.name || JSON.stringify(item);
            }
            return item;
        }).join("、");
    }

    if (typeof value === "object") {
        return JSON.stringify(value);
    }

    return String(value);
};

const split_list = value => String(value || "")
    .split(/[、,，;\n\r]+/)
    .map(item => item.trim())
    .filter(Boolean);

const number_value = value => {
    if (value === "" || value === null || value === undefined) {
        return null;
    }

    const number = Number(value);
    return Number.isFinite(number) ? number : null;
};

const status_names = {
    ready_for_review: "可进入人工复核",
    insufficient_data: "资料不足",
    hard_requirement_unverified: "硬条件待核验",
    hard_failure: "硬条件不符"
};

function toast(message) {
    // 提示信息显示一会儿就收起，连续操作时重置计时器。
    const node = $("#toast");
    node.textContent = message;
    node.classList.add("show");

    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => {
        node.classList.remove("show");
    }, 2600);
}

async function api(url, options = {}) {
    // 所有业务请求都走这里，会话随浏览器请求一起发送。
    const headers = {
        ...(options.headers || {})
    };

    if (options.body && !headers["Content-Type"]) {
        headers["Content-Type"] = "application/json";
    }

    // 同源请求自动带上本地会话 Cookie。
    const response = await fetch(url, {
        credentials: "same-origin",
        ...options,
        headers
    });

    const content_type = response.headers.get("Content-Type") || "";

    if (content_type.includes("application/json")) {
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "请求失败");
        }

        return data;
    }

    if (!response.ok) {
        throw new Error("请求失败，请检查本地服务。");
    }

    return response;
}

function set_auth_mode(mode) {
    // 切换登录、注册表单时顺便刷新验证码。
    const is_login = mode === "login";

    document.querySelectorAll("[data-auth-tab]").forEach(button => {
        button.classList.toggle("active", button.dataset.authTab === mode);
    });

    // 两个表单只显示其中一个。
    $("#loginForm").classList.toggle("hidden", !is_login);
    $("#registerForm").classList.toggle("hidden", is_login);
    $("#authTitle").textContent = is_login ? "欢迎回来" : "创建你的账号";
    $("#authDesc").textContent = is_login
        ? "登录后继续使用 TalentLens 工作台"
        : "注册账号后即可开始建立人才与岗位档案";

    load_captcha(mode);
}

async function load_captcha(mode) {
    // 验证码由后端生成，页面只保存对应的编号。
    const image = mode === "login" ? $("#loginCaptcha") : $("#registerCaptcha");

    try {
        const data = await api("/api/auth/captcha");
        // 图片和编号要对应同一份验证码。
        state.captcha[mode] = data.captcha_id;
        image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(data.svg);
    } catch (error) {
        toast("验证码加载失败：" + error.message);
    }
}

function reset_captcha(mode) {
    const input = mode === "login" ? $("#loginCaptchaText") : $("#registerCaptchaText");
    input.value = "";
    load_captcha(mode);
}

async function login_submit(event) {
    // 把表单数据和本次验证码一起提交。
    event.preventDefault();

    const data = {
        username: $("#loginName").value.trim(),
        password: $("#loginPassword").value,
        captcha_id: state.captcha.login,
        captcha: $("#loginCaptchaText").value.trim()
    };

    // 失败时重新取验证码，旧验证码不能重复使用。
    try {
        const result = await api("/api/auth/login", {
            method: "POST",
            body: JSON.stringify(data)
        });

        state.user = result.user;
        await enter_workspace();
        toast("登录成功，欢迎使用 TalentLens。");
    } catch (error) {
        toast(error.message);
        reset_captcha("login");
    }
}

async function register_submit(event) {
    // 先确认两次密码相同，再发注册请求。
    event.preventDefault();

    const password = $("#registerPassword").value;
    const confirm = $("#registerConfirm").value;

    if (password !== confirm) {
        toast("两次输入的密码不一致。");
        return;
    }

    // 两次密码校验通过后再组装注册资料。
    const data = {
        username: $("#registerName").value.trim(),
        display_name: $("#registerDisplay").value.trim(),
        password,
        captcha_id: state.captcha.register,
        captcha: $("#registerCaptchaText").value.trim()
    };

    try {
        const result = await api("/api/auth/register", {
            method: "POST",
            body: JSON.stringify(data)
        });

        state.user = result.user;
        await enter_workspace();
        toast("账号创建成功。");
    } catch (error) {
        toast(error.message);
        reset_captcha("register");
    }
}

async function enter_workspace() {
    // 登录成功后更新账号信息，再加载工作台。
    $("#loginView").classList.add("hidden");
    $("#appView").classList.remove("hidden");

    $("#userName").textContent = state.user.display_name || state.user.username;
    $("#userRole").textContent = state.user.role === "admin" ? "系统管理员" : "普通用户";
    $("#userAvatar").textContent = (state.user.display_name || state.user.username || "U").slice(0, 1).toUpperCase();

    await refresh_data();
    render();
}

async function refresh_data() {
    // 总览接口只返回简要数据，详细报告需要时再取。
    const data = await api("/api/workspace");

    state.candidates = data.candidates || [];
    state.jobs = data.jobs || [];
    state.results = data.results || [];
    state.metrics = data.metrics || [];
    state.dashboard = data.dashboard || {};
    state.users = data.users || [];
    state.demo_status = data.demo_status || null;

    // 刷新后从保存的批次号恢复上一批排序。
    const latest_batch = data.latest_batch;

    if (latest_batch?.batch_id) {
        const batch_rows = state.results.filter(
            item => item.batch_id === latest_batch.batch_id
        );
        const ranked = batch_rows.filter(
            item => item.scores?.status === "ready_for_review"
        );
        ranked.sort((a, b) => (a.rank || 0) - (b.rank || 0));

        state.batch_result = {
            ...latest_batch,
            results: batch_rows,
            ranked,
            needs_review: batch_rows.filter(
                item => item.scores?.status !== "ready_for_review"
            )
        };
    } else {
        state.batch_result = null;
    }

    if (
        state.selected_result_detail
        && !state.results.some(item => item.result_id === state.selected_result_detail.result_id)
    ) {
        state.selected_result_detail = null;
    }

    if (!state.candidates.some(item => item.id === state.selected_candidate_id)) {
        state.selected_candidate_id = state.candidates[0]?.id || "";
    }

    if (!state.jobs.some(item => item.id === state.selected_job_id)) {
        state.selected_job_id = state.jobs[0]?.id || "";
    }

    if (!state.results.some(item => item.result_id === state.selected_result_id)) {
        state.selected_result_id = state.results[0]?.result_id || "";
    }
}

function set_module(module_id) {
    // 换模块后默认进入该模块的第一项操作。
    if (!module_map[module_id]) {
        return;
    }

    state.module = module_id;
    state.action = module_map[module_id].actions[0][0];
    state.search = "";

    if (module_id === "metrics") {
        state.metric_side = "all";
    }

    render();
}

function set_action(action_id) {
    // 操作栏变化时重新绘制当前页面。
    state.action = action_id;
    state.search = "";

    if (state.module === "metrics") {
        state.metric_side = ["all", "recruiter", "candidate"].includes(action_id)
            ? action_id
            : state.metric_side;
    }

    render();

    if (action_id === "password" && state.module === "users") {
        $("#oldPassword")?.focus();
    }

    // 角色报告展示前再读取所选记录的完整字段。
    if (state.module === "reports" && action_id === "persona") {
        if (!state.selected_result_id && state.results.length) {
            state.selected_result_id = state.results[0].result_id;
        }

        load_selected_report_detail();
    }
}

function render_module_list() {
    // 根据当前模块设置菜单选中状态。
    const list = $("#moduleList");

    list.innerHTML = module_config.map(item => {
        let count = "";

        // 只有资料和报告模块显示记录数量。
        if (item.id === "candidates") {
            count = `<span class="module-count">${state.candidates.length}</span>`;
        }

        if (item.id === "jobs") {
            count = `<span class="module-count">${state.jobs.length}</span>`;
        }

        if (item.id === "reports") {
            count = `<span class="module-count">${state.results.length}</span>`;
        }

        return `
            <button class="module-item ${state.module === item.id ? "active" : ""}"
                type="button" data-module="${item.id}" title="${esc(item.name)}">
                <span class="module-icon">${item.icon}</span>
                <span class="module-text">${esc(item.name)}${count}</span>
            </button>
        `;
    }).join("");
}

function current_actions() {
    // 管理入口只放在管理员的操作栏里。
    const config = module_map[state.module];
    const actions = config.actions.map(item => ({
        id: item[0],
        name: item[1]
    }));

    // 管理数据的操作不加入普通用户菜单。
    if (state.module === "users" && state.user?.role === "admin") {
        actions.push({
            id: "user-list",
            name: "用户列表"
        });
        actions.push({
            id: "user-create",
            name: "新增用户"
        });
        actions.push({
            id: "demo-data",
            name: "演示数据管理"
        });
    }

    return actions;
}

function render_action_list() {
    // 操作列表跟随左侧模块变化。
    const config = module_map[state.module];
    const actions = current_actions();

    $("#actionContext").textContent = config.name;
    $("#actionList").innerHTML = actions.map(item => `
        <button class="action-item ${state.action === item.id ? "active" : ""}"
            type="button" data-action-select="${item.id}">
            ${esc(item.name)}
        </button>
    `).join("");

    $("#actionTip").textContent = config.desc;
}

function render() {
    // 模块栏、操作栏和内容区保持同步。
    const config = module_map[state.module];

    render_module_list();
    render_action_list();

    $("#moduleTitle").textContent = config.name;
    $("#actionTitle").textContent = current_actions().find(item => item.id === state.action)?.name || "系统概况";

    $("#demoMain").innerHTML = render_main();
    $("#demoSide").innerHTML = render_side();

    $("#dataTag").textContent = state.user?.role === "admin"
        ? "管理员 · 本地数据"
        : "个人工作区 · 本地数据";

    // 没有可下载内容时禁用按钮。
    $("#downloadBtn").disabled = (
        state.module === "matching" && !state.latest_result && !state.results.length
    ) || (
        state.module === "reports" && !state.results.length
    ) || (
        state.module === "users" && (
            state.user?.role !== "admin" || state.action === "demo-data"
        )
    );
}

function page_intro(title, description, action_html = "") {
    return `
        <div class="page-intro">
            <div>
                <span class="section-kicker">TALENTLENS WORKSPACE</span>
                <h1>${esc(title)}</h1>
                <p>${esc(description)}</p>
            </div>
            <div class="button-row">${action_html}</div>
        </div>
    `;
}

function stat_card(label, value, note) {
    return `
        <div class="stat-card">
            <div class="stat-label">${esc(label)}</div>
            <div class="stat-value">${esc(value)}</div>
            <div class="stat-note">${esc(note)}</div>
        </div>
    `;
}

function render_main() {
    // 按模块和操作分别选择主区页面。
    if (state.module === "overview") {
        if (state.action === "recent") {
            return render_overview_recent();
        }

        if (state.action === "flow") {
            return render_overview_flow();
        }

        return render_overview();
    }

    if (state.module === "candidates") {
        if (state.action === "create") {
            return render_candidate_create_page();
        }

        if (state.action === "import") {
            return render_candidate_import_page();
        }

        return render_candidates();
    }

    if (state.module === "jobs") {
        if (state.action === "create") {
            return render_job_create_page();
        }

        if (state.action === "import") {
            return render_job_import_page();
        }

        return render_jobs();
    }

    if (state.module === "matching") {
        if (state.action === "latest") {
            return render_matching_latest();
        }

        if (state.action === "reassess") {
            return render_matching_reassess();
        }

        return render_matching();
    }

    if (state.module === "metrics") {
        return render_metrics();
    }

    if (state.module === "hard") {
        return state.action === "explain"
            ? render_hard_rules()
            : render_hard_check();
    }

    if (state.module === "batch") {
        return state.action === "ranked"
            ? render_batch_ranking_page()
            : render_batch();
    }

    if (state.module === "reports") {
        return render_reports();
    }

    if (state.module === "users") {
        return render_users();
    }

    return "";
}

function render_side() {
    // 右侧留给当前操作的汇总和快捷入口。
    if (state.module === "overview") {
        if (state.action === "recent") {
            const ready = state.results.filter(
                item => item.scores?.status === "ready_for_review"
            ).length;

            return `
                <div class="panel-card">
                    <div class="panel-heading">
                        <div><span class="section-kicker">RECENT ANALYSIS</span><h3>分析概况</h3></div>
                    </div>
                    ${side_stat("历史分析", state.results.length)}
                    ${side_stat("可进入复核", ready)}
                    ${side_stat("待补证或核验", state.results.length - ready)}
                    <div class="notice-box">最近分析按生成时间排列。点击记录中的“查看”可打开完整评价报告。</div>
                    <button class="secondary-button" type="button" data-module="reports">进入历史报告</button>
                </div>
            `;
        }

        if (state.action === "flow") {
            return `
                <div class="panel-card soft">
                    <div class="panel-heading">
                        <div><span class="section-kicker">WORKFLOW GUIDE</span><h3>流程说明</h3></div>
                    </div>
                    <div class="list-stack">
                        <div class="list-item-card"><strong>资料先行</strong><p>人才与岗位资料越完整，后续结果越可靠。</p></div>
                        <div class="list-item-card"><strong>先核验再评价</strong><p>明确的硬性要求应先核验，未知项需要补充证据。</p></div>
                        <div class="list-item-card"><strong>结果由人工复核</strong><p>系统用于辅助分析，不替代招聘人员的判断。</p></div>
                    </div>
                </div>
            `;
        }

        return `
            <div class="panel-card">
                <div class="panel-heading">
                    <div><span class="section-kicker">WORKSPACE STATUS</span><h3>当前工作区</h3></div>
                </div>
                ${side_stat("人才档案", state.candidates.length)}
                ${side_stat("岗位需求", state.jobs.length)}
                ${side_stat("历史分析", state.results.length)}
                ${side_stat("评价指标", state.metrics.length)}
                <div class="notice-box">建议先完善人才与岗位资料，再执行硬条件核验和双向评价。</div>
            </div>
        `;
    }

    if (state.module === "candidates" && state.action === "create") {
        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">CREATE CHECKLIST</span><h3>新增人才资料清单</h3></div></div>
                ${side_stat("当前人才档案", state.candidates.length)}
                <div class="list-stack">
                    <div class="list-item-card"><strong>基本身份信息</strong><p>先填写姓名、目标岗位和工作年限。</p></div>
                    <div class="list-item-card"><strong>技能与经历</strong><p>优先填写技能熟练度及可核验的项目证据。</p></div>
                    <div class="list-item-card"><strong>工作偏好</strong><p>补充地点、工作方式、薪资和到岗时间。</p></div>
                </div>
            </div>
        `;
    }

    if (state.module === "candidates" && state.action === "import") {
        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">IMPORT GUIDE</span><h3>导入须知</h3></div></div>
                ${side_stat("支持格式", "JSON")}
                ${side_stat("当前人才档案", state.candidates.length)}
                <div class="notice-box">导入文件必须使用 UTF-8 编码，并保证 JSON 语法正确。导入后可返回人才列表检查结果。</div>
            </div>
        `;
    }

    if (state.module === "candidates") {
        const item = state.candidates.find(row => row.id === state.selected_candidate_id);

        if (!item) {
            return `<div class="side-empty">选择人才档案后，可在此查看资料摘要。</div>`;
        }

        return `
            <div class="panel-card">
                <div class="panel-heading">
                    <div>
                        <span class="section-kicker">CANDIDATE PROFILE</span>
                        <h3>人才资料摘要</h3>
                    </div>
                </div>
                <div class="user-card">
                    <span class="user-avatar">${esc((item.name || "人").slice(0, 1))}</span>
                    <div><strong>${esc(item.name)}</strong><small>${esc(show_value(item.target_roles))}</small></div>
                </div>
                ${side_stat("工作年限", item.experience_years ? `${item.experience_years} 年` : "未填写")}
                ${side_stat("技能数量", item.skills_count ?? (item.skills || []).length)}
                ${side_stat("教育背景", show_value(item.education_level || (item.education || [])[0]?.level))}
                ${side_stat("目标地点", show_value(item.preferred_locations))}
                <div class="notice-box">${esc(item.summary || "暂无个人简介。")}</div>
            </div>
        `;
    }

    if (state.module === "jobs" && state.action === "create") {
        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">JOB CHECKLIST</span><h3>岗位需求清单</h3></div></div>
                ${side_stat("当前岗位数量", state.jobs.length)}
                <div class="list-stack">
                    <div class="list-item-card"><strong>岗位职责</strong><p>明确岗位日常工作、交付目标和协作关系。</p></div>
                    <div class="list-item-card"><strong>能力要求</strong><p>区分必备技能与优先技能，并设置合理等级。</p></div>
                    <div class="list-item-card"><strong>硬性条件</strong><p>只有确实不可妥协的要求才设置为硬条件。</p></div>
                </div>
            </div>
        `;
    }

    if (state.module === "jobs" && state.action === "import") {
        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">IMPORT GUIDE</span><h3>岗位导入须知</h3></div></div>
                ${side_stat("支持格式", "JSON")}
                ${side_stat("当前岗位数量", state.jobs.length)}
                <div class="notice-box">导入后可在岗位列表检查岗位职责、技能要求和硬条件设置是否完整。</div>
            </div>
        `;
    }

    if (state.module === "jobs") {
        const item = state.jobs.find(row => row.id === state.selected_job_id);

        if (!item) {
            return `<div class="side-empty">选择岗位后，可在此查看岗位摘要。</div>`;
        }

        return `
            <div class="panel-card">
                <div class="panel-heading">
                    <div>
                        <span class="section-kicker">JOB PROFILE</span>
                        <h3>岗位需求摘要</h3>
                    </div>
                </div>
                <div class="user-card">
                    <span class="user-avatar">岗</span>
                    <div><strong>${esc(item.title)}</strong><small>${esc(item.location || "地点未填写")}</small></div>
                </div>
                ${side_stat("必备技能", item.required_skills_count ?? (item.required_skills || []).length)}
                ${side_stat("优先技能", item.preferred_skills_count ?? (item.preferred_skills || []).length)}
                ${side_stat("最低经验", item.min_experience_years ? `${item.min_experience_years} 年` : "未填写")}
                ${side_stat("硬性经验", item.experience_hard ? "是" : "否")}
                <div class="notice-box">${esc(item.summary || "暂无岗位简介。")}</div>
            </div>
        `;
    }

    if (state.module === "matching") {
        if (state.action === "latest") {
            const ready = state.results.filter(
                item => item.scores?.status === "ready_for_review"
            ).length;

            return `
                <div class="panel-card">
                    <div class="panel-heading"><div><span class="section-kicker">MATCH HISTORY</span><h3>历史匹配统计</h3></div></div>
                    ${side_stat("匹配记录", state.results.length)}
                    ${side_stat("可进入复核", ready)}
                    ${side_stat("待补证或核验", state.results.length - ready)}
                    <div class="notice-box">此页面展示最近保存的单组和批量匹配记录。</div>
                    <button class="secondary-button" type="button" data-action-select="single">开始新匹配</button>
                </div>
            `;
        }

        if (state.action === "reassess") {
            return `
                <div class="panel-card">
                    <div class="panel-heading"><div><span class="section-kicker">EVIDENCE REVIEW</span><h3>补证重评说明</h3></div></div>
                    ${side_stat("当前人才档案", state.candidates.length)}
                    ${side_stat("当前岗位需求", state.jobs.length)}
                    ${side_stat("历史匹配记录", state.results.length)}
                    <div class="notice-box">补证会更新所选人才档案，并生成一条新的匹配结果；原有历史记录不会被覆盖。</div>
                    <button class="secondary-button" type="button" data-action-select="latest">查看最近结果</button>
                </div>
            `;
        }

        const result = state.latest_result || state.results[0];

        return result
            ? render_result_side(result)
            : `<div class="side-empty">选择人才与岗位并执行单组匹配后，结果将在这里显示。</div>`;
    }

    if (state.module === "metrics") {
        const recruiter_count = state.metrics.filter(item => item.side === "recruiter").length;
        const candidate_count = state.metrics.filter(item => item.side === "candidate").length;
        const categories = [...new Set(state.metrics.map(item => item.category))];

        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">METRIC OVERVIEW</span><h3>指标结构</h3></div></div>
                ${side_stat("指标总数", state.metrics.length)}
                ${side_stat("岗位方指标", recruiter_count)}
                ${side_stat("求职者指标", candidate_count)}
                ${side_stat("指标类别", categories.length)}
                <div class="notice-box">每项指标均包含评价视角、指标类别、字段来源与缺失处理方式。当前网页版本采用本地指标目录展示。</div>
            </div>
        `;
    }

    if (state.module === "hard") {
        if (state.action === "explain") {
            return `
                <div class="panel-card soft">
                    <div class="panel-heading">
                        <div><span class="section-kicker">RULE SUMMARY</span><h3>核验规则摘要</h3></div>
                    </div>
                    ${side_stat("核验类别", 3)}
                    ${side_stat("结果状态", "通过 / 不通过 / 未知")}
                    <div class="notice-box">只有岗位中明确设置为硬性条件的项目才会触发核验，不会把普通偏好自动当作淘汰条件。</div>
                    <button class="primary-button" type="button" data-action-select="verify">开始核验</button>
                </div>
            `;
        }

        if (!state.hard_result) {
            return `
                <div class="panel-card soft">
                    <div class="panel-heading"><div><span class="section-kicker">HARD REQUIREMENTS</span><h3>三态核验说明</h3></div></div>
                    <div class="list-stack">
                        <div class="list-item-card"><strong>通过</strong><p>已提供证据，且符合岗位明确设置的硬性要求。</p></div>
                        <div class="list-item-card"><strong>不通过</strong><p>现有资料明确显示未满足该项要求。</p></div>
                        <div class="list-item-card"><strong>未知</strong><p>缺少必要证据，不能直接认定为不满足。</p></div>
                    </div>
                </div>
            `;
        }

        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">VERIFICATION RESULT</span><h3>核验汇总</h3></div></div>
                ${side_stat("通过", state.hard_result.summary.pass)}
                ${side_stat("不通过", state.hard_result.summary.fail)}
                ${side_stat("待核验", state.hard_result.summary.unknown)}
                <div class="notice-box warning">硬条件存在未知项时，不生成正式综合分；请先补充证据，再重新核验。</div>
            </div>
        `;
    }

    if (state.module === "batch") {
        if (!state.batch_result) {
            return `
                <div class="panel-card soft">
                    <div class="panel-heading"><div><span class="section-kicker">BATCH SUMMARY</span><h3>批量分析汇总</h3></div></div>
                    <div class="side-empty">完成批量分析后，这里会显示参与人数、排序人数和待复核人数。</div>
                </div>
            `;
        }

        const batch = state.batch_result;
        const total = (batch.results || []).length;
        const ranked = (batch.ranked || []).length;
        const needs_review = (batch.needs_review || []).length;

        return `
            <div class="panel-card">
                <div class="panel-heading">
                    <div><span class="section-kicker">BATCH SUMMARY</span><h3>${state.action === "ranked" ? "本次批量汇总" : "批量分析汇总"}</h3></div>
                </div>
                ${side_stat("参与人数", total)}
                ${side_stat("可进入排序", ranked)}
                ${side_stat("待补证复核", needs_review)}
                <div class="notice-box">
                    ${state.action === "ranked"
                        ? "完整排名和待复核名单已在主区域展示，右侧仅保留汇总数据。"
                        : "仅达到人工复核门槛的结果参与正式排序，其他结果会单独列出。"}
                </div>
                <button class="secondary-button" type="button"
                    data-action-select="${state.action === "ranked" ? "run" : "ranked"}">
                    ${state.action === "ranked" ? "返回批量分析" : "查看完整排序结果"}
                </button>
            </div>
        `;
    }

    if (state.module === "reports") {
        const result = selected_report();

        if (state.action === "persona") {
            const config = report_persona_config[state.persona] || report_persona_config.hr;

            return result ? `
                <div class="panel-card">
                    <div class="panel-heading"><div><span class="section-kicker">PERSONA VIEW</span><h3>${esc(config.name)}</h3></div></div>
                    ${side_stat("候选人", result.meta?.candidate_name || "—")}
                    ${side_stat("目标岗位", result.meta?.job_title || "—")}
                    ${side_stat("综合分", result.scores?.overall ?? "暂不可比较")}
                    <div class="notice-box">${esc(config.focus)}</div>
                    <div class="button-row">
                        <button class="secondary-button" type="button" data-report-format="html">下载当前视角报告</button>
                    </div>
                </div>
            ` : `<div class="side-empty">选择一条匹配记录后，系统会生成对应角色的报告视角。</div>`;
        }

        return result && state.selected_result_detail?.result_id === result.result_id
            ? render_result_side(result, true)
            : `<div class="side-empty">在历史记录中点击“查看”，即可在主区域加载完整报告详情。</div>`;
    }

    if (state.module === "users" && state.action === "demo-data" && state.user.role === "admin") {
        const imported = state.demo_status?.imported_counts || {};

        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">ADMIN DATA</span><h3>演示数据状态</h3></div></div>
                ${side_stat("人才档案", imported.candidates || 0)}
                ${side_stat("岗位资料", imported.jobs || 0)}
                ${side_stat("匹配结果", imported.matches || 0)}
                <div class="notice-box">仅管理员可以导入或清除。演示数据不会自动写入普通用户工作区。</div>
            </div>
        `;
    }

    if (state.module === "users") {
        return `
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">ACCOUNT CENTER</span><h3>账号状态</h3></div></div>
                <div class="user-card">
                    <span class="user-avatar">${esc((state.user.display_name || state.user.username).slice(0, 1))}</span>
                    <div>
                        <strong>${esc(state.user.display_name || state.user.username)}</strong>
                        <small>${esc(state.user.fixed ? "系统管理账号" : state.user.username)}</small>
                    </div>
                </div>
                ${side_stat("账号类型", state.user.role === "admin" ? "系统管理员" : "普通用户")}
                ${side_stat("用户总数", state.user.role === "admin" ? state.users.length : "仅本人")}
            </div>
        `;
    }

    return `<div class="side-empty">选择操作后查看相关信息。</div>`;
}

function side_stat(label, value) {
    return `
        <div class="side-stat">
            <span>${esc(label)}</span>
            <strong>${esc(value)}</strong>
        </div>
    `;
}

function render_overview() {
    // 先给出工作区的几个基本统计。
    const dash = state.dashboard || {};

    return `
        ${page_intro("系统概况", "集中查看人才资料、岗位需求和评价分析的当前状态。")}
        <div class="stat-grid">
            ${stat_card("人才档案", dash.candidate_count ?? state.candidates.length, "当前可查看的人才记录")}
            ${stat_card("岗位数量", dash.job_count ?? state.jobs.length, "已建立的岗位需求")}
            ${stat_card("匹配记录", dash.match_count ?? state.results.length, "历史匹配与复核结果")}
            ${stat_card("可进入复核", dash.ready_count ?? 0, "达到人工复核门槛的记录")}
        </div>
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">WORKSPACE OVERVIEW</span><h2>工作区功能入口</h2><p>从资料建立到分析报告，按实际业务环节进入对应模块。</p></div>
            </div>
            <div class="field-grid overview-entry-grid">
                <div class="list-item-card">
                    <strong>人才档案</strong>
                    <p>新增、导入和维护候选人资料。</p>
                    <button class="small-button" type="button" data-module="candidates">进入人才档案</button>
                </div>
                <div class="list-item-card">
                    <strong>岗位管理</strong>
                    <p>维护岗位要求、必备技能与硬性条件。</p>
                    <button class="small-button" type="button" data-module="jobs">进入岗位管理</button>
                </div>
                <div class="list-item-card">
                    <strong>双向匹配</strong>
                    <p>分别计算岗位方与求职者视角的匹配情况。</p>
                    <button class="small-button" type="button" data-module="matching">开始双向匹配</button>
                </div>
                <div class="list-item-card">
                    <strong>评价报告</strong>
                    <p>查看历史结果、差距分析和改进建议。</p>
                    <button class="small-button" type="button" data-module="reports">查看评价报告</button>
                </div>
            </div>
        </div>
        <div class="panel-card soft">
            <div class="panel-heading"><div><span class="section-kicker">SYSTEM CAPABILITIES</span><h2>系统核心能力</h2></div></div>
            <div class="field-grid">
                <div class="list-item-card"><strong>双向评价</strong><p>岗位方42项指标与求职者38项指标分别计算，再综合呈现双方适配情况。</p></div>
                <div class="list-item-card"><strong>证据驱动</strong><p>查看指标分、证据覆盖、资料完整度与待核验项，保留复核线索。</p></div>
                <div class="list-item-card"><strong>硬条件门控</strong><p>通过、不通过、未知三种状态分开处理，未知不会自动视为不满足。</p></div>
                <div class="list-item-card"><strong>报告导出</strong><p>支持JSON、CSV、Markdown与HTML报告下载，便于留存与复核。</p></div>
            </div>
        </div>
    `;
}


function render_overview_recent() {
    // 近期记录按工作区返回的顺序展示。
    const ready = state.results.filter(
        item => item.scores?.status === "ready_for_review"
    ).length;
    const latest = state.results[0];
    // 最近时间只显示到分钟。
    const latest_time = latest?.saved_at
        ? latest.saved_at.replace("T", " ").slice(0, 16)
        : "暂无记录";

    return `
        ${page_intro(
            "最近分析",
            "按分析生成时间查看最近的匹配结果。选择记录可进入完整报告。"
        )}
        <div class="stat-grid">
            ${stat_card("历史分析", state.results.length, "当前账号可查看的分析记录")}
            ${stat_card("可进入复核", ready, "满足人工复核门槛")}
            ${stat_card("待补证或核验", state.results.length - ready, "暂不进入正式排序")}
            ${stat_card("最近分析时间", latest_time, "最近一条保存的分析记录")}
        </div>
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">RECENT ACTIVITY</span><h2>最近匹配记录</h2><p>点击每条记录右侧的“查看”，可以打开完整评价报告。</p></div>
                <button class="secondary-button" type="button" data-module="reports">查看全部报告</button>
            </div>
            ${render_result_table(state.results.slice(0, 20))}
        </div>
    `;
}


function render_overview_flow() {
    // 把录入资料到下载报告的步骤单独展示。
    return `
        ${page_intro("使用流程", "按照以下步骤完成资料准备、条件核验、匹配分析和结果复核。")}
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">WORKFLOW</span><h2>标准操作流程</h2><p>每一步均可直接进入对应功能，不是静态说明。</p></div></div>
            <div class="list-stack overview-flow-list">
                <div class="list-item-card">
                    <strong>01 · 建立人才档案</strong>
                    <p>录入或导入候选人的技能、教育背景、项目经历和可核验成果。</p>
                    <button class="small-button" type="button" data-module="candidates">进入人才档案</button>
                </div>
                <div class="list-item-card">
                    <strong>02 · 建立岗位需求</strong>
                    <p>维护岗位职责、必备技能、经验要求、学历要求和工作条件。</p>
                    <button class="small-button" type="button" data-module="jobs">进入岗位管理</button>
                </div>
                <div class="list-item-card">
                    <strong>03 · 核验硬性条件</strong>
                    <p>检查明确标记为硬性要求的技能、工作经验和学历条件。</p>
                    <button class="small-button" type="button" data-module="hard">进入硬条件核验</button>
                </div>
                <div class="list-item-card">
                    <strong>04 · 执行匹配分析</strong>
                    <p>单人单岗执行双向匹配，或针对同一岗位批量分析多名候选人。</p>
                    <div class="button-row">
                        <button class="small-button" type="button" data-module="matching">单组匹配</button>
                        <button class="small-button" type="button" data-module="batch">批量分析</button>
                    </div>
                </div>
                <div class="list-item-card">
                    <strong>05 · 查看报告并人工复核</strong>
                    <p>检查双方评价、证据明细、风险提示和改进建议，下载报告留存。</p>
                    <button class="small-button" type="button" data-module="reports">进入评价报告</button>
                </div>
            </div>
        </div>
        <div class="notice-box warning">系统结果仅用于辅助分析。涉及录用、淘汰、晋升或薪酬的决定，必须由有权限的人员结合事实进行人工判断。</div>
    `;
}

function render_candidate_create_page() {
    return `
        ${page_intro("新增人才", "建立一份新的候选人档案。保存后会立即出现在人才列表、单组匹配和批量分析的可选范围中。")}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">NEW CANDIDATE</span><h2>创建人才档案</h2></div>
                <span class="tag">资料录入</span>
            </div>
            <div class="field-grid">
                <div class="list-item-card"><strong>基本资料</strong><p>姓名、工作年限、目标岗位、教育背景和个人简介。</p></div>
                <div class="list-item-card"><strong>能力证据</strong><p>技能熟练度、项目经历、量化成果和可核验材料。</p></div>
                <div class="list-item-card"><strong>工作偏好</strong><p>意向地点、工作方式、薪资期望和可到岗时间。</p></div>
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" data-open-candidate>打开人才信息表单</button>
                <button class="secondary-button" type="button" data-action-select="list">返回人才列表</button>
            </div>
        </div>
    `;
}


function render_candidate_import_page() {
    return `
        ${page_intro("导入人才资料", "通过 JSON 文件批量导入人才档案。导入前请检查字段结构和必填信息。")}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">CANDIDATE IMPORT</span><h2>人才资料导入</h2></div>
                <span class="tag">JSON</span>
            </div>
            <div class="list-stack">
                <div class="list-item-card"><strong>单个人才对象</strong><p>文件根节点为一份人才档案对象，包含姓名、技能、经历等字段。</p></div>
                <div class="list-item-card"><strong>批量导入文件</strong><p>文件根节点可使用 candidates 数组；也可以同时包含 candidates 和 jobs 数组。</p></div>
                <div class="list-item-card"><strong>导入后的处理</strong><p>系统会校验文件格式并写入当前账号可管理的数据，完成后刷新人才列表。</p></div>
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" data-import>选择 JSON 文件</button>
                <button class="secondary-button" type="button" data-action-select="list">返回人才列表</button>
            </div>
        </div>
    `;
}


function render_job_create_page() {
    return `
        ${page_intro("新增岗位", "创建一份新的岗位需求。岗位保存后可用于硬条件核验、双向匹配和批量分析。")}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">NEW JOB</span><h2>创建岗位需求</h2></div>
                <span class="tag">岗位录入</span>
            </div>
            <div class="field-grid">
                <div class="list-item-card"><strong>岗位基本信息</strong><p>岗位名称、地点、工作方式、岗位职责和岗位简介。</p></div>
                <div class="list-item-card"><strong>能力要求</strong><p>必备技能、优先技能、技能等级及相关经验要求。</p></div>
                <div class="list-item-card"><strong>硬性条件</strong><p>明确设置最低经验和学历要求，避免把普通偏好当作淘汰条件。</p></div>
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" data-open-job>打开岗位信息表单</button>
                <button class="secondary-button" type="button" data-action-select="list">返回岗位列表</button>
            </div>
        </div>
    `;
}


function render_job_import_page() {
    return `
        ${page_intro("导入岗位资料", "通过 JSON 文件批量导入岗位需求。导入后即可参与匹配与核验。")}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">JOB IMPORT</span><h2>岗位资料导入</h2></div>
                <span class="tag">JSON</span>
            </div>
            <div class="list-stack">
                <div class="list-item-card"><strong>单个岗位对象</strong><p>文件根节点为岗位对象，至少提供岗位名称和必要的岗位要求字段。</p></div>
                <div class="list-item-card"><strong>批量岗位文件</strong><p>文件根节点可使用 jobs 数组，也支持同时包含人才和岗位数组。</p></div>
                <div class="list-item-card"><strong>导入后的处理</strong><p>系统会检查 JSON 格式并将岗位写入当前账号可管理的数据。</p></div>
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" data-import>选择 JSON 文件</button>
                <button class="secondary-button" type="button" data-action-select="list">返回岗位列表</button>
            </div>
        </div>
    `;
}


function render_candidates() {
    // 列表筛选只在当前工作区的人才中进行。
    const rows = state.candidates.filter(item => {
        const text = `${item.name || ""} ${show_value(item.target_roles)} ${item.summary || ""}`;
        return text.toLowerCase().includes(state.search.toLowerCase());
    });

    // 列表的标题和操作区不随搜索结果一起消失。
    return `
        ${page_intro(
            "人才档案管理",
            "记录候选人的技能熟练度、项目经历、量化成果、职业目标和工作偏好。",
            `<button class="primary-button" type="button" data-open-candidate>＋ 新建人才</button>`
        )}
        <div class="panel-card">
            <div class="toolbar-row">
                <input class="search-input" id="tableSearch" value="${esc(state.search)}" placeholder="搜索姓名、目标岗位或简介">
                <span class="tag">共 ${state.candidates.length} 份档案</span>
                <button class="secondary-button" type="button" data-import>导入JSON</button>
                <button class="secondary-button" type="button" data-download-kind="candidates">导出档案</button>
            </div>
            <div class="table-wrap">
                <table class="data-table">
                    <thead><tr><th>姓名</th><th>目标岗位</th><th>工作年限</th><th>技能数量</th><th>更新时间</th><th>操作</th></tr></thead>
                    <tbody>
                        ${rows.length ? rows.map(item => `
                            <tr>
                                <td><strong>${esc(item.name)}</strong></td>
                                <td>${esc(show_value(item.target_roles))}</td>
                                <td>${esc(item.experience_years ?? "—")}</td>
                                <td>${item.skills_count ?? (item.skills || []).length}</td>
                                <td>${esc((item.updated_at || item.created_at || "").slice(0, 10) || "—")}</td>
                                <td>
                                    ${state.user.role === "admin" || item.owner_id === state.user.id ? `
                                        <button class="small-button" type="button" data-edit-candidate="${esc(item.id)}">编辑</button>
                                        <button class="small-button" type="button" data-delete-candidate="${esc(item.id)}">删除</button>
                                    ` : `<span class="tag gray">无编辑权限</span>`}
                                </td>
                            </tr>
                        `).join("") : `<tr><td class="table-empty" colspan="6">没有找到人才档案。</td></tr>`}
                    </tbody>
                </table>
            </div>
        </div>
        <div class="notice-box">建议在技能、经历和成果中填写可核验的信息。若暂时没有证据，保留为空即可，不要用猜测内容补齐。</div>
    `;
}

function render_jobs() {
    // 按关键词筛选已有岗位。
    const rows = state.jobs.filter(item => {
        const text = `${item.title || ""} ${item.location || ""} ${item.summary || ""}`;
        return text.toLowerCase().includes(state.search.toLowerCase());
    });

    // 搜索无结果时也保留新增岗位入口。
    return `
        ${page_intro(
            "岗位需求管理",
            "维护岗位职责、必备技能、优先技能、经验学历门槛、薪酬和工作条件。",
            `<button class="primary-button" type="button" data-open-job>＋ 新建岗位</button>`
        )}
        <div class="panel-card">
            <div class="toolbar-row">
                <input class="search-input" id="tableSearch" value="${esc(state.search)}" placeholder="搜索岗位名称、地点或简介">
                <span class="tag">共 ${state.jobs.length} 个岗位</span>
                <button class="secondary-button" type="button" data-import>导入JSON</button>
                <button class="secondary-button" type="button" data-download-kind="jobs">导出岗位</button>
            </div>
            <div class="table-wrap">
                <table class="data-table">
                    <thead><tr><th>岗位名称</th><th>工作地点</th><th>必备技能</th><th>最低经验</th><th>硬条件</th><th>操作</th></tr></thead>
                    <tbody>
                        ${rows.length ? rows.map(item => `
                            <tr>
                                <td><strong>${esc(item.title)}</strong></td>
                                <td>${esc(item.location || "—")}</td>
                                <td>${item.required_skills_count ?? (item.required_skills || []).length}</td>
                                <td>${esc(item.min_experience_years ?? "—")}</td>
                                <td>${item.experience_hard ? `<span class="tag amber">经验硬条件</span>` : `<span class="tag gray">未设硬条件</span>`}</td>
                                <td>
                                    ${state.user.role === "admin" || item.owner_id === state.user.id ? `
                                        <button class="small-button" type="button" data-edit-job="${esc(item.id)}">编辑</button>
                                        <button class="small-button" type="button" data-delete-job="${esc(item.id)}">删除</button>
                                    ` : `<span class="tag gray">无编辑权限</span>`}
                                </td>
                            </tr>
                        `).join("") : `<tr><td class="table-empty" colspan="6">没有找到岗位资料。</td></tr>`}
                    </tbody>
                </table>
            </div>
        </div>
        <div class="notice-box">只有明确标记为硬性条件的要求才会进入硬条件门控。建议谨慎设置，避免将偏好项误设为淘汰条件。</div>
    `;
}

function render_matching() {
    // 单组分析先选人才、岗位和评分模板。
    const candidate_options = state.candidates.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_candidate_id ? "selected" : ""}>${esc(item.name)}</option>
    `).join("");

    // 候选人和岗位分别取自当前可见的档案。
    const job_options = state.jobs.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_job_id ? "selected" : ""}>${esc(item.title)}</option>
    `).join("");

    return `
        ${page_intro("双向人岗匹配", "选择一份人才档案与一个岗位，执行双方视角的匹配分析。")}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">MATCHING SETUP</span><h2>匹配对象</h2><p>请确认人才资料和岗位需求已更新。</p></div>
                <span class="tag green">本地计算</span>
            </div>
            <div class="field-grid">
                <div class="field">
                    <label for="matchCandidate">人才档案</label>
                    <select class="form-select" id="matchCandidate">${candidate_options || `<option value="">暂无人才档案</option>`}</select>
                </div>
                <div class="field">
                    <label for="matchJob">目标岗位</label>
                    <select class="form-select" id="matchJob">${job_options || `<option value="">暂无岗位</option>`}</select>
                </div>
                <div class="field full">
                    <label for="matchProfile">评价模板</label>
                    <select class="form-select" id="matchProfile">
                        <option value="general" ${state.profile === "general" ? "selected" : ""}>通用岗位</option>
                        <option value="software_engineering" ${state.profile === "software_engineering" ? "selected" : ""}>软件工程</option>
                        <option value="product_operations" ${state.profile === "product_operations" ? "selected" : ""}>产品与运营</option>
                        <option value="sales_customer" ${state.profile === "sales_customer" ? "selected" : ""}>销售与客户成功</option>
                    </select>
                    <small>模板只调整对应类别的覆盖系数，不会改变原始档案。</small>
                </div>
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" id="runMatch">开始双向匹配</button>
                <button class="secondary-button" type="button" data-module="hard">先做硬条件核验</button>
            </div>
        </div>
        <div class="panel-card soft">
            <div class="panel-heading"><div><span class="section-kicker">MATCHING METHOD</span><h2>双向评价原则</h2></div></div>
            <p class="notice-box">系统分别计算岗位方视角与求职者视角，再使用双向调和平均呈现综合结果。任一侧资料不足、硬条件未核验或置信度未达到门槛时，不生成正式综合分。</p>
        </div>
    `;
}

function render_matching_latest() {
    // 单独呈现最近保存的评价，而非重复输入表单。
    const rows = state.results.slice(0, 30);
    const ready = state.results.filter(
        item => item.scores?.status === "ready_for_review"
    ).length;
    const latest = rows[0];

    return `
        ${page_intro(
            "最近匹配结果",
            "查看当前账号最近保存的单组匹配与批量匹配记录。选择记录可进入完整评价报告。",
            `<button class="secondary-button" type="button" data-action-select="single">返回单组匹配</button>`
        )}
        <div class="stat-grid">
            ${stat_card("历史记录", state.results.length, "当前账号可查看的匹配结果")}
            ${stat_card("可进入复核", ready, "达到人工复核门槛")}
            ${stat_card("待补证或核验", state.results.length - ready, "暂不进入正式排序")}
            ${stat_card("最近记录", latest?.meta?.candidate_name || "暂无", latest?.meta?.job_title || "尚未生成分析")}
        </div>
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">LATEST MATCHES</span><h2>最近30条匹配记录</h2><p>按记录保存时间排列，单组匹配与批量匹配均会显示在此处。</p></div>
                <button class="secondary-button" type="button" data-module="reports">打开全部历史报告</button>
            </div>
            ${render_result_table(rows)}
        </div>
    `;
}


function render_matching_reassess() {
    // 在原有资料上补充证据后重新匹配。
    const candidate_options = state.candidates.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_candidate_id ? "selected" : ""}>${esc(item.name)}</option>
    `).join("");
    const job_options = state.jobs.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_job_id ? "selected" : ""}>${esc(item.title)}</option>
    `).join("");
    const previous = state.latest_result || state.results[0];

    return `
        ${page_intro(
            "补充证据并重新评价",
            "针对已有的人才与岗位匹配，补充可核验的新证据后重新计算。原始匹配记录会保留，新结果将另行保存。",
            `<button class="secondary-button" type="button" data-action-select="latest">查看最近匹配结果</button>`
        )}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">EVIDENCE UPDATE</span><h2>选择重评对象</h2><p>请确认补充证据属于当前选择的人才和岗位。</p></div>
            </div>
            <div class="field-grid">
                <div class="field">
                    <label for="reassessCandidate">人才档案</label>
                    <select class="form-select" id="reassessCandidate">${candidate_options || `<option value="">暂无人才档案</option>`}</select>
                </div>
                <div class="field">
                    <label for="reassessJob">目标岗位</label>
                    <select class="form-select" id="reassessJob">${job_options || `<option value="">暂无岗位</option>`}</select>
                </div>
                <div class="field full">
                    <label for="reassessEvidence">补充证据 JSON</label>
                    <textarea class="form-textarea" id="reassessEvidence" rows="8">{
    "ownership_evidence": ["补充本人负责范围、具体行动和交付结果"],
    "problem_solving_evidence": ["补充问题背景、分析过程和解决结果"]
}</textarea>
                    <small>填写合法 JSON 对象。可补充项目职责、协作、问题解决、交付、沟通等证据字段。</small>
                </div>
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" id="runReassess">保存证据并重新评价</button>
            </div>
        </div>
        ${previous ? `
            <div class="panel-card soft">
                <div class="panel-heading"><div><span class="section-kicker">PREVIOUS RESULT</span><h2>最近一次评价记录</h2></div></div>
                <div class="field-grid">
                    ${stat_card("候选人", previous.meta?.candidate_name || "—", "最近保存的匹配对象")}
                    ${stat_card("目标岗位", previous.meta?.job_title || "—", "最近保存的岗位")}
                    ${stat_card("综合分", previous.scores?.overall ?? "暂不可比较", "补证后将重新计算")}
                    ${stat_card("当前状态", status_names[previous.scores?.status] || "待复核", "原始结果不会被覆盖")}
                </div>
            </div>
        ` : `
            <div class="empty-state"><strong>尚无历史匹配记录</strong><span>可以先执行单组匹配，再回来进行补证重评。</span></div>
        `}
    `;
}


function render_metrics() {
    // 指标可按岗位方和求职者两个视角筛选。
    let rows = state.metrics;

    if (state.metric_side === "recruiter") {
        rows = rows.filter(item => item.side === "recruiter");
    }

    if (state.metric_side === "candidate") {
        rows = rows.filter(item => item.side === "candidate");
    }

    // 除了视角筛选，还可以按指标名称或类别搜索。
    rows = rows.filter(item => {
        const text = `${item.id} ${item.name} ${item.category}`;
        return text.toLowerCase().includes(state.search.toLowerCase());
    });

    return `
        ${page_intro("80项双向评价指标", "岗位方42项、求职者38项。指标缺失时按规则保留未知状态，不直接视为0分。")}
        <div class="panel-card">
            <div class="toolbar-row">
                <button class="secondary-button ${state.metric_side === "all" ? "active" : ""}" type="button" data-metric-side="all">全部80项</button>
                <button class="secondary-button ${state.metric_side === "recruiter" ? "active" : ""}" type="button" data-metric-side="recruiter">岗位方42项</button>
                <button class="secondary-button ${state.metric_side === "candidate" ? "active" : ""}" type="button" data-metric-side="candidate">求职者38项</button>
                <input class="search-input" id="tableSearch" value="${esc(state.search)}" placeholder="搜索指标名称或类别">
            </div>
            <div class="metric-list">
                ${rows.map(item => `
                    <div class="metric-row">
                        <div>
                            <div class="metric-name">${esc(item.name)}</div>
                            <div class="metric-category">${esc(item.id)} · ${esc(item.category)}</div>
                        </div>
                        <div class="metric-category">${esc(item.side_label)}</div>
                        <div class="metric-side">权重 ${esc(item.coefficient)}</div>
                    </div>
                `).join("") || `<div class="empty-state"><strong>没有匹配的指标</strong><span>请更换搜索关键词。</span></div>`}
            </div>
        </div>
        <div class="button-row">
            <button class="secondary-button" type="button" data-download-kind="metrics">下载指标清单 CSV</button>
            <button class="secondary-button" type="button" data-download-kind="metrics-json">下载指标 JSON</button>
        </div>
    `;
}

function render_hard_check() {
    // 硬条件核验不需要先进行完整评分。
    const candidate_options = state.candidates.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_candidate_id ? "selected" : ""}>${esc(item.name)}</option>
    `).join("");

    const job_options = state.jobs.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_job_id ? "selected" : ""}>${esc(item.title)}</option>
    `).join("");

    const gates = state.hard_result?.gates || [];

    return `
        ${page_intro("硬条件核验", "将必要条件分为通过、不通过和未知三种状态，避免把缺少证据误判为不满足。")}
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">REQUIREMENT CHECK</span><h2>选择核验对象</h2></div></div>
            <div class="field-grid">
                <div class="field">
                    <label for="hardCandidate">人才档案</label>
                    <select class="form-select" id="hardCandidate">${candidate_options || `<option value="">暂无人才档案</option>`}</select>
                </div>
                <div class="field">
                    <label for="hardJob">目标岗位</label>
                    <select class="form-select" id="hardJob">${job_options || `<option value="">暂无岗位</option>`}</select>
                </div>
            </div>
            <div class="button-row" style="margin-top:17px">
                <button class="primary-button" type="button" id="runHardCheck">开始核验</button>
                <button class="secondary-button" type="button" data-download-kind="hard-check">下载核验结果</button>
            </div>
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">CHECK DETAIL</span><h2>核验明细</h2></div></div>
            ${gates.length ? gates.map(gate => `
                <div class="hard-row">
                    <span class="hard-name">${esc(gate.gate)}</span>
                    <span class="hard-status ${esc(gate.status)}">${gate.status === "pass" ? "通过" : gate.status === "fail" ? "不通过" : "未知 / 待补证"}</span>
                </div>
            `).join("") : `<div class="empty-state"><strong>尚未执行核验</strong><span>选择人才与岗位后，点击“开始核验”。</span></div>`}
        </div>
    `;
}

function render_hard_rules() {
    // 三种核验状态分别说明，避免资料不足被当成失败。
    return `
        ${page_intro(
            "核验规则",
            "系统只核验岗位明确标记为硬性条件的要求，不会把普通偏好或加分项当作淘汰条件。",
            `<button class="primary-button" type="button" data-action-select="verify">返回开始核验</button>`
        )}
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">HARD GATE RULES</span><h2>三类硬性条件</h2><p>以下规则与当前本地评分引擎保持一致。</p></div></div>
            <div class="list-stack">
                <div class="list-item-card">
                    <strong>01 · 必备技能</strong>
                    <p>岗位必备技能中，只有明确勾选为“硬性要求”的技能才会进入核验。系统将人才技能与岗位要求进行匹配，相似度达到 80% 视为通过；低于 80% 视为不通过。人才技能资料未提供或未确认完整时，结果为未知。</p>
                </div>
                <div class="list-item-card">
                    <strong>02 · 最低工作经验</strong>
                    <p>岗位必须启用“经验硬条件”，并设置最低工作年限。人才填写的工作年限达到或超过岗位要求时通过；低于要求时不通过。任一方缺少必要年限数据时，结果为未知。</p>
                </div>
                <div class="list-item-card">
                    <strong>03 · 最低学历</strong>
                    <p>岗位学历要求必须启用“学历硬条件”，并设置最低学历层级。人才最高学历达到或超过岗位要求时通过；低于要求时不通过。缺少人才学历或岗位最低学历要求时，结果为未知。</p>
                </div>
            </div>
        </div>
        <div class="panel-card soft">
            <div class="panel-heading"><div><span class="section-kicker">THREE-STATE DECISION</span><h2>核验状态说明</h2></div></div>
            <div class="field-grid">
                <div class="list-item-card"><strong>通过</strong><p>现有资料和证据满足该项硬性条件。</p></div>
                <div class="list-item-card"><strong>不通过</strong><p>现有资料明确显示未达到该项硬性要求，需人工确认事实与岗位条件。</p></div>
                <div class="list-item-card"><strong>未知</strong><p>缺少必要信息或证据，暂时不能判断。未知不等于不通过，也不会自动当作零分。</p></div>
            </div>
        </div>
        <div class="notice-box warning">只要存在不通过或未知的硬性条件，系统就不会生成正式综合匹配分。请先核对岗位设置和原始资料，再决定是否补充信息或调整岗位要求。</div>
    `;
}


function render_batch() {
    // 先确定一个目标岗位，再勾选待分析的人才。
    const job_options = state.jobs.map(item => `
        <option value="${esc(item.id)}" ${item.id === state.selected_job_id ? "selected" : ""}>${esc(item.title)}</option>
    `).join("");

    return `
        ${page_intro("批量匹配与排序", "选择同一目标岗位，对多份人才档案执行批量分析。未达到正式比较门槛的记录不会进入排名。")}
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">BATCH MATCH</span><h2>批量分析设置</h2></div></div>
            <div class="field-grid">
                <div class="field">
                    <label for="batchJob">目标岗位</label>
                    <select class="form-select" id="batchJob">${job_options || `<option value="">暂无岗位</option>`}</select>
                </div>
                <div class="field">
                    <label for="batchProfile">评价模板</label>
                    <select class="form-select" id="batchProfile">
                        <option value="general">通用岗位</option>
                        <option value="software_engineering">软件工程</option>
                        <option value="product_operations">产品与运营</option>
                        <option value="sales_customer">销售与客户成功</option>
                    </select>
                </div>
            </div>
            <div class="panel-heading" style="margin-top:20px">
                <div><h3>参与人才</h3><p>默认选择全部可见人才，也可以自行勾选。</p></div>
                <button class="small-button" type="button" id="toggleAllCandidates">全选 / 取消</button>
            </div>
            <div class="field-grid">
                ${state.candidates.map(item => `
                    <label class="check-row">
                        <input type="checkbox" name="batchCandidate" value="${esc(item.id)}" checked>
                        <span>${esc(item.name)}</span>
                    </label>
                `).join("") || `<div class="empty-state"><strong>没有人才档案</strong><span>请先到人才档案模块建立资料。</span></div>`}
            </div>
            <div class="button-row" style="margin-top:18px">
                <button class="primary-button" type="button" id="runBatch">执行批量分析</button>
                <button class="secondary-button" type="button" data-download-kind="results">下载历史结果 CSV</button>
            </div>
        </div>
    `;
}

function render_batch_ranking_page() {
    // 正式排名集中在主区域，其他结果列入待复核名单。
    const batch = state.batch_result;

    if (!batch) {
        return `
            ${page_intro(
                "排序结果",
                "完成一次批量分析后，这里会显示最近一次批量分析的完整排序和待复核名单。",
                `<button class="primary-button" type="button" data-action-select="run">去进行批量分析</button>`
            )}
            <div class="panel-card">
                <div class="empty-state">
                    <strong>暂无批量排序结果</strong>
                    <span>请先选择目标岗位和参与人才，执行批量分析。</span>
                </div>
            </div>
        `;
    }

    // 待复核名单与正式排序分开计算数量。
    const results = batch.results || [];
    const ranked = batch.ranked || [];
    const needs_review = batch.needs_review || [];

    return `
        ${page_intro(
            "排序结果",
            `${esc(batch.job?.title || "当前岗位")} · 最近一次批量分析的结果。正式排名只包含达到人工复核门槛的记录。`,
            `<button class="secondary-button" type="button" data-action-select="run">返回批量分析</button>`
        )}
        <div class="stat-grid">
            ${stat_card("参与人数", results.length, "本次纳入分析的人才")}
            ${stat_card("进入正式排序", ranked.length, "达到可进入人工复核门槛")}
            ${stat_card("待补证或核验", needs_review.length, "暂不参与正式排序")}
            ${stat_card("目标岗位", batch.job?.title || "—", "本次批量分析对应岗位")}
        </div>
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">RANKED CANDIDATES</span><h2>正式排序名单</h2><p>按双向综合评价分从高到低排列。</p></div>
                <span class="tag green">${ranked.length} 人</span>
            </div>
            ${ranked.length
                ? render_result_table(ranked, true)
                : `<div class="empty-state"><strong>暂无可进入正式排序的人员</strong><span>请查看待补证名单，完善资料并重新分析。</span></div>`}
        </div>
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">NEEDS REVIEW</span><h2>待补证与待核验名单</h2><p>以下记录未达到正式排序条件，不代表候选人必然不适合岗位。</p></div>
                <span class="tag">${needs_review.length} 人</span>
            </div>
            ${needs_review.length
                ? render_result_table(needs_review)
                : `<div class="empty-state"><strong>本次没有待补证记录</strong><span>所有参与分析的记录均已达到人工复核门槛。</span></div>`}
        </div>
    `;
}


const report_persona_config = {
    hr: {
        name: "招聘人员版",
        focus: "岗位硬条件、能力证据、岗位侧匹配度和招聘风险。",
        section: "岗位要求与能力证据",
        guidance: [
            "先核验硬性条件，再检查岗位侧能力指标。",
            "重点关注低分指标、缺失资料和待补证项目。",
            "所有筛选结论都应由招聘人员结合原始证据复核。"
        ],
        dimensionKey: "recruiter_dimensions"
    },
    candidate: {
        name: "求职者版",
        focus: "岗位与个人目标、偏好、工作条件及长期发展的适配程度。",
        section: "个人目标与岗位适配",
        guidance: [
            "重点查看求职者视角的匹配分和工作条件差距。",
            "向企业确认尚未提供的工作安排、成长机会和福利信息。",
            "结合个人实际目标决定是否继续沟通，不把分数当作唯一依据。"
        ],
        dimensionKey: "candidate_dimensions"
    },
    interviewer: {
        name: "面试官版",
        focus: "能力证据追问、评分一致性和面试复核重点。",
        section: "面试追问重点",
        guidance: [
            "优先围绕低分或未知指标设计结构化问题。",
            "要求候选人提供项目职责、行动过程和结果证据。",
            "对不同候选人使用一致的评价标准，避免无关因素影响判断。"
        ],
        dimensionKey: "both"
    },
    manager: {
        name: "人才发展管理者版",
        focus: "可迁移能力、能力差距、培养优先级与发展路径。",
        section: "能力发展与培养建议",
        guidance: [
            "识别当前能力与目标岗位之间的主要差距。",
            "优先补齐重要且证据不足的能力项。",
            "将评价结果转化为阶段性培养目标，并定期复核进展。"
        ],
        dimensionKey: "candidate_dimensions"
    }
};


function report_dimension_rows(result, persona) {
    // 按照报告角色选取对应的指标内容。
    let rows = [];

    if (persona === "hr") {
        rows = [...(result.recruiter_dimensions || [])];
    } else if (persona === "candidate" || persona === "manager") {
        rows = [...(result.candidate_dimensions || [])];
    } else {
        rows = [
            ...(result.recruiter_dimensions || []),
            ...(result.candidate_dimensions || [])
        ];
    }

    rows = rows.filter(item => item && item.score !== null && item.score !== undefined);

    if (persona === "interviewer" || persona === "manager") {
        rows.sort((a, b) => Number(a.score) - Number(b.score));
    } else {
        rows.sort((a, b) => Number(b.contribution || 0) - Number(a.contribution || 0));
    }

    return rows.slice(0, 10);
}


function render_persona_report_preview(result, persona) {
    // 保持同一匹配结果，按不同阅读对象展示重点。
    const config = report_persona_config[persona] || report_persona_config.hr;
    const score = result.scores || {};
    const rows = report_dimension_rows(result, persona);
    const actions = result.recommendations?.priority_actions || [];

    return `
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">PERSONA REPORT PREVIEW</span><h2>${esc(config.name)} · ${esc(config.section)}</h2></div>
                ${status_tag(score.status)}
            </div>
            <p class="notice-box">${esc(config.focus)}</p>
            <div class="stat-grid">
                ${stat_card("综合分", score.overall ?? "暂不可比较", "双向评价结果")}
                ${stat_card("岗位方", score.recruiter ?? "—", "岗位需求视角")}
                ${stat_card("求职者", score.candidate ?? "—", "个人目标视角")}
                ${stat_card("资料置信度", result.confidence?.score ?? "—", "资料完整程度")}
            </div>
            <div class="field-grid">
                <div class="list-item-card">
                    <strong>候选人</strong>
                    <p>${esc(result.meta?.candidate_name || "—")}</p>
                </div>
                <div class="list-item-card">
                    <strong>目标岗位</strong>
                    <p>${esc(result.meta?.job_title || "—")}</p>
                </div>
            </div>
        </div>
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">FOCUS DIMENSIONS</span><h2>${esc(config.section)}</h2><p>根据当前报告视角筛选的重点指标。</p></div>
                <span class="tag">${rows.length} 项</span>
            </div>
            ${rows.length ? `
                <div class="table-wrap">
                    <table class="data-table">
                        <thead><tr><th>指标</th><th>类别</th><th>得分</th><th>贡献</th><th>状态</th></tr></thead>
                        <tbody>
                            ${rows.map(item => `
                                <tr>
                                    <td><strong>${esc(item.name)}</strong></td>
                                    <td>${esc(item.category || "—")}</td>
                                    <td>${esc(item.score)}</td>
                                    <td>${esc(item.contribution ?? "—")}</td>
                                    <td>${esc(item.status || "—")}</td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            ` : `<div class="empty-state"><strong>暂无可展示的指标明细</strong><span>请确认所选记录包含完整评价维度。</span></div>`}
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">REVIEW GUIDANCE</span><h2>${esc(config.name)}关注事项</h2></div></div>
            <div class="list-stack">
                ${config.guidance.map((item, index) => `
                    <div class="list-item-card"><strong>${String(index + 1).padStart(2, "0")} · 复核建议</strong><p>${esc(item)}</p></div>
                `).join("")}
            </div>
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">ACTION ITEMS</span><h2>本次分析的后续行动</h2></div></div>
            <div class="list-stack">
                ${actions.length
                    ? actions.map(item => `<div class="list-item-card"><p>${esc(item)}</p></div>`).join("")
                    : `<div class="empty-state"><strong>暂无自动生成的行动建议</strong><span>请结合岗位要求和原始材料进行人工复核。</span></div>`}
            </div>
        </div>
    `;
}


function render_report_detail_main(result) {
    // 详情中保留分数、核验内容和已有证据。
    const score = result.scores || {};
    const dimensions = [
        ...(result.recruiter_dimensions || []),
        ...(result.candidate_dimensions || [])
    ].filter(item => item.score !== null && item.score !== undefined)
        .sort((a, b) => Number(b.contribution || 0) - Number(a.contribution || 0))
        .slice(0, 16);

    return `
        <div class="stat-grid">
            ${stat_card("综合分", score.overall ?? "暂不可比较", "双向评价结果")}
            ${stat_card("岗位方视角", score.recruiter ?? "—", "岗位适配程度")}
            ${stat_card("求职者视角", score.candidate ?? "—", "岗位对个人的适配程度")}
            ${stat_card("资料置信度", result.confidence?.score ?? "—", "资料完整程度")}
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">EXECUTIVE SUMMARY</span><h2>系统结论</h2></div></div>
            <p class="notice-box">${esc(result.executive_summary || "暂无结论。")}</p>
            ${(result.gates || []).length ? `
                <div class="list-stack" style="margin-top:14px">
                    ${(result.gates || []).map(item => `
                        <div class="list-item-card">
                            <strong>${esc(item.gate)}</strong>
                            <p>${item.status === "pass" ? "通过" : item.status === "fail" ? "不通过" : "未知 / 待补证"}</p>
                        </div>
                    `).join("")}
                </div>
            ` : ""}
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">KEY DIMENSIONS</span><h2>主要评价指标</h2><p>展示对本次综合结果贡献较高的指标。</p></div></div>
            ${dimensions.length ? `
                <div class="table-wrap">
                    <table class="data-table">
                        <thead><tr><th>评价视角</th><th>指标名称</th><th>类别</th><th>指标分</th><th>贡献</th></tr></thead>
                        <tbody>
                            ${dimensions.map(item => `
                                <tr>
                                    <td>${item.side === "recruiter" ? "岗位方" : "求职者"}</td>
                                    <td><strong>${esc(item.name)}</strong></td>
                                    <td>${esc(item.category || "—")}</td>
                                    <td>${esc(item.score)}</td>
                                    <td>${esc(item.contribution ?? "—")}</td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            ` : `<div class="empty-state"><strong>暂无指标明细</strong><span>当前报告没有可展示的完整指标数据。</span></div>`}
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">NEXT ACTIONS</span><h2>优先复核建议</h2></div></div>
            <div class="list-stack">
                ${(result.recommendations?.priority_actions || []).map(item => `
                    <div class="list-item-card"><p>${esc(item)}</p></div>
                `).join("") || `<div class="empty-state"><strong>暂无自动建议</strong><span>请结合原始资料进行人工复核。</span></div>`}
            </div>
            <div class="button-row" style="margin-top:16px">
                <button class="secondary-button" type="button" data-report-format="html">下载 HTML 报告</button>
                <button class="secondary-button" type="button" data-report-format="md">下载 Markdown</button>
                <button class="secondary-button" type="button" data-report-format="json">下载 JSON</button>
            </div>
        </div>
    `;
}


function render_reports() {
    // 历史报告从已保存匹配中选择。
    if (state.action === "persona") {
        return render_persona_reports();
    }

    const result = selected_report();

    return `
        ${page_intro("历史报告", "浏览已保存的匹配分析记录。点击任意记录的“查看”按钮，可在下方打开完整报告详情。")}
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">SAVED REPORTS</span><h2>历史匹配记录</h2></div>
                <span class="tag">${state.results.length} 条记录</span>
            </div>
            ${render_result_table(state.results, false)}
        </div>
        ${result && state.selected_result_detail?.result_id === result.result_id ? `
            <div class="panel-card">
                <div class="panel-heading">
                    <div><span class="section-kicker">REPORT DETAIL</span><h2>报告详情</h2><p>${esc(result.meta?.candidate_name)} · ${esc(result.meta?.job_title)}</p></div>
                    ${status_tag(result.scores?.status)}
                </div>
                ${render_report_detail_main(result)}
                <div class="button-row" style="margin-top:16px">
                    <button class="primary-button" type="button" data-action-select="persona">生成角色化报告</button>
                </div>
            </div>
        ` : `
            <div class="panel-card soft">
                <div class="empty-state"><strong>请选择一条历史记录</strong><span>点击上方记录的“查看”，这里将加载该条记录的完整评价详情。</span></div>
            </div>
        `}
    `;
}


function render_persona_reports() {
    // 选择角色后生成对应的报告预览。
    const result = selected_report();
    const report_options = state.results.map(item => `
        <option value="${esc(item.result_id)}" ${item.result_id === state.selected_result_id ? "selected" : ""}>
            ${esc(item.meta?.candidate_name || "未命名候选人")} · ${esc(item.meta?.job_title || "未命名岗位")} · ${esc((item.saved_at || "").slice(0, 10))}
        </option>
    `).join("");

    return `
        ${page_intro(
            "角色化报告",
            "针对不同使用者的工作目标，组织不同的指标重点、复核事项和报告内容。",
            `<button class="secondary-button" type="button" data-action-select="saved">返回历史报告</button>`
        )}
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">REPORT CONFIGURATION</span><h2>报告对象与视角</h2></div></div>
            <div class="field-grid">
                <div class="field">
                    <label for="reportResultSelect">选择匹配记录</label>
                    <select class="form-select" id="reportResultSelect">${report_options || `<option value="">暂无历史记录</option>`}</select>
                </div>
                <div class="field">
                    <label for="reportPersona">报告使用视角</label>
                    <select class="form-select" id="reportPersona">
                        <option value="hr" ${state.persona === "hr" ? "selected" : ""}>招聘人员版</option>
                        <option value="candidate" ${state.persona === "candidate" ? "selected" : ""}>求职者版</option>
                        <option value="interviewer" ${state.persona === "interviewer" ? "selected" : ""}>面试官版</option>
                        <option value="manager" ${state.persona === "manager" ? "selected" : ""}>人才发展管理者版</option>
                    </select>
                </div>
            </div>
            <div class="button-row" style="margin-top:16px">
                <button class="secondary-button" type="button" data-report-format="html">下载 HTML</button>
                <button class="secondary-button" type="button" data-report-format="md">下载 Markdown</button>
                <button class="secondary-button" type="button" data-report-format="json">下载 JSON</button>
            </div>
        </div>
        ${result && state.selected_result_detail?.result_id === result.result_id
            ? render_persona_report_preview(result, state.persona)
            : `<div class="panel-card"><div class="empty-state"><strong>正在加载报告详情</strong><span>完整指标和证据加载完成后，将生成当前视角的报告预览。</span></div></div>`}
    `;
}
function render_users() {
    // 普通用户和管理员看到的操作不同。
    if (state.action === "demo-data") {
        if (state.user.role !== "admin") {
            return `<div class="notice-box warning">无权访问该功能。</div>`;
        }

        const dataset = state.demo_status?.dataset_counts || {};
        const imported = state.demo_status?.imported_counts || {};

        return `
            ${page_intro(
                "演示数据管理",
                "管理员可将独立存放的模拟样本导入当前本地工作区，用于完整展示档案管理、双向匹配、批量排序和报告下载。"
            )}
            <div class="stat-grid">
                ${stat_card("人才样本", dataset.candidates ?? 0, "独立数据包中的虚构人才")}
                ${stat_card("岗位样本", dataset.jobs ?? 0, "独立数据包中的虚构岗位")}
                ${stat_card("匹配关系", dataset.matches ?? 0, "预设的人岗对应关系")}
                ${stat_card("当前已导入", imported.matches ?? 0, "当前管理员工作区中的演示结果")}
            </div>
            <div class="panel-card">
                <div class="panel-heading">
                    <div>
                        <span class="section-kicker">PRESENTATION DATA</span>
                        <h2>演示数据包</h2>
                        <p>数据包与日常业务数据分开保存，不会在首次启动时自动导入。</p>
                    </div>
                    <span class="tag amber">管理员专用</span>
                </div>
                <div class="field-grid">
                    <div class="list-item-card">
                        <strong>人才档案</strong>
                        <p>包含技能、教育背景、项目经历、成果证据、工作偏好和发展目标。</p>
                    </div>
                    <div class="list-item-card">
                        <strong>岗位资料</strong>
                        <p>包含岗位职责、必备技能、优先技能、经验要求、薪酬范围和工作方式。</p>
                    </div>
                    <div class="list-item-card">
                        <strong>匹配结果</strong>
                        <p>导入时调用当前网站的匹配引擎重新计算，不直接伪造评分结果。</p>
                    </div>
                </div>
                <div class="notice-box warning" style="margin-top:16px">
                    数据集中的姓名、经历、技能和岗位均为程序生成的虚构样本，仅用于软件功能演示和测试。
                    不对应真实个人、真实企业或真实招聘活动，不得作为真实运营记录或实际招聘依据。
                    导入后记录归属管理员，普通用户无法查看。
                </div>
                <div class="button-row" style="margin-top:18px">
                    <button class="primary-button" type="button" data-demo-import>
                        ${state.demo_status?.is_imported ? "重新导入演示数据" : "导入演示数据"}
                    </button>
                    <button class="secondary-button" type="button" data-demo-clear
                        ${state.demo_status?.is_imported ? "" : "disabled"}>
                        清除已导入的演示数据
                    </button>
                </div>
                <p class="muted-text" style="margin-top:14px">
                    ${state.demo_status?.is_imported
                        ? `当前已导入 ${imported.candidates || 0} 份人才、${imported.jobs || 0} 个岗位、${imported.matches || 0} 组匹配。再次导入会替换旧的演示数据，不会重复累加。`
                        : "当前尚未导入演示数据。点击上方按钮后，系统才会将样本写入本地 data 文件夹。"}
                </p>
            </div>
        `;
    }

    // 账号新增和列表查看是两种独立操作。
    if (state.action === "user-create" && state.user.role === "admin") {
        return `
            ${page_intro("新增用户", "为其他使用者创建独立账号。新账号拥有自己的个人工作区，不能访问其他普通用户的数据。")}
            <div class="panel-card">
                <div class="panel-heading">
                    <div><span class="section-kicker">CREATE USER</span><h2>创建普通用户账号</h2></div>
                    <span class="tag">管理员操作</span>
                </div>
                <div class="field-grid">
                    <div class="list-item-card">
                        <strong>账号隔离</strong>
                        <p>新用户只能查看和维护自己创建或导入的人才、岗位及分析结果。</p>
                    </div>
                    <div class="list-item-card">
                        <strong>密码管理</strong>
                        <p>创建时设置初始密码，管理员之后可以为普通用户重置密码。</p>
                    </div>
                </div>
                <div class="button-row" style="margin-top:18px">
                    <button class="primary-button" type="button" data-open-user>打开新增用户表单</button>
                    <button class="secondary-button" type="button" data-action-select="user-list">查看用户列表</button>
                </div>
            </div>
        `;
    }

    if (state.action === "password") {
        return `
            ${page_intro("修改登录密码", "设置并维护当前账号的登录密码。 ")}
            <div class="panel-card">
                <div class="panel-heading"><div><span class="section-kicker">PASSWORD SECURITY</span><h2>密码设置</h2></div></div>
                ${state.user.role === "admin" ? `
                    <div class="notice-box warning">当前账号不支持修改密码。</div>
                ` : `
                    <form id="changePasswordForm">
                        <div class="field-grid">
                            <div class="field full"><label for="oldPassword">原密码</label><input class="form-control" id="oldPassword" type="password" required></div>
                            <div class="field"><label for="newPassword">新密码</label><input class="form-control" id="newPassword" type="password" minlength="6" required></div>
                            <div class="field"><label for="confirmPassword">确认新密码</label><input class="form-control" id="confirmPassword" type="password" minlength="6" required></div>
                        </div>
                        <div class="button-row" style="margin-top:18px"><button class="primary-button" type="submit">保存新密码</button></div>
                    </form>
                `}
            </div>
        `;
    }

    if (state.action === "user-list" && state.user.role === "admin") {
        return `
            ${page_intro(
                "用户列表管理",
                "管理员可以查看、修改和删除普通用户账号，并为其他用户重置密码。",
                `<button class="primary-button" type="button" data-open-user>＋ 新增用户</button>`
            )}
            <div class="panel-card">
                <div class="toolbar-row">
                    <input class="search-input" id="tableSearch" value="${esc(state.search)}" placeholder="搜索账号或显示名称">
                    <span class="tag">共 ${state.users.length} 个账号</span>
                    <button class="secondary-button" type="button" data-download-kind="users">导出用户信息</button>
                </div>
                <div class="table-wrap">
                    <table class="data-table">
                        <thead><tr><th>账号</th><th>显示名称</th><th>角色</th><th>注册时间</th><th>最近登录</th><th>操作</th></tr></thead>
                        <tbody>
                            ${state.users.filter(item => `${item.username} ${item.display_name}`.toLowerCase().includes(state.search.toLowerCase())).map(item => `
                                <tr>
                                    <td><strong>${esc(item.fixed ? "系统管理账号" : item.username)}</strong>${item.fixed ? `<span class="tag amber">固定</span>` : ""}</td>
                                    <td>${esc(item.display_name || "—")}</td>
                                    <td>${item.role === "admin" ? `<span class="tag green">管理员</span>` : `<span class="tag">普通用户</span>`}</td>
                                    <td>${esc((item.created_at || "").slice(0, 10) || "—")}</td>
                                    <td>${esc((item.last_login || "").replace("T", " ").slice(0, 16) || "尚未登录")}</td>
                                    <td>
                                        ${item.fixed ? `<span class="tag gray">不可修改</span>` : `
                                            <button class="small-button" type="button" data-edit-user="${esc(item.id)}">编辑</button>
                                            <button class="small-button" type="button" data-delete-user="${esc(item.id)}">删除</button>
                                        `}
                                    </td>
                                </tr>
                            `).join("") || `<tr><td colspan="6" class="table-empty">没有匹配的用户。</td></tr>`}
                        </tbody>
                    </table>
                </div>
            </div>
            <div class="notice-box warning">系统管理账号由系统维护，不支持修改或删除。</div>
        `;
    }

    return `
        ${page_intro("我的账号", "查看当前账号信息，确认本地工作空间的登录身份。")}
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">MY ACCOUNT</span><h2>账号资料</h2></div></div>
            <div class="user-card">
                <span class="user-avatar">${esc((state.user.display_name || state.user.username).slice(0, 1))}</span>
                <div><strong>${esc(state.user.display_name || state.user.username)}</strong><small>${esc(state.user.fixed ? "系统管理账号" : state.user.username)}</small></div>
                <span class="tag ${state.user.role === "admin" ? "green" : ""}">${state.user.role === "admin" ? "系统管理员" : "普通用户"}</span>
            </div>
            <div class="field-grid" style="margin-top:18px">
                <div class="field"><label>账号</label><input class="form-control" value="${esc(state.user.fixed ? "系统管理账号" : state.user.username)}" readonly></div>
                <div class="field"><label>账号类型</label><input class="form-control" value="${state.user.role === "admin" ? "系统管理员" : "普通用户"}" readonly></div>
            </div>
        </div>
        ${state.user.role === "admin" ? `
            <div class="panel-card soft">
                <div class="panel-heading"><div><span class="section-kicker">ADMIN CENTER</span><h2>管理员权限</h2></div></div>
                <div class="button-row">
                    <button class="primary-button" type="button" data-action-select="user-list">管理全部用户</button>
                    <button class="secondary-button" type="button" data-action-select="user-create">新增用户</button>
                </div>
            </div>
        ` : ""}
    `;
}

function render_result_table(rows, show_rank = false) {
    // 只有排序页面要求时才显示名次列。
    if (!rows || !rows.length) {
        return `<div class="empty-state"><span class="empty-icon">⇄</span><strong>暂时没有匹配记录</strong><span>完成一次双向匹配后，结果会保存在这里。</span></div>`;
    }

    return `
        <div class="table-wrap">
            <table class="data-table">
                <thead><tr>
                    ${show_rank ? "<th>排名</th>" : ""}
                    <th>候选人</th><th>岗位</th><th>综合分</th><th>岗位方</th><th>求职者</th><th>状态</th><th>操作</th>
                </tr></thead>
                <tbody>
                    ${rows.map((item, index) => {
                        const score = item.scores || {};
                        const meta = item.meta || {};

                        return `
                            <tr>
                                ${show_rank ? `<td><strong>${item.rank || index + 1}</strong></td>` : ""}
                                <td><strong>${esc(meta.candidate_name)}</strong></td>
                                <td>${esc(meta.job_title)}</td>
                                <td>${score.overall === null || score.overall === undefined ? "—" : esc(score.overall)}</td>
                                <td>${esc(score.recruiter ?? "—")}</td>
                                <td>${esc(score.candidate ?? "—")}</td>
                                <td>${status_tag(score.status)}</td>
                                <td><button class="small-button" type="button" data-view-result="${esc(item.result_id)}">查看</button></td>
                            </tr>
                        `;
                    }).join("")}
                </tbody>
            </table>
        </div>
    `;
}

function status_tag(status) {
    // 把后端状态转换为页面里的中文名称。
    const label = status_names[status] || "待复核";
    const color = status === "ready_for_review"
        ? "green"
        : status === "hard_failure"
            ? "red"
            : status === "hard_requirement_unverified"
                ? "amber"
                : "gray";

    return `<span class="tag ${color}">${esc(label)}</span>`;
}

function render_result_side(result, report_mode = false) {
    // 侧栏只显示当前匹配的关键数据和操作。
    const score = result.scores || {};
    const overall = score.overall === null || score.overall === undefined ? "—" : score.overall;
    const dimensions = [
        ["岗位方视角", score.recruiter],
        ["求职者视角", score.candidate],
        ["资料置信度", result.confidence?.score]
    ];

    return `
        <div class="panel-card">
            <div class="panel-heading">
                <div><span class="section-kicker">${report_mode ? "REPORT PREVIEW" : "MATCH RESULT"}</span><h3>双向评价结果</h3></div>
                ${status_tag(score.status)}
            </div>
            <div class="result-score">${esc(overall)}<small>${overall === "—" ? "" : "分"}</small></div>
            <div class="score-list">
                ${dimensions.map(item => {
                    const value = item[1];
                    const width = Math.max(0, Math.min(100, Number(value) || 0));

                    return `
                        <div class="score-row">
                            <span>${esc(item[0])}</span>
                            <div class="score-track"><div class="score-fill" style="width:${width}%"></div></div>
                            <span class="score-number">${value === null || value === undefined ? "—" : esc(value)}</span>
                        </div>
                    `;
                }).join("")}
            </div>
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">EXECUTIVE SUMMARY</span><h3>系统结论</h3></div></div>
            <p class="notice-box">${esc(result.executive_summary || "暂无结论。")}</p>
            ${result.gates?.length ? `
                <div style="margin-top:13px">
                    <strong style="color:#456b88;font-size:13px">硬性条件</strong>
                    ${result.gates.map(item => `
                        <div class="hard-row">
                            <span class="hard-name">${esc(item.gate)}</span>
                            <span class="hard-status ${esc(item.status)}">${item.status === "pass" ? "通过" : item.status === "fail" ? "不通过" : "未知"}</span>
                        </div>
                    `).join("")}
                </div>
            ` : ""}
        </div>
        <div class="panel-card">
            <div class="panel-heading"><div><span class="section-kicker">NEXT ACTIONS</span><h3>优先复核建议</h3></div></div>
            <div class="list-stack">
                ${(result.recommendations?.priority_actions || []).map(item => `
                    <div class="list-item-card"><p>${esc(item)}</p></div>
                `).join("") || `<div class="list-item-card"><p>暂无建议。</p></div>`}
            </div>
            <div class="button-row" style="margin-top:14px">
                <button class="secondary-button" type="button" data-report-format="html" data-report-id="${esc(result.result_id)}">下载HTML报告</button>
                <button class="secondary-button" type="button" data-report-format="json" data-report-id="${esc(result.result_id)}">下载JSON</button>
            </div>
        </div>
    `;
}

function selected_report() {
    // 优先使用已经加载的完整报告。
    if (
        state.selected_result_detail
        && state.selected_result_detail.result_id === state.selected_result_id
    ) {
        return state.selected_result_detail;
    }

    return state.results.find(item => item.result_id === state.selected_result_id)
        || state.results[0]
        || null;
}

function render_result_details(result) {
    const rows = [
        ["候选人", result.meta?.candidate_name],
        ["目标岗位", result.meta?.job_title],
        ["匹配状态", status_names[result.scores?.status] || result.scores?.status],
        ["综合分", result.scores?.overall ?? "暂不可比较"],
        ["生成时间", result.meta?.generated_at]
    ];

    return rows.map(item => `
        <div class="side-stat"><span>${esc(item[0])}</span><strong>${esc(item[1])}</strong></div>
    `).join("");
}

function parse_skill_lines(text, is_job = false) {
    // 表单中每行技能包含名称和可选的熟练程度等信息。
    return String(text || "")
        .split(/\r?\n/)
        .map(line => line.trim())
        .filter(Boolean)
        .map(line => {
            const parts = line.split("|").map(item => item.trim());
            const item = {
                name: parts[0] || ""
            };

            if (parts[1]) {
                item.level = number_value(parts[1]);
            }

            if (parts[2]) {
                item.years = number_value(parts[2]);
            }

            // 岗位记录硬条件，人才记录技能证据。
            if (is_job) {
                item.hard = String(parts[3] || "false").toLowerCase() === "true";
            } else if (parts[3]) {
                item.evidence = parts[3];
            }

            return item;
        });
}

function parse_extra_json(value) {
    // 扩展字段以 JSON 对象录入。
    if (!String(value || "").trim()) {
        return {};
    }

    const data = JSON.parse(value);

    if (!data || Array.isArray(data) || typeof data !== "object") {
        throw new Error("扩展资料必须是JSON对象。");
    }

    return data;
}

function extra_fields(item, known_fields) {
    // 编辑档案时保留表单没有单独列出的字段。
    const extra = {};

    Object.keys(item || {}).forEach(key => {
        if (!known_fields.includes(key) && key !== "id" && key !== "owner_id" && key.endsWith("_at") === false) {
            extra[key] = item[key];
        }
    });

    return JSON.stringify(extra, null, 2);
}

function field_html(label, name, value = "", type = "text", full = false, hint = "") {
    // 根据字段类型拼出对应的输入控件。
    const input = type === "textarea"
        ? `<textarea class="form-textarea" name="${name}" rows="3">${esc(value)}</textarea>`
        : `<input class="form-control" name="${name}" type="${type}" value="${esc(value)}">`;

    return `
        <div class="field ${full ? "full" : ""}">
            <label>${esc(label)}</label>
            ${input}
            ${hint ? `<small>${esc(hint)}</small>` : ""}
        </div>
    `;
}

function open_modal(kind, item = null) {
    // 不同资料类型共用一个弹窗。
    state.editing_record = item;
    const modal = $("#modalLayer");
    const fields = $("#modalFields");
    const form = $("#modalForm");

    form.dataset.kind = kind;
    form.dataset.id = item?.id || "";
    modal.classList.remove("hidden");

    if (kind === "candidate") {
        const known = [
            "name", "target_roles", "summary", "skills", "skills_confirmed_complete",
            "experience_years", "education", "industries", "preferred_locations",
            "preferred_work_modes", "salary_expectation", "availability", "growth_goals"
        ];

        $("#modalTitle").textContent = item ? "编辑人才档案" : "新增人才档案";
        fields.innerHTML = `
            ${field_html("姓名 / 人才名称", "name", item?.name || "")}
            ${field_html("工作年限", "experience_years", item?.experience_years ?? "", "number")}
            ${field_html("目标岗位（逗号分隔）", "target_roles", edit_value(item?.target_roles))}
            ${field_html("教育程度", "education_level", item?.education?.[0]?.level || "")}
            ${field_html("专业 / 学习领域", "education_field", item?.education?.[0]?.field || "")}
            ${field_html("毕业院校", "education_school", item?.education?.[0]?.school || "")}
            ${field_html("技能（每行：名称|熟练度|年限|证据）", "skills_text", (item?.skills || []).map(row => [row.name, row.level, row.years, row.evidence].filter(value => value !== undefined).join("|")).join("\n"), "textarea", true)}
            ${field_html("技能资料是否已确认完整（true/false）", "skills_complete", item?.skills_confirmed_complete ? "true" : "false")}
            ${field_html("行业经历（逗号分隔）", "industries", edit_value(item?.industries))}
            ${field_html("意向地点（逗号分隔）", "preferred_locations", edit_value(item?.preferred_locations))}
            ${field_html("办公偏好（逗号分隔）", "preferred_work_modes", edit_value(item?.preferred_work_modes))}
            ${field_html("薪资期望最低值", "salary_min", item?.salary_expectation?.min ?? "", "number")}
            ${field_html("薪资期望最高值", "salary_max", item?.salary_expectation?.max ?? "", "number")}
            ${field_html("可到岗日期", "availability", item?.availability || "")}
            ${field_html("成长目标（逗号分隔）", "growth_goals", edit_value(item?.growth_goals), "text", true)}
            ${field_html("个人简介", "summary", item?.summary || "", "textarea", true)}
            ${field_html("其他扩展资料 JSON", "other_json", item ? extra_fields(item, known) : "{}", "textarea", true, "可填写经历、量化成果、证据、工作偏好等更多字段；保存时与上方信息合并。")}
        `;
    }

    if (kind === "job") {
        const known = [
            "title", "summary", "responsibilities", "required_skills", "preferred_skills",
            "min_experience_years", "experience_hard", "education", "location",
            "work_modes", "salary_range", "availability_required", "growth_offerings"
        ];

        $("#modalTitle").textContent = item ? "编辑岗位资料" : "新增岗位资料";
        fields.innerHTML = `
            ${field_html("岗位名称", "title", item?.title || "")}
            ${field_html("工作地点", "location", item?.location || "")}
            ${field_html("最低工作年限", "min_experience_years", item?.min_experience_years ?? "", "number")}
            ${field_html("经验是否为硬条件（true/false）", "experience_hard", item?.experience_hard ? "true" : "false")}
            ${field_html("必备技能（每行：名称|等级|年限|是否硬条件true/false）", "required_skills_text", (item?.required_skills || []).map(row => [row.name, row.level, row.years, row.hard].filter(value => value !== undefined).join("|")).join("\n"), "textarea", true)}
            ${field_html("优先技能（每行：名称|等级|年限）", "preferred_skills_text", (item?.preferred_skills || []).map(row => [row.name, row.level, row.years].filter(value => value !== undefined).join("|")).join("\n"), "textarea", true)}
            ${field_html("学历最低要求", "education_min_level", item?.education?.min_level || "")}
            ${field_html("学历是否为硬条件（true/false）", "education_hard", item?.education?.hard ? "true" : "false")}
            ${field_html("工作方式（逗号分隔）", "work_modes", edit_value(item?.work_modes))}
            ${field_html("薪资最低值", "salary_min", item?.salary_range?.min ?? "", "number")}
            ${field_html("薪资最高值", "salary_max", item?.salary_range?.max ?? "", "number")}
            ${field_html("要求到岗日期", "availability_required", item?.availability_required || "")}
            ${field_html("成长机会（逗号分隔）", "growth_offerings", edit_value(item?.growth_offerings), "text", true)}
            ${field_html("岗位职责（逗号分隔）", "responsibilities", edit_value(item?.responsibilities), "textarea", true)}
            ${field_html("岗位简介", "summary", item?.summary || "", "textarea", true)}
            ${field_html("其他扩展资料 JSON", "other_json", item ? extra_fields(item, known) : "{}", "textarea", true, "可补充团队文化、福利、晋升、工作节奏等岗位信息。")}
        `;
    }

    if (kind === "user-create" || kind === "user-edit") {
        $("#modalTitle").textContent = kind === "user-create" ? "新增用户账号" : "编辑用户账号";
        fields.innerHTML = `
            ${field_html("登录账号", "username", item?.username || "")}
            ${field_html("显示名称", "display_name", item?.display_name || "")}
            ${field_html(kind === "user-create" ? "初始密码" : "重置密码（留空则不修改）", kind === "user-create" ? "password" : "new_password", "", "password")}
            <div class="field full"><small>只能创建或修改普通用户账号。系统固定管理员账号不在此列表中修改。</small></div>
        `;
    }

    if (kind === "reassess") {
        $("#modalTitle").textContent = "补充证据并重新评价";
        fields.innerHTML = `
            <div class="field full">
                <label>补充证据 JSON</label>
                <textarea class="form-textarea" name="evidence_update" rows="9">{
  "ownership_evidence": ["补充项目负责范围和交付结果"],
  "problem_solving_evidence": ["补充问题定位与解决证据"]
}</textarea>
                <small>填写需要补充或修正的候选人字段。系统会保存更新后的档案并重新计算。</small>
            </div>
        `;
    }

    $("#modalSubmit").textContent = kind === "user-edit" ? "保存修改" : "保存";
}

function close_modal() {
    state.editing_record = null;
    $("#modalLayer").classList.add("hidden");
    $("#modalForm").reset();
}

function build_candidate(form_data, item) {
    // 把人才表单转换成后端使用的字段。
    const other = parse_extra_json(form_data.get("other_json"));
    const candidate = {
        ...other,
        name: String(form_data.get("name") || "").trim(),
        experience_years: number_value(form_data.get("experience_years")),
        target_roles: split_list(form_data.get("target_roles")),
        skills: null,
        skills_confirmed_complete: String(form_data.get("skills_complete")).toLowerCase() === "true",
        industries: split_list(form_data.get("industries")),
        preferred_locations: split_list(form_data.get("preferred_locations")),
        preferred_work_modes: split_list(form_data.get("preferred_work_modes")),
        availability: String(form_data.get("availability") || "").trim(),
        growth_goals: split_list(form_data.get("growth_goals")),
        summary: String(form_data.get("summary") || "").trim()
    };

    // 薪资的上下限分别读取，空值仍留空。
    const salary_min = number_value(form_data.get("salary_min"));
    const salary_max = number_value(form_data.get("salary_max"));

    if (salary_min !== null || salary_max !== null) {
        candidate.salary_expectation = {
            min: salary_min,
            max: salary_max,
            currency: "CNY",
            period: "month"
        };
    }

    // 技能字段需要转换为数组才能送给评分引擎。
    const skill_rows = parse_skill_lines(form_data.get("skills_text"));
    const skills_complete = String(form_data.get("skills_complete")).toLowerCase() === "true";

    candidate.skills = skill_rows.length
        ? skill_rows
        : skills_complete
            ? []
            : null;

    const education_level = String(form_data.get("education_level") || "").trim();

    if (education_level) {
        candidate.education = [{
            level: education_level,
            field: String(form_data.get("education_field") || "").trim(),
            school: String(form_data.get("education_school") || "").trim()
        }];
    }

    if (item?.id) {
        candidate.id = item.id;
    }

    return candidate;
}

function build_job(form_data, item) {
    // 岗位表单采用与保存接口一致的字段名。
    const other = parse_extra_json(form_data.get("other_json"));
    const job = {
        ...other,
        title: String(form_data.get("title") || "").trim(),
        location: String(form_data.get("location") || "").trim(),
        min_experience_years: number_value(form_data.get("min_experience_years")),
        experience_hard: String(form_data.get("experience_hard")).toLowerCase() === "true",
        required_skills: parse_skill_lines(form_data.get("required_skills_text"), true),
        preferred_skills: parse_skill_lines(form_data.get("preferred_skills_text")),
        work_modes: split_list(form_data.get("work_modes")),
        availability_required: String(form_data.get("availability_required") || "").trim(),
        growth_offerings: split_list(form_data.get("growth_offerings")),
        responsibilities: split_list(form_data.get("responsibilities")),
        summary: String(form_data.get("summary") || "").trim()
    };

    // 薪资区间需要两个独立数值。
    const salary_min = number_value(form_data.get("salary_min"));
    const salary_max = number_value(form_data.get("salary_max"));

    if (salary_min !== null || salary_max !== null) {
        job.salary_range = {
            min: salary_min,
            max: salary_max,
            currency: "CNY",
            period: "month"
        };
    }

    const education_level = String(form_data.get("education_min_level") || "").trim();

    if (education_level) {
        job.education = {
            min_level: education_level,
            hard: String(form_data.get("education_hard")).toLowerCase() === "true"
        };
    }

    if (item?.id) {
        job.id = item.id;
    }

    return job;
}

async function modal_submit(event) {
    // 根据弹窗类型提交新增、编辑或补证请求。
    event.preventDefault();

    const form = event.currentTarget;
    const kind = form.dataset.kind;
    const id = form.dataset.id;
    const data = new FormData(form);

    try {
        if (kind === "candidate") {
            const old = state.editing_record?.id === id
                ? state.editing_record
                : state.candidates.find(item => item.id === id);
            const payload = build_candidate(data, old);

            if (!payload.name) {
                throw new Error("人才姓名不能为空。");
            }

            await api("/api/candidates", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            close_modal();
            await refresh_data();
            state.selected_candidate_id = payload.id || state.candidates[0]?.id || "";

            if (!id && state.module === "candidates" && state.action === "create") {
                state.action = "list";
            }

            render();
            toast("人才档案已保存。");
            return;
        }

        if (kind === "job") {
            const old = state.editing_record?.id === id
                ? state.editing_record
                : state.jobs.find(item => item.id === id);
            const payload = build_job(data, old);

            if (!payload.title) {
                throw new Error("岗位名称不能为空。");
            }

            await api("/api/jobs", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            close_modal();
            await refresh_data();
            state.selected_job_id = payload.id || state.jobs[0]?.id || "";

            if (!id && state.module === "jobs" && state.action === "create") {
                state.action = "list";
            }

            render();
            toast("岗位资料已保存。");
            return;
        }

        if (kind === "user-create") {
            await api("/api/users", {
                method: "POST",
                body: JSON.stringify({
                    username: data.get("username"),
                    display_name: data.get("display_name"),
                    password: data.get("password")
                })
            });

            close_modal();
            await refresh_data();

            if (state.module === "users" && state.action === "user-create") {
                state.action = "user-list";
            }

            render();
            toast("用户账号已创建。");
            return;
        }

        if (kind === "user-edit") {
            await api(`/api/users/${encodeURIComponent(id)}`, {
                method: "POST",
                body: JSON.stringify({
                    username: data.get("username"),
                    display_name: data.get("display_name"),
                    new_password: data.get("new_password")
                })
            });

            close_modal();
            await refresh_data();
            render();
            toast("用户账号已更新。");
            return;
        }

        // 补证请求会引用上一次评价结果。
        if (kind === "reassess") {
            const evidence_update = JSON.parse(data.get("evidence_update"));
            const candidate_id = state.selected_candidate_id;
            const job_id = state.selected_job_id;

            const result = await api("/api/reassess", {
                method: "POST",
                body: JSON.stringify({
                    candidate_id: candidate_id,
                    job_id: job_id,
                    profile: state.profile,
                    previous_result_id: state.latest_result?.result_id || "",
                    evidence_update: evidence_update
                })
            });

            close_modal();
            state.latest_result = result;
            state.selected_result_id = result.result_id;
            await refresh_data();
            render();
            toast("补证完成，已重新计算。");
        }
    } catch (error) {
        toast(error.message);
    }
}

async function run_match() {
    // 单组匹配只提交当前选中的两份档案。
    const candidate_id = $("#matchCandidate")?.value;
    const job_id = $("#matchJob")?.value;

    if (!candidate_id || !job_id) {
        toast("请先建立人才档案和岗位资料。");
        return;
    }

    state.selected_candidate_id = candidate_id;
    state.selected_job_id = job_id;
    state.profile = $("#matchProfile").value;

    // 计算时先锁住按钮，避免重复提交。
    const button = $("#runMatch");
    button.disabled = true;
    button.textContent = "正在计算…";

    try {
        const result = await api("/api/match", {
            method: "POST",
            body: JSON.stringify({
                candidate_id: candidate_id,
                job_id: job_id,
                profile: state.profile
            })
        });

        state.latest_result = result;
        state.selected_result_id = result.result_id;
        await refresh_data();
        render();
        toast("双向匹配完成，结果已保存。");
    } catch (error) {
        toast(error.message);
    } finally {
        if ($("#runMatch")) {
            $("#runMatch").disabled = false;
            $("#runMatch").textContent = "开始双向匹配";
        }
    }
}

async function run_hard_check() {
    // 把选中的人才和岗位送到硬条件接口。
    const candidate_id = $("#hardCandidate")?.value;
    const job_id = $("#hardJob")?.value;

    if (!candidate_id || !job_id) {
        toast("请先选择人才档案和岗位。");
        return;
    }

    // 记住本次选中的对象。
    state.selected_candidate_id = candidate_id;
    state.selected_job_id = job_id;

    try {
        state.hard_result = await api("/api/hard-check", {
            method: "POST",
            body: JSON.stringify({
                candidate_id: candidate_id,
                job_id: job_id
            })
        });

        render();
        toast("硬条件核验完成。");
    } catch (error) {
        toast(error.message);
    }
}

async function run_reassess() {
    // 补充证据必须先通过 JSON 格式检查。
    const candidate_id = $("#reassessCandidate")?.value;
    const job_id = $("#reassessJob")?.value;

    if (!candidate_id || !job_id) {
        toast("请先选择人才档案和目标岗位。");
        return;
    }

    // 补证内容不合法时，不发送后端请求。
    let evidence_update;

    try {
        evidence_update = JSON.parse($("#reassessEvidence")?.value || "{}");
    } catch (error) {
        toast("补充证据不是有效的 JSON，请检查括号、引号和逗号。");
        return;
    }

    if (!evidence_update || Array.isArray(evidence_update) || typeof evidence_update !== "object") {
        toast("补充证据必须是 JSON 对象。");
        return;
    }

    // 重评过程中暂停按钮，避免同一个请求被连续发送。
    const button = $("#runReassess");
    button.disabled = true;
    button.textContent = "正在重新评价…";

    try {
        const result = await api("/api/reassess", {
            method: "POST",
            body: JSON.stringify({
                candidate_id: candidate_id,
                job_id: job_id,
                profile: state.profile,
                previous_result_id: state.latest_result?.result_id || "",
                evidence_update: evidence_update
            })
        });

        state.latest_result = result;
        state.selected_result_id = result.result_id;
        state.selected_result_detail = result;
        state.selected_candidate_id = candidate_id;
        state.selected_job_id = job_id;
        await refresh_data();
        state.selected_result_detail = result;
        render();
        toast("补证完成，已生成新的匹配结果。");
    } catch (error) {
        toast("补证重评失败：" + error.message);
    } finally {
        if ($("#runReassess")) {
            $("#runReassess").disabled = false;
            $("#runReassess").textContent = "保存证据并重新评价";
        }
    }
}


async function run_batch() {
    // 批量接口一次处理所有勾选的人才。
    const job_id = $("#batchJob")?.value;

    if (!job_id) {
        toast("请先选择目标岗位。");
        return;
    }

    // 全选和手动勾选都从实际选中的输入框取编号。
    const candidate_ids = [...document.querySelectorAll('input[name="batchCandidate"]:checked')]
        .map(input => input.value);

    if (!candidate_ids.length) {
        toast("请至少选择一名候选人。");
        return;
    }

    try {
        state.batch_result = await api("/api/batch-match", {
            method: "POST",
            body: JSON.stringify({
                job_id: job_id,
                candidate_ids: candidate_ids,
                profile: $("#batchProfile").value
            })
        });

        await refresh_data();
        render();
        toast(`批量分析完成，共处理 ${state.batch_result.results.length} 人。`);
    } catch (error) {
        toast(error.message);
    }
}

async function change_password(event) {
    // 先检查确认密码，再由后端核验原密码。
    event.preventDefault();

    const old_password = $("#oldPassword").value;
    const new_password = $("#newPassword").value;
    const confirm_password = $("#confirmPassword").value;

    // 两次新密码不一致时不必请求服务端。
    if (new_password !== confirm_password) {
        toast("两次输入的新密码不一致。");
        return;
    }

    try {
        await api("/api/auth/password", {
            method: "POST",
            body: JSON.stringify({
                old_password: old_password,
                new_password: new_password
            })
        });

        $("#changePasswordForm").reset();
        toast("密码已修改。");
    } catch (error) {
        toast(error.message);
    }
}

async function remove_record(type, id) {
    // 删除前让用户确认，避免误操作。
    const label = type === "candidates" ? "人才档案" : type === "jobs" ? "岗位" : "用户账号";

    if (!confirm(`确定删除这条${label}吗？`)) {
        return;
    }

    try {
        await api(`/api/${type}/${encodeURIComponent(id)}`, {
            method: "DELETE"
        });

        await refresh_data();
        render();
        toast("记录已删除。");
    } catch (error) {
        toast(error.message);
    }
}

function selected_download_url() {
    // 根据当前模块和操作确定报告下载地址。
    if (state.module === "overview") {
        return "/api/export?kind=overview&format=json";
    }

    if (state.module === "candidates") {
        return "/api/export?kind=candidates&format=json";
    }

    if (state.module === "jobs") {
        return "/api/export?kind=jobs&format=json";
    }

    if (state.module === "matching") {
        const result = state.latest_result || state.results[0];

        if (!result) {
            return "";
        }

        return `/api/report?id=${encodeURIComponent(result.result_id)}&format=html&persona=hr`;
    }

    if (state.module === "metrics") {
        return "/api/export?kind=metrics&format=csv";
    }

    if (state.module === "hard") {
        return `/api/export?kind=hard-check&format=json&candidate_id=${encodeURIComponent(state.selected_candidate_id)}&job_id=${encodeURIComponent(state.selected_job_id)}`;
    }

    if (state.module === "batch") {
        return "/api/export?kind=results&format=csv";
    }

    if (state.module === "reports") {
        const result = selected_report();

        if (!result) {
            return "";
        }

        return `/api/report?id=${encodeURIComponent(result.result_id)}&format=html&persona=${encodeURIComponent(state.persona)}`;
    }

    // 用户列表导出受管理员角色限制。
    if (state.module === "users" && state.user.role === "admin") {
        return "/api/export?kind=users&format=csv";
    }

    return "";
}

function download_url(url) {
    // 浏览器按原地址下载，不在页面里重新生成文件。
    if (!url) {
        toast("当前没有可下载的报告或数据。");
        return;
    }

    const link = document.createElement("a");
    link.href = url;
    link.download = "";
    document.body.appendChild(link);
    link.click();
    link.remove();
}

function download_report() {
    download_url(selected_download_url());
}

function handle_report_format(button) {
    // 不同文件格式共用下载入口。
    const result = button.dataset.reportId
        ? state.results.find(item => item.result_id === button.dataset.reportId)
        : selected_report();

    if (!result) {
        toast("没有找到要导出的报告。");
        return;
    }

    const format = button.dataset.reportFormat || "html";
    const persona = $("#reportPersona")?.value || state.persona;
    state.persona = persona;

    download_url(
        `/api/report?id=${encodeURIComponent(result.result_id)}&format=${encodeURIComponent(format)}&persona=${encodeURIComponent(persona)}`
    );
}

async function import_demo_data() {
    // 演示数据入口仅在管理员工作区使用。
    if (state.user?.role !== "admin") {
        toast("仅管理员可以导入演示数据。");
        return;
    }

    const ok = confirm(
        "确定导入模拟演示数据吗？所有样本均为虚构内容，导入后仅管理员可见。"
    );

    if (!ok) {
        return;
    }

    try {
        // 导入由后端完成，前端等待导入结果。
        const result = await api("/api/admin/console/presentation-kit/load", {
            method: "POST",
            body: JSON.stringify({confirm: true})
        });

        await refresh_data();
        state.latest_result = null;
        state.hard_result = null;
        state.batch_result = null;
        state.module = "users";
        state.action = "demo-data";
        render();

        const counts = result.imported_counts || {};
        toast(`导入完成：${counts.candidates || 0} 人、${counts.jobs || 0} 个岗位、${counts.matches || 0} 组匹配。`);
    } catch (error) {
        toast("演示数据导入失败：" + error.message);
    }
}


async function clear_demo_data() {
    // 清除操作先二次确认。
    if (state.user?.role !== "admin") {
        toast("仅管理员可以清除演示数据。");
        return;
    }

    const ok = confirm(
        "确定清除已导入的模拟演示数据吗？真实业务记录不会受到影响。"
    );

    if (!ok) {
        return;
    }

    try {
        // 清理后刷新总览中的数据数量。
        const result = await api("/api/admin/console/presentation-kit/clear", {
            method: "POST",
            body: JSON.stringify({confirm: true})
        });

        await refresh_data();
        state.latest_result = null;
        state.hard_result = null;
        state.batch_result = null;
        state.module = "users";
        state.action = "demo-data";
        render();

        const counts = result.removed_counts || {};
        toast(`已清除演示数据：${counts.candidates || 0} 人、${counts.jobs || 0} 个岗位、${counts.matches || 0} 组匹配。`);
    } catch (error) {
        toast("清除演示数据失败：" + error.message);
    }
}


async function import_json_file(file) {
    // 读取本地文件并按当前资料类型导入。
    if (!file) {
        return;
    }

    try {
        const data = JSON.parse(await file.text());
        let payload = {};

        if (Array.isArray(data.candidates) || Array.isArray(data.jobs)) {
            payload = {
                candidates: data.candidates || [],
                jobs: data.jobs || []
            };
        } else if (data.title || data.required_skills) {
            payload.jobs = [data];
        } else {
            payload.candidates = [data];
        }

        const result = await api("/api/import", {
            method: "POST",
            body: JSON.stringify(payload)
        });

        await refresh_data();

        if (state.module === "candidates" || state.module === "jobs") {
            state.action = "list";
        }

        render();
        toast(`导入完成：人才 ${result.candidates} 条，岗位 ${result.jobs} 条。`);
    } catch (error) {
        toast("导入失败：" + error.message);
    }

    $("#importFile").value = "";
}

function download_kind(kind) {
    // 根据资料类别选择对应的导出接口。
    if (kind === "metrics-json") {
        download_url("/api/export?kind=metrics&format=json");
        return;
    }

    if (kind === "hard-check") {
        download_url(`/api/export?kind=hard-check&format=json&candidate_id=${encodeURIComponent(state.selected_candidate_id)}&job_id=${encodeURIComponent(state.selected_job_id)}`);
        return;
    }

    download_url(`/api/export?kind=${encodeURIComponent(kind)}&format=${kind === "metrics" ? "csv" : "json"}`);
}

function set_collapsed(type) {
    const shell = $("#workspaceShell");
    const class_name = type === "module" ? "module-collapsed" : "action-collapsed";
    shell.classList.toggle(class_name);
}

async function edit_record(type, record_id) {
    // 列表只保存摘要，编辑之前重新读取完整档案。
    const label = type === "candidates" ? "人才档案" : "岗位资料";

    try {
        const item = await api(`/api/${type}?id=${encodeURIComponent(record_id)}`);
        state.editing_record = item;

        if (type === "candidates") {
            state.selected_candidate_id = item.id;
            open_modal("candidate", item);
        } else {
            state.selected_job_id = item.id;
            open_modal("job", item);
        }
    } catch (error) {
        toast(`读取${label}失败：${error.message}`);
    }
}


async function load_selected_report_detail() {
    // 打开报告时按编号获取完整结果。
    const result_id = state.selected_result_id || state.results[0]?.result_id;

    if (!result_id) {
        state.selected_result_id = "";
        state.selected_result_detail = null;
        render();
        return;
    }

    state.selected_result_id = result_id;

    try {
        const detail = await api(`/api/result?id=${encodeURIComponent(result_id)}`);

        if (state.selected_result_id !== result_id) {
            return;
        }

        state.selected_result_detail = detail;
        render();
    } catch (error) {
        state.selected_result_detail = null;
        toast("加载报告详情失败：" + error.message);
        render();
    }
}


async function open_result(result_id) {
    // 从历史记录进入指定报告。
    state.selected_result_id = result_id;
    state.module = "reports";
    state.action = "saved";

    try {
        state.selected_result_detail = await api(
            `/api/result?id=${encodeURIComponent(result_id)}`
        );
    } catch (error) {
        state.selected_result_detail = null;
        toast("读取报告详情失败：" + error.message);
    }

    render();
}


function event_click(event) {
    // 页面按钮通过统一点击处理分发操作。
    const target = event.target.closest("button");

    if (!target) {
        return;
    }

    if (target.dataset.module) {
        set_module(target.dataset.module);
        return;
    }

    if (target.dataset.actionSelect) {
        set_action(target.dataset.actionSelect);
        return;
    }

    if (target.dataset.collapse) {
        set_collapsed(target.dataset.collapse);
        return;
    }

    if (target.hasAttribute("data-open-candidate")) {
        open_modal("candidate");
        return;
    }

    if (target.hasAttribute("data-open-job")) {
        open_modal("job");
        return;
    }

    if (target.hasAttribute("data-open-user")) {
        open_modal("user-create");
        return;
    }

    if (target.hasAttribute("data-demo-import")) {
        import_demo_data();
        return;
    }

    if (target.hasAttribute("data-demo-clear")) {
        clear_demo_data();
        return;
    }

    if (target.hasAttribute("data-import")) {
        $("#importFile").click();
        return;
    }

    if (target.dataset.editCandidate) {
        edit_record("candidates", target.dataset.editCandidate);
        return;
    }

    if (target.dataset.deleteCandidate) {
        remove_record("candidates", target.dataset.deleteCandidate);
        return;
    }

    if (target.dataset.editJob) {
        edit_record("jobs", target.dataset.editJob);
        return;
    }

    if (target.dataset.deleteJob) {
        remove_record("jobs", target.dataset.deleteJob);
        return;
    }

    if (target.dataset.editUser) {
        const item = state.users.find(row => row.id === target.dataset.editUser);
        if (item) {
            open_modal("user-edit", item);
        }
        return;
    }

    if (target.dataset.deleteUser) {
        remove_record("users", target.dataset.deleteUser);
        return;
    }

    if (target.dataset.viewResult) {
        open_result(target.dataset.viewResult);
        return;
    }

    if (target.dataset.metricSide) {
        state.metric_side = target.dataset.metricSide;
        state.module = "metrics";
        state.action = target.dataset.metricSide;
        render();
        return;
    }

    if (target.dataset.reportFormat) {
        handle_report_format(target);
        return;
    }

    if (target.dataset.downloadKind) {
        download_kind(target.dataset.downloadKind);
        return;
    }

    // 下面是评分流程中的几个主要按钮。
    if (target.id === "runMatch") {
        run_match();
        return;
    }

    if (target.id === "runHardCheck") {
        run_hard_check();
        return;
    }

    if (target.id === "runBatch") {
        run_batch();
        return;
    }

    if (target.id === "runReassess") {
        run_reassess();
        return;
    }

    if (target.id === "toggleAllCandidates") {
        const checks = [...document.querySelectorAll('input[name="batchCandidate"]')];
        const all_checked = checks.every(item => item.checked);
        checks.forEach(item => {
            item.checked = !all_checked;
        });
        return;
    }

    if (target.id === "downloadBtn") {
        download_report();
        return;
    }

    if (target.id === "logoutBtn") {
        logout();
        return;
    }

    if (target.id === "modalClose" || target.id === "modalCancel") {
        close_modal();
    }
}

function event_change(event) {
    // 选项变动时同步当前工作区状态。
    const target = event.target;

    if (target.id === "matchCandidate") {
        state.selected_candidate_id = target.value;
    }

    if (target.id === "matchJob" || target.id === "hardJob" || target.id === "batchJob") {
        state.selected_job_id = target.value;
    }

    if (target.id === "hardCandidate") {
        state.selected_candidate_id = target.value;
    }

    if (target.id === "matchProfile" || target.id === "batchProfile") {
        state.profile = target.value;
    }

    if (target.id === "reportPersona") {
        state.persona = target.value;

        if (state.module === "reports" && state.action === "persona") {
            render();
        }
    }

    if (target.id === "reportResultSelect") {
        state.selected_result_id = target.value;
        state.selected_result_detail = null;
        load_selected_report_detail();
    }

    if (target.id === "reassessCandidate") {
        state.selected_candidate_id = target.value;
    }

    if (target.id === "reassessJob") {
        state.selected_job_id = target.value;
    }
}

function event_input(event) {
    // 搜索内容变化后更新相应的列表。
    if (event.target.id === "tableSearch") {
        state.search = event.target.value;
        const rows = document.querySelectorAll(".data-table tbody tr");

        rows.forEach(row => {
            row.style.display = row.textContent.toLowerCase().includes(state.search.toLowerCase())
                ? ""
                : "none";
        });

        if (state.module === "metrics") {
            const items = document.querySelectorAll(".metric-row");

            items.forEach(row => {
                row.style.display = row.textContent.toLowerCase().includes(state.search.toLowerCase())
                    ? ""
                    : "none";
            });
        }
    }
}

async function logout() {
    // 无论后端会话是否已失效，都返回登录页。
    try {
        await api("/api/auth/logout", {
            method: "POST",
            body: JSON.stringify({})
        });
    } catch (error) {
        // 本地会话失效时仍返回登录界面。
    }

    state.user = null;
    state.latest_result = null;
    state.selected_result_detail = null;
    state.editing_record = null;
    state.hard_result = null;
    state.batch_result = null;

    $("#appView").classList.add("hidden");
    $("#loginView").classList.remove("hidden");
    $("#loginForm").reset();
    $("#registerForm").reset();

    set_auth_mode("login");
    toast("已退出登录。");
}

async function init() {
    // 绑定页面事件，再检查是否有有效会话。
    document.querySelectorAll("[data-auth-tab]").forEach(button => {
        button.addEventListener("click", () => set_auth_mode(button.dataset.authTab));
    });

    $("#loginForm").addEventListener("submit", login_submit);
    $("#registerForm").addEventListener("submit", register_submit);
    $("#modalForm").addEventListener("submit", modal_submit);
    $("#modalClose").addEventListener("click", close_modal);
    $("#modalCancel").addEventListener("click", close_modal);
    $("#importFile").addEventListener("change", event => import_json_file(event.target.files[0]));

    $("#loginCaptcha").addEventListener("click", () => reset_captcha("login"));
    $("#registerCaptcha").addEventListener("click", () => reset_captcha("register"));

    $("#loginCaptcha").addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
            reset_captcha("login");
        }
    });

    $("#registerCaptcha").addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
            reset_captcha("register");
        }
    });

    document.addEventListener("click", event_click);
    document.addEventListener("change", event_change);
    document.addEventListener("input", event_input);

    $("#demoMain").addEventListener("submit", event => {
        if (event.target.id === "changePasswordForm") {
            change_password(event);
        }
    });

    $("#demoMain").addEventListener("click", event => {
        if (event.target.closest("[data-action-select]")) {
            return;
        }
    });

    // 登录界面先准备好验证码，再尝试恢复已有会话。
    set_auth_mode("login");

    try {
        await api("/api/health");
        const current = await api("/api/auth/me");
        state.user = current.user;
        await enter_workspace();
    } catch (error) {
        if (!String(error.message).includes("登录状态")) {
            // 未登录时停留在登录页；服务状态由启动窗口提供。
        }
    }
}

document.addEventListener("DOMContentLoaded", init);
