"""TalentLens登录、注册、验证码和本地用户管理。"""

from html import escape
from threading import RLock
import hashlib
import hmac
import random
import re
import secrets
import time
import uuid

import storage


ADMIN_NAME = "15723209543"
ADMIN_PASSWORD = "123456"
SESSION_HOURS = 12
CAPTCHA_SECONDS = 300
PASSWORD_ITERATIONS = 180000

SESSIONS = {}
CAPTCHAS = {}
LOGIN_FAILS = {}
LOCK = RLock()

USERNAME_RULE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
CAPTCHA_CHARS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def password_hash(password, salt=None):
    # 密码与随机盐一起计算摘要，不直接把密码写进用户文件。
    salt = salt or secrets.token_hex(16)
    raw = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        PASSWORD_ITERATIONS,
    )
    return salt, raw.hex()


def password_ok(password, salt, expected):
    # 用恒定时间比较检查输入密码的摘要。
    _, actual = password_hash(password, salt)
    return hmac.compare_digest(actual, expected)


def public_user(user):
    # 返回页面要用的账号信息，不返回密码摘要或盐。
    return {
        "id": user.get("id"),
        "username": "系统管理账号" if user.get("fixed") else user.get("username"),
        "display_name": user.get("display_name") or user.get("username"),
        "role": user.get("role", "user"),
        "created_at": user.get("created_at"),
        "updated_at": user.get("updated_at"),
        "last_login": user.get("last_login"),
        "active": bool(user.get("active", True)),
        "fixed": bool(user.get("fixed", False)),
    }


def ensure_admin():
    # 启动时确认固定管理员账号存在，普通用户不能替换它。
    users = storage.get("users")
    admin = next(
        (row for row in users if row.get("username") == ADMIN_NAME),
        None,
    )

    # 固定账号由启动程序维护。
    salt, hashed = password_hash(ADMIN_PASSWORD)

    if admin is None:
        admin = {
            "id": "user-admin-fixed",
            "username": ADMIN_NAME,
            "display_name": "系统管理员",
            "password_salt": salt,
            "password_hash": hashed,
            "role": "admin",
            "active": True,
            "fixed": True,
            "created_at": storage.now_text(),
            "updated_at": storage.now_text(),
            "last_login": None,
        }
        # 首次启动时将管理员写进账号列表。
        users.insert(0, admin)
    else:
        admin["id"] = "user-admin-fixed"
        admin["display_name"] = "系统管理员"
        admin["password_salt"] = salt
        admin["password_hash"] = hashed
        admin["role"] = "admin"
        admin["active"] = True
        admin["fixed"] = True
        admin["updated_at"] = storage.now_text()

    # 清除与固定管理员同名的重复账号。
    users = [row for row in users if row.get("username") != ADMIN_NAME or row is admin]
    storage.save("users", users)


def make_captcha():
    # 为验证码生成独立编号，答案留在服务端。
    captcha_id = secrets.token_urlsafe(18)
    answer = "".join(random.SystemRandom().choice(CAPTCHA_CHARS) for _ in range(5))

    # 验证码和会话可能被不同请求同时访问。
    with LOCK:
        now = time.time()

        # 新验证码生成时顺便清理过期编号。
        for key in list(CAPTCHAS):
            if CAPTCHAS[key]["expires"] < now:
                CAPTCHAS.pop(key, None)

        CAPTCHAS[captcha_id] = {
            "answer": answer,
            "expires": now + CAPTCHA_SECONDS,
        }

    lines = []
    for index in range(6):
        x1 = random.randint(0, 190)
        y1 = random.randint(8, 44)
        x2 = random.randint(0, 190)
        y2 = random.randint(8, 44)
        color = random.choice(["#6b8db8", "#9bb4d2", "#3f6f9e"])
        lines.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{color}" stroke-width="1.2" opacity=".65"/>'
        )

    letters = []
    for index, char in enumerate(answer):
        x = 25 + index * 31
        y = random.randint(30, 37)
        rotate = random.randint(-14, 14)
        letters.append(
            f'<text x="{x}" y="{y}" transform="rotate({rotate} {x} {y})" '
            f'font-size="25" font-weight="700" fill="#173f69">{escape(char)}</text>'
        )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="190" height="52" '
        'viewBox="0 0 190 52">'
        '<rect width="190" height="52" rx="9" fill="#eaf4ff"/>'
        + "".join(lines)
        + "".join(letters)
        + "</svg>"
    )

    return {"captcha_id": captcha_id, "svg": svg}


