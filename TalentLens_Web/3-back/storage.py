"""TalentLens本地JSON数据存储。"""

from datetime import datetime
from pathlib import Path
from threading import RLock
import json
import uuid


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOCK = RLock()

COLLECTIONS = {
    "users",
    "candidates",
    "jobs",
    "results",
    "audit_logs",
}

_CACHE = {}
_FILE_STAMPS = {}
_CACHE_DIR = None
_INITIALIZED = False


def now_text():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def file_stamp(path):
    try:
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size
    except OSError:
        return None


def read_json(path, default):
    if not path.exists():
        return default

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path, value):
    # 先写临时文件，再替换原文件，减少中途写坏的情况。
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    text = json.dumps(value, ensure_ascii=False, indent=2)
    temp_path.write_text(text + "\n", encoding="utf-8")
    # 完整写入之后再替换正式数据。
    temp_path.replace(path)


def ensure():
    """只在首次访问或数据目录切换时初始化文件，避免每个接口重复扫描全部JSON。"""
    global _CACHE_DIR, _INITIALIZED

    with LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        current_dir = DATA_DIR.resolve()

        # 测试和实际运行可能切换数据目录。
        if _CACHE_DIR != current_dir:
            _CACHE.clear()
            _FILE_STAMPS.clear()
            _CACHE_DIR = current_dir
            _INITIALIZED = False

        # 同一目录初始化完成后不再重复建文件。
        if _INITIALIZED:
            return

        defaults = {
            "users": [],
            "candidates": [],
            "jobs": [],
            "results": [],
            "audit_logs": [],
        }

        for name, default in defaults.items():
            path = DATA_DIR / f"{name}.json"

            if not path.exists():
                write_json(path, default)
                rows = list(default)
            else:
                rows = read_json(path, default)

            if not isinstance(rows, list):
                rows = list(default)
                write_json(path, rows)
            else:
                cleaned = [
                    row for row in rows
                    if not is_legacy_demo_record(name, row)
                ]

                if len(cleaned) != len(rows):
                    rows = cleaned
                    write_json(path, rows)

            _CACHE[name] = rows
            _FILE_STAMPS[name] = file_stamp(path)

        _INITIALIZED = True


def is_legacy_demo_record(collection, row):
    # 识别以前的演示记录，兼容旧数据目录。
    if not isinstance(row, dict):
        return False

    if row.get("owner_id") == "demo":
        return True

    prefixes = {
        "candidates": "candidate-demo-",
        "jobs": "job-demo-",
    }
    prefix = prefixes.get(collection)

    return bool(prefix and str(row.get("id", "")).startswith(prefix))


def get(name):
    """读取缓存集合；仅当对应JSON文件被外部修改时重新读取该文件。"""
    if name not in COLLECTIONS:
        raise ValueError("未知数据集合")

    ensure()

    with LOCK:
        path = DATA_DIR / f"{name}.json"
        stamp = file_stamp(path)

        if stamp != _FILE_STAMPS.get(name):
            rows = read_json(path, [])

            if not isinstance(rows, list):
                rows = []

            cleaned = [
                row for row in rows
                if not is_legacy_demo_record(name, row)
            ]

            if len(cleaned) != len(rows):
                rows = cleaned
                write_json(path, rows)

            _CACHE[name] = rows
            _FILE_STAMPS[name] = file_stamp(path)

        # 复制列表和记录外层字典，避免调用方修改记录时污染缓存。
        # 嵌套字段保持共享，避免对大量指标证据执行昂贵的深拷贝。
        return [
            dict(row) if isinstance(row, dict) else row
            for row in _CACHE.get(name, [])
        ]


def save(name, rows):
    # 写入文件时同步更新内存里的缓存。
    if name not in COLLECTIONS:
        raise ValueError("未知数据集合")

    ensure()

    with LOCK:
        path = DATA_DIR / f"{name}.json"
        write_json(path, rows)
        _CACHE[name] = list(rows)
        _FILE_STAMPS[name] = file_stamp(path)


def add_audit(action, user_id="", detail=None):
    # 记录账号及操作的简要信息。
    rows = get("audit_logs")
    rows.insert(
        0,
        {
            "id": f"audit-{uuid.uuid4().hex[:10]}",
            "action": str(action),
            "user_id": str(user_id),
            "detail": detail or {},
            "created_at": now_text(),
        },
    )
    save("audit_logs", rows[:1000])


def upsert(name, item):
    # 同一编号存在时替换原记录，不存在就新增。
    rows = get(name)
    item = dict(item)
    now = now_text()

    item["id"] = item.get("id") or f"{name[:-1]}-{uuid.uuid4().hex[:10]}"
    item["updated_at"] = now

    old_index = next(
        (i for i, row in enumerate(rows) if row.get("id") == item["id"]),
        None,
    )

    if old_index is None:
        item["created_at"] = now
        rows.insert(0, item)
    else:
        item["created_at"] = rows[old_index].get("created_at", now)
        rows[old_index] = item

    save(name, rows)
    return item


def remove(name, record_id):
    # 按主键删除指定记录。
    rows = get(name)
    new_rows = [row for row in rows if row.get("id") != record_id]

    if len(new_rows) == len(rows):
        return False

    save(name, new_rows)
    return True


def save_result(result):
    # 单次评价结果也保存到历史记录。
    rows = get("results")
    result = dict(result)
    result["result_id"] = f"result-{uuid.uuid4().hex[:12]}"
    result["saved_at"] = now_text()
    rows.insert(0, result)
    save("results", rows[:500])
    return result


def save_results(results):
    """批量保存匹配结果，只执行一次JSON写入。"""
    old_rows = get("results")
    saved_rows = []
    saved_at = now_text()

    # 批量结果先合并进列表，再集中写入。
    for result in results:
        item = dict(result)
        item["result_id"] = f"result-{uuid.uuid4().hex[:12]}"
        item["saved_at"] = saved_at
        saved_rows.append(item)

    remaining = max(0, 500 - len(saved_rows))
    save("results", saved_rows + old_rows[:remaining])
    return saved_rows


def find_one(name, record_id):
    return next(
        (row for row in get(name) if row.get("id") == record_id),
        None,
    )


def visible_rows(name, user):
    # 管理员和普通账号使用不同的数据访问范围。
    rows = get(name)

    if user.get("role") == "admin":
        return rows

    user_id = user.get("id")
    return [
        row for row in rows
        if row.get("owner_id") == user_id
    ]


def can_edit(row, user):
    # 根据记录归属和登录角色判断是否有操作权限。
    if user.get("role") == "admin":
        return True

    owner_id = row.get("owner_id")

    return owner_id == user.get("id")