def check_captcha(captcha_id, answer):
    # 验证码校验时同时检查有效期和答案。
    with LOCK:
        item = CAPTCHAS.pop(str(captcha_id), None)

    if not item or item["expires"] < time.time():
        return False

    return hmac.compare_digest(
        str(answer or "").strip().upper(),
        item["answer"],
    )


def validate_username(username):
    username = str(username or "").strip()

    if not USERNAME_RULE.fullmatch(username):
        raise ValueError("账号需为3～32位字母、数字、下划线、点或短横线")

    if username.casefold() == ADMIN_NAME.casefold():
        raise ValueError("该账号为系统固定管理员账号，不能注册")

    return username


def validate_password(password):
    password = str(password or "")

    if len(password) < 6 or len(password) > 128:
        raise ValueError("密码长度需为6～128位")

    return password


def find_user(username):
    key = str(username or "").strip().casefold()
    return next(
        (row for row in storage.get("users") if row.get("username", "").casefold() == key),
        None,
    )


def create_user(username, password, display_name=""):
    # 先检查账号是否重复，再写入用户资料。
    username = validate_username(username)
    password = validate_password(password)

    if find_user(username):
        raise ValueError("该账号已经注册")

    salt, hashed = password_hash(password)
    now = storage.now_text()

    user = {
        "id": f"user-{uuid.uuid4().hex[:12]}",
        "username": username,
        "display_name": str(display_name or username).strip()[:40],
        "password_salt": salt,
        "password_hash": hashed,
        "role": "user",
        "active": True,
        "fixed": False,
        "created_at": now,
        "updated_at": now,
        "last_login": None,
    }

    rows = storage.get("users")
    # 检查通过才把新账号加入用户文件。
    rows.append(user)
    storage.save("users", rows)
    storage.add_audit("user_registered", user["id"], {"username": username})
    return user


def login(username, password):
    # 按账号核对密码，并记录失败次数。
    username = str(username or "").strip()
    key = username.casefold()
    now = time.time()

    with LOCK:
        failed = LOGIN_FAILS.get(key, [])
        failed = [stamp for stamp in failed if now - stamp < 300]

        # 失败次数只统计最近五分钟。
        if len(failed) >= 8:
            raise ValueError("登录尝试次数过多，请5分钟后再试")

        LOGIN_FAILS[key] = failed

    user = find_user(username)

    if not user or not user.get("active", True):
        with LOCK:
            LOGIN_FAILS.setdefault(key, []).append(now)
        raise ValueError("账号或密码错误")

    if not password_ok(
        str(password or ""),
        user.get("password_salt", ""),
        user.get("password_hash", ""),
    ):
        with LOCK:
            LOGIN_FAILS.setdefault(key, []).append(now)
        raise ValueError("账号或密码错误")

    with LOCK:
        LOGIN_FAILS.pop(key, None)

    user["last_login"] = storage.now_text()
    user["updated_at"] = storage.now_text()
    rows = storage.get("users")
    for index, row in enumerate(rows):
        if row.get("id") == user.get("id"):
            rows[index] = user
            break
    storage.save("users", rows)

    # 密码检查通过才创建会话。
    token = secrets.token_urlsafe(32)
    with LOCK:
        SESSIONS[token] = {
            "user_id": user["id"],
            "expires": now + SESSION_HOURS * 3600,
        }

    return token, public_user(user)


def register(username, password, display_name=""):
    # 注册成功后进入登录流程。
    user = create_user(username, password, display_name)
    token, public_data = login(user["username"], password)
    return token, public_data


def get_user_by_id(user_id):
    return next(
        (row for row in storage.get("users") if row.get("id") == user_id),
        None,
    )


def current_user(cookie_header):
    # 从请求 Cookie 里找到当前会话，再确认用户仍然有效。
    token = ""

    for part in str(cookie_header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == "tl_session":
            token = value
            break

    if not token:
        return None

    with LOCK:
        session = SESSIONS.get(token)

        if not session:
            return None

        if session["expires"] < time.time():
            SESSIONS.pop(token, None)
            return None

    # 会话存在也要确认账号没有被删除。
    user = get_user_by_id(session["user_id"])

    if not user or not user.get("active", True):
        with LOCK:
            SESSIONS.pop(token, None)
        return None

    return public_user(user)


def session_token(cookie_header):
    for part in str(cookie_header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == "tl_session":
            return value
    return ""


def logout(cookie_header):
    # 退出登录时移除服务端对应会话。
    token = session_token(cookie_header)

    if token:
        with LOCK:
            SESSIONS.pop(token, None)


def change_own_password(user_id, old_password, new_password):
    # 修改个人密码需要验证旧密码。
    user = get_user_by_id(user_id)

    if not user:
        raise ValueError("用户不存在")

    if user.get("fixed") or user.get("role") == "admin":
        raise ValueError("固定管理员账号的密码不可修改")

    if not password_ok(
        str(old_password or ""),
        user.get("password_salt", ""),
        user.get("password_hash", ""),
    ):
        raise ValueError("原密码不正确")

    new_password = validate_password(new_password)
    # 新密码重新生成随机盐。
    salt, hashed = password_hash(new_password)
    user["password_salt"] = salt
    user["password_hash"] = hashed
    user["updated_at"] = storage.now_text()

    rows = storage.get("users")
    for index, row in enumerate(rows):
        if row.get("id") == user_id:
            rows[index] = user
            break
    storage.save("users", rows)
    storage.add_audit("password_changed", user_id)


def admin_update_user(user_id, username, display_name="", new_password=""):
    # 管理员修改的是普通用户资料，固定账号不接受修改。
    user = get_user_by_id(user_id)

    if not user:
        raise ValueError("用户不存在")

    if user.get("fixed") or user.get("role") == "admin" or user.get("username") == ADMIN_NAME:
        raise ValueError("固定管理员账号不可修改")

    username = str(username or "").strip()

    if not USERNAME_RULE.fullmatch(username):
        raise ValueError("账号需为3～32位字母、数字、下划线、点或短横线")

    if username.casefold() == ADMIN_NAME.casefold():
        raise ValueError("不能使用系统管理员账号")

    other = find_user(username)
    if other and other.get("id") != user_id:
        raise ValueError("该账号已被其他用户使用")

    if new_password:
        new_password = validate_password(new_password)
        salt, hashed = password_hash(new_password)
        user["password_salt"] = salt
        user["password_hash"] = hashed

        with LOCK:
            for token, session in list(SESSIONS.items()):
                if session.get("user_id") == user_id:
                    SESSIONS.pop(token, None)

    user["username"] = username
    user["display_name"] = str(display_name or username).strip()[:40]
    user["updated_at"] = storage.now_text()

    rows = storage.get("users")
    for index, row in enumerate(rows):
        if row.get("id") == user_id:
            rows[index] = user
            break
    storage.save("users", rows)
    storage.add_audit("user_updated_by_admin", user_id, {"username": username})
    return public_user(user)


def admin_delete_user(user_id):
    # 删除普通账号时同时清理其会话。
    user = get_user_by_id(user_id)

    if not user:
        return False

    if user.get("fixed") or user.get("role") == "admin" or user.get("username") == ADMIN_NAME:
        raise ValueError("固定管理员账号不可删除")

    rows = [row for row in storage.get("users") if row.get("id") != user_id]
    storage.save("users", rows)

    with LOCK:
        for token, session in list(SESSIONS.items()):
            if session.get("user_id") == user_id:
                SESSIONS.pop(token, None)

    storage.add_audit("user_deleted_by_admin", user_id, {"username": user.get("username")})
    return True


def list_users():
    rows = storage.get("users")
    return [public_user(row) for row in rows]
