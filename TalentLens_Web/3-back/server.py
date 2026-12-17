"""TalentLens本地网站服务。"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit
import argparse
import gzip
import hashlib
import json
import mimetypes
import sys
import webbrowser
import uuid

ROOT = Path(__file__).resolve().parent.parent
FRONT_DIR = ROOT / "2-front"

sys.path.insert(0, str(Path(__file__).resolve().parent))

import auth
import reporting
import storage
import demo_data
from engine import hard_gates, match_pair
from metric_catalog import METRICS


COOKIE_AGE = 12 * 60 * 60
MAX_BODY = 2 * 1024 * 1024
PROFILES = {
    "general",
    "software_engineering",
    "product_operations",
    "sales_customer",
}


def send_json(handler, data, status=200, headers=None):
    # JSON 响应统一使用 UTF-8，较大、且浏览器支持的响应再压缩。
    raw = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
    extra_headers = dict(headers or {})

    accept_encoding = handler.headers.get("Accept-Encoding", "").lower()
    supports_gzip = any(
        parts[0].strip() == "gzip"
        and not any(
            part.strip() in {"q=0", "q=0.0", "q=0.00", "q=0.000"}
            for part in parts[1:]
        )
        for parts in (
            item.split(";")
            for item in accept_encoding.split(",")
        )
    )

    # 小响应无需压缩，避免额外的计算开销。
    if supports_gzip and len(raw) >= 1024:
        raw = gzip.compress(raw, compresslevel=5)
        extra_headers["Content-Encoding"] = "gzip"
        extra_headers["Vary"] = "Accept-Encoding"

    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    add_security_headers(handler)

    for name, value in extra_headers.items():
        handler.send_header(name, value)

    handler.end_headers()
    handler.wfile.write(raw)


def send_download(handler, content, content_type, filename, status=200):
    # 报告按附件返回，中文文件名也要能正常下载。
    if isinstance(content, str):
        raw = content.encode("utf-8")
    else:
        raw = content

    safe_name = quote(filename)

    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header(
        "Content-Disposition",
        f"attachment; filename*=UTF-8''{safe_name}",
    )
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    add_security_headers(handler)
    handler.end_headers()
    handler.wfile.write(raw)


def add_security_headers(handler):
    # 接口和静态文件统一添加浏览器安全响应头。
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header(
        "Content-Security-Policy",
        "default-src 'self'; "
        "img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'",
    )


def safe_path(base, relative):
    # 检查请求路径，不能越过指定的静态目录。
    base = base.resolve()
    path = (base / relative.lstrip("/")).resolve()

    if not path.is_relative_to(base):
        raise ValueError("非法文件路径")

    return path


def result_dimensions(result):
    # 把两侧指标合并为报告需要的明细列表。
    rows = []
    rows.extend(result.get("recruiter_dimensions", []))
    rows.extend(result.get("candidate_dimensions", []))
    result["dimensions"] = rows
    return result


def compact_candidate(row):
    # 工作台列表只返回用得到的简要资料。
    education = row.get("education") or []
    first_education = education[0] if education and isinstance(education[0], dict) else {}

    return {
        "id": row.get("id"),
        "name": row.get("name", ""),
        "target_roles": row.get("target_roles", []),
        "summary": row.get("summary", ""),
        "experience_years": row.get("experience_years"),
        "skills_count": len(row.get("skills") or []),
        "education_level": first_education.get("level"),
        "preferred_locations": row.get("preferred_locations", []),
        "updated_at": row.get("updated_at", ""),
        "created_at": row.get("created_at", ""),
        "owner_id": row.get("owner_id"),
        "data_source": row.get("data_source"),
    }


def compact_job(row):
    # 岗位列表不需要把整份岗位对象传给前端。
    return {
        "id": row.get("id"),
        "title": row.get("title", ""),
        "location": row.get("location", ""),
        "summary": row.get("summary", ""),
        "required_skills_count": len(row.get("required_skills") or []),
        "preferred_skills_count": len(row.get("preferred_skills") or []),
        "min_experience_years": row.get("min_experience_years"),
        "experience_hard": bool(row.get("experience_hard")),
        "owner_id": row.get("owner_id"),
        "data_source": row.get("data_source"),
    }


def compact_result(row):
    # 历史列表只返回摘要，打开详情时再取完整结果。
    confidence = row.get("confidence") or {}
    recommendations = row.get("recommendations") or {}

    return {
        "result_id": row.get("result_id"),
        "meta": row.get("meta") or {},
        "scores": row.get("scores") or {},
        "confidence": {"score": confidence.get("score")},
        "executive_summary": row.get("executive_summary", ""),
        "gates": row.get("gates") or [],
        "recommendations": {
            "priority_actions": recommendations.get("priority_actions") or []
        },
        "rank": row.get("rank"),
        "batch_id": row.get("batch_id"),
        "owner_id": row.get("owner_id"),
        "data_source": row.get("data_source"),
        "saved_at": row.get("saved_at", ""),
    }


def latest_batch_payload(results):
    # 用最近保存的批次恢复排序页面。
    latest = next(
        (row for row in results if row.get("batch_id")),
        None,
    )

    if not latest:
        return None

    meta = latest.get("meta") or {}

    return {
        "batch_id": latest.get("batch_id"),
        "job": {
            "id": meta.get("job_id"),
            "title": meta.get("job_title") or "当前岗位",
        },
    }


def workspace_payload(user):
    # 把工作台需要的列表和统计合并为一个响应。
    candidates = storage.visible_rows("candidates", user)
    jobs = storage.visible_rows("jobs", user)
    results = storage.visible_rows("results", user)

    # 列表响应不携带整份指标证据。
    result_summaries = [compact_result(row) for row in results]
    ready_count = sum(
        row.get("scores", {}).get("status") == "ready_for_review"
        for row in results
    )

    payload = {
        "candidates": [compact_candidate(row) for row in candidates],
        "jobs": [compact_job(row) for row in jobs],
        "results": result_summaries,
        "latest_batch": latest_batch_payload(results),
        "metrics": METRICS,
        "dashboard": {
            "candidate_count": len(candidates),
            "job_count": len(jobs),
            "match_count": len(results),
            "ready_count": ready_count,
            "metric_count": len(METRICS),
            "recent_results": result_summaries[:8],
        },
        "users": [],
        "demo_status": None,
    }

    if user.get("role") == "admin":
        payload["users"] = auth.list_users()
        payload["demo_status"] = demo_data_status()

    return payload


def result_for_user(result, user):
    # 结果的访问范围由当前账号决定。
    if not result:
        return False

    if user.get("role") == "admin":
        return True

    owner_id = result.get("owner_id")

    return owner_id == user.get("id")


def get_candidate_and_job(user, data):
    # 匹配前同时检查两份档案是否存在且可访问。
    candidate = storage.find_one("candidates", data.get("candidate_id"))
    job = storage.find_one("jobs", data.get("job_id"))

    if not candidate or not job:
        raise ValueError("请选择有效的人才档案和岗位")

    if not storage.can_edit(candidate, user):
        raise PermissionError("无权访问该人才档案")

    if not storage.can_edit(job, user):
        raise PermissionError("无权访问该岗位")

    return candidate, job


def report_download(handler, user, query):
    # 根据角色、报告编号和格式生成下载文件。
    result_id = query.get("id", [""])[0]
    persona = query.get("persona", ["hr"])[0]
    file_format = query.get("format", ["html"])[0].lower()

    results = storage.visible_rows("results", user)

    if result_id:
        result = next(
            (row for row in results if row.get("result_id") == result_id),
            None,
        )
    else:
        result = results[0] if results else None

    if not result:
        return send_json(handler, {"error": "没有可下载的匹配报告"}, 404)

    result_dimensions(result)

    if file_format == "html":
        return send_download(
            handler,
            reporting.report_html(result, persona),
            "text/html; charset=utf-8",
            "TalentLens_评价报告.html",
        )

    if file_format in {"md", "markdown"}:
        return send_download(
            handler,
            reporting.report_markdown(result, persona),
            "text/markdown; charset=utf-8",
            "TalentLens_评价报告.md",
        )

    if file_format == "json":
        return send_download(
            handler,
            reporting.json_text(result),
            "application/json; charset=utf-8",
            "TalentLens_评价报告.json",
        )

    return send_json(handler, {"error": "不支持的报告格式"}, 400)


def export_download(handler, user, query):
    # 不同模块的数据从同一个导出入口返回。
    kind = query.get("kind", ["overview"])[0].lower()
    file_format = query.get("format", ["json"])[0].lower()

    if kind == "report":
        return report_download(handler, user, query)

    if kind == "users" and user.get("role") != "admin":
        return send_json(handler, {"error": "仅管理员可以导出用户信息"}, 403)

    if kind == "candidates":
        rows = storage.visible_rows("candidates", user)
        filename = "TalentLens_人才档案"
    elif kind == "jobs":
        rows = storage.visible_rows("jobs", user)
        filename = "TalentLens_岗位档案"
    elif kind == "results":
        rows = storage.visible_rows("results", user)
        filename = "TalentLens_匹配结果"
    elif kind == "metrics":
        rows = METRICS
        filename = "TalentLens_80项指标"
    elif kind == "users":
        rows = auth.list_users()
        rows = [
            {**row, "username": "系统管理账号"} if row.get("fixed") else row
            for row in rows
        ]
        filename = "TalentLens_用户信息"
    elif kind == "overview":
        candidates = storage.visible_rows("candidates", user)
        jobs = storage.visible_rows("jobs", user)
        results = storage.visible_rows("results", user)
        rows = {
            "candidate_count": len(candidates),
            "job_count": len(jobs),
            "result_count": len(results),
            "recent_results": results[:20],
        }
        filename = "TalentLens_工作总览"
    elif kind == "hard-check":
        candidate_id = query.get("candidate_id", [""])[0]
        job_id = query.get("job_id", [""])[0]
        candidate = storage.find_one("candidates", candidate_id)
        job = storage.find_one("jobs", job_id)

        if not candidate or not job:
            return send_json(handler, {"error": "请先选择人才和岗位"}, 400)

        if not result_for_user(candidate, user) or not result_for_user(job, user):
            return send_json(handler, {"error": "无权导出该数据"}, 403)

        gates = hard_gates(candidate, job)
        rows = {
            "candidate": candidate.get("name"),
            "job": job.get("title"),
            "gates": gates,
            "summary": {
                "pass": sum(item["status"] == "pass" for item in gates),
                "fail": sum(item["status"] == "fail" for item in gates),
                "unknown": sum(item["status"] == "unknown" for item in gates),
            },
        }
        filename = "TalentLens_硬性条件核验"
    else:
        return send_json(handler, {"error": "未知导出类型"}, 400)

    if file_format == "csv":
        if kind == "metrics":
            text = reporting.rows_csv(
                rows,
                ["id", "name", "side_label", "category", "coefficient", "missing_policy"],
            )
        elif kind == "results":
            text = reporting.results_csv(rows)
        elif kind == "users":
            text = reporting.rows_csv(
                rows,
                ["id", "username", "display_name", "role", "created_at", "last_login", "active"],
            )
        else:
            text = reporting.rows_csv(
                rows,
                ["id", "name", "title", "created_at", "updated_at"],
            )

        return send_download(
            handler,
            text,
            "text/csv; charset=utf-8",
            filename + ".csv",
        )

    return send_download(
        handler,
        reporting.json_text(rows),
        "application/json; charset=utf-8",
        filename + ".json",
    )


DEMO_DATA_SOURCE = "synthetic_demo"
DEMO_DATA_LABEL = "模拟演示数据"


def demo_data_status():
    # 演示数据的导入状态由实际数据文件统计得出。
    manifest = demo_data.read_json("manifest.json")
    candidates = [
        row for row in storage.get("candidates")
        if row.get("data_source") == DEMO_DATA_SOURCE
    ]
    jobs = [
        row for row in storage.get("jobs")
        if row.get("data_source") == DEMO_DATA_SOURCE
    ]
    results = [
        row for row in storage.get("results")
        if row.get("data_source") == DEMO_DATA_SOURCE
    ]

    imported_counts = {
        "candidates": len(candidates),
        "jobs": len(jobs),
        "matches": len(results),
    }

    return {
        "available": True,
        "label": manifest.get("label", DEMO_DATA_LABEL),
        "description": manifest.get("description", ""),
        "dataset_counts": manifest.get("counts", {}),
        "imported_counts": imported_counts,
        "is_imported": any(imported_counts.values()),
    }


def import_demo_data(user):
    # 先读取演示数据，再用现有匹配引擎计算结果。
    dataset = demo_data.load_dataset()
    candidates = storage.get("candidates")
    jobs = storage.get("jobs")
    results = storage.get("results")

    new_candidates = []
    new_jobs = []

    for row in dataset["candidates"]:
        item = dict(row)
        item["owner_id"] = user["id"]
        item["data_source"] = DEMO_DATA_SOURCE
        item["data_label"] = DEMO_DATA_LABEL
        item["is_demo_data"] = True
        new_candidates.append(item)

    for row in dataset["jobs"]:
        item = dict(row)
        item["owner_id"] = user["id"]
        item["data_source"] = DEMO_DATA_SOURCE
        item["data_label"] = DEMO_DATA_LABEL
        item["is_demo_data"] = True
        new_jobs.append(item)

    candidate_map = {row["id"]: row for row in new_candidates}
    job_map = {row["id"]: row for row in new_jobs}

    candidate_ids = set(candidate_map)
    job_ids = set(job_map)

    # 如果已有正常业务记录占用同一编号，不覆盖它。
    candidate_collisions = [
        row for row in candidates
        if row.get("id") in candidate_ids
        and row.get("data_source") != DEMO_DATA_SOURCE
    ]
    job_collisions = [
        row for row in jobs
        if row.get("id") in job_ids
        and row.get("data_source") != DEMO_DATA_SOURCE
    ]

    if candidate_collisions or job_collisions:
        raise ValueError("演示数据编号与现有业务记录冲突，未执行导入")

    # 使用导入的数据逐组重新计算，不直接相信预置分数。
    demo_results = []

    for index, match in enumerate(dataset["matches"], start=1):
        candidate = candidate_map[match["candidate_id"]]
        job = job_map[match["job_id"]]
        profile = match.get("profile", "general")

        if profile not in PROFILES:
            raise ValueError("演示数据包含不支持的评价模板")

        result = result_dimensions(match_pair(candidate, job, profile))
        result["owner_id"] = user["id"]
        result["data_source"] = DEMO_DATA_SOURCE
        result["data_label"] = DEMO_DATA_LABEL
        result["is_demo_data"] = True
        result["demo_pair_id"] = match["id"]
        result["result_id"] = f"yanshi-result-{index:03d}"
        result["saved_at"] = storage.now_text()

        if isinstance(result.get("meta"), dict):
            result["meta"]["data_label"] = DEMO_DATA_LABEL
            result["meta"]["data_note"] = "本结果来自程序生成的虚构样本，仅用于功能演示。"

        demo_results.append(result)

    # 重复导入时保留原来不是演示来源的记录。
    real_candidates = [
        row for row in candidates
        if row.get("data_source") != DEMO_DATA_SOURCE
    ]
    real_jobs = [
        row for row in jobs
        if row.get("data_source") != DEMO_DATA_SOURCE
    ]
    real_results = [
        row for row in results
        if row.get("data_source") != DEMO_DATA_SOURCE
    ]

    storage.save("candidates", real_candidates + new_candidates)
    storage.save("jobs", real_jobs + new_jobs)
    storage.save("results", demo_results + real_results)

    counts = {
        "candidates": len(new_candidates),
        "jobs": len(new_jobs),
        "matches": len(demo_results),
    }
    storage.add_audit("admin_demo_data_imported", user["id"], counts)

    return {
        "ok": True,
        "message": "演示数据已导入管理员工作区。",
        "imported_counts": counts,
        "notice": "所有记录均为程序生成的虚构样本，不代表真实人员或真实业务。",
    }


def clear_demo_data(user):
    # 只清理演示来源的记录，不影响手工录入资料。
    removed = {}

    for collection in ("candidates", "jobs", "results"):
        rows = storage.get(collection)
        kept = [
            row for row in rows
            if row.get("data_source") != DEMO_DATA_SOURCE
        ]
        removed[collection] = len(rows) - len(kept)
        storage.save(collection, kept)

    storage.add_audit("admin_demo_data_cleared", user["id"], removed)

    return {
        "ok": True,
        "removed_counts": {
            "candidates": removed["candidates"],
            "jobs": removed["jobs"],
            "matches": removed["results"],
        },
    }


class TalentLensHandler(BaseHTTPRequestHandler):
    server_version = "TalentLensLocal"

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")

    def read_body(self):
        # 限制请求体大小，只接收可解析的 JSON 数据。
        length = int(self.headers.get("Content-Length", "0"))

        if length < 1 or length > MAX_BODY:
            raise ValueError("请求内容为空或超过2MB")

        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))

        if not isinstance(data, dict):
            raise ValueError("请求内容必须是JSON对象")

        return data

    def current_user(self):
        return auth.current_user(self.headers.get("Cookie", ""))

    def require_user(self):
        # 没有有效会话时先返回登录错误。
        user = self.current_user()

        if not user:
            send_json(self, {"error": "登录状态已失效，请重新登录"}, 401)
            return None

        return user

    def require_admin(self, user):
        # 管理员操作必须经过后端角色检查。
        if user.get("role") != "admin":
            send_json(self, {"error": "该操作仅限管理员"}, 403)
            return False

        return True

    def serve_static(self, request_path):
        # 页面资源从前端目录读取，并支持缓存校验。
        relative = "index.html" if request_path in ("", "/") else unquote(request_path)

        try:
            path = safe_path(FRONT_DIR, relative)
        except ValueError:
            return send_json(self, {"error": "非法路径"}, 403)

        if path.suffix.lower() not in {".html", ".css", ".js", ".svg", ".ico"}:
            return send_json(self, {"error": "禁止访问该文件类型"}, 403)

        if not path.is_file():
            return send_json(self, {"error": "页面文件不存在"}, 404)

        raw = path.read_bytes()
        content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"

        if path.suffix.lower() in {".html", ".css", ".js", ".svg"}:
            content_type += "; charset=utf-8"

        etag = '"' + hashlib.sha1(raw).hexdigest() + '"'
        cache_control = "no-cache"

        # 浏览器缓存仍有效时无需再次发送整个文件。
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache_control)
            add_security_headers(self)
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("ETag", etag)
        add_security_headers(self)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        # 查询接口先分离路径和参数，再按权限返回数据。
        url = urlsplit(self.path)
        path = url.path

        if not path.startswith("/api/"):
            return self.serve_static(path)

        if path == "/api/health":
            return send_json(
                self,
                {
                    "ok": True,
                    "service": "TalentLens",
                    "metric_count": len(METRICS),
                    "storage": "local-json",
                },
            )

        if path == "/api/auth/captcha":
            return send_json(self, auth.make_captcha())

        if path == "/api/auth/me":
            user = self.require_user()
            if user:
                return send_json(self, {"user": user})
            return

        user = self.require_user()
        if not user:
            return

        # 工作台一次读取摘要，进入详细页面再单独查询。
        if path == "/api/workspace":
            return send_json(self, workspace_payload(user))

        if path == "/api/admin/console/presentation-kit/status":
            if not self.require_admin(user):
                return
            return send_json(self, demo_data_status())

        if path == "/api/candidates":
            record_id = parse_qs(url.query).get("id", [""])[0]

            if record_id:
                record = storage.find_one("candidates", record_id)

                if not record:
                    return send_json(self, {"error": "人才档案不存在"}, 404)

                if not storage.can_edit(record, user):
                    return send_json(self, {"error": "无权访问该人才档案"}, 403)

                return send_json(self, record)

            return send_json(self, storage.visible_rows("candidates", user))

        if path == "/api/jobs":
            record_id = parse_qs(url.query).get("id", [""])[0]

            if record_id:
                record = storage.find_one("jobs", record_id)

                if not record:
                    return send_json(self, {"error": "岗位资料不存在"}, 404)

                if not storage.can_edit(record, user):
                    return send_json(self, {"error": "无权访问该岗位资料"}, 403)

                return send_json(self, record)

            return send_json(self, storage.visible_rows("jobs", user))

        if path == "/api/results":
            return send_json(self, storage.visible_rows("results", user))

        if path == "/api/metrics":
            return send_json(self, METRICS)

        if path == "/api/users":
            if not self.require_admin(user):
                return
            return send_json(self, auth.list_users())

        if path == "/api/audit":
            if not self.require_admin(user):
                return
            return send_json(self, storage.get("audit_logs")[:200])

        # 详情接口仍按当前账号可见的记录查找。
        if path == "/api/result":
            result_id = parse_qs(url.query).get("id", [""])[0]
            result = next(
                (
                    row for row in storage.visible_rows("results", user)
                    if row.get("result_id") == result_id
                ),
                None,
            )

            if not result:
                return send_json(self, {"error": "结果不存在"}, 404)

            result_dimensions(result)
            return send_json(self, result)

        if path == "/api/dashboard":
            candidates = storage.visible_rows("candidates", user)
            jobs = storage.visible_rows("jobs", user)
            results = storage.visible_rows("results", user)
            ready = [
                row for row in results
                if row.get("scores", {}).get("status") == "ready_for_review"
            ]

            return send_json(
                self,
                {
                    "candidate_count": len(candidates),
                    "job_count": len(jobs),
                    "match_count": len(results),
                    "ready_count": len(ready),
                    "metric_count": len(METRICS),
                    "recent_results": results[:8],
                },
            )

        if path == "/api/report":
            return report_download(self, user, parse_qs(url.query))

        if path == "/api/export":
            return export_download(self, user, parse_qs(url.query))

        return send_json(self, {"error": "未知接口"}, 404)

    def do_POST(self):
        # 写入和计算请求在这里按接口分发。
        path = urlsplit(self.path).path

        try:
            data = self.read_body()

            if path == "/api/auth/register":
                if not auth.check_captcha(data.get("captcha_id"), data.get("captcha")):
                    return send_json(self, {"error": "验证码错误或已过期，请重新获取"}, 400)

                token, user = auth.register(
                    data.get("username"),
                    data.get("password"),
                    data.get("display_name"),
                )
                cookie = (
                    f"tl_session={token}; Path=/; HttpOnly; "
                    f"SameSite=Strict; Max-Age={COOKIE_AGE}"
                )
                return send_json(
                    self,
                    {"ok": True, "user": user},
                    201,
                    {"Set-Cookie": cookie},
                )

            if path == "/api/auth/login":
                if not auth.check_captcha(data.get("captcha_id"), data.get("captcha")):
                    return send_json(self, {"error": "验证码错误或已过期，请重新获取"}, 400)

                token, user = auth.login(
                    data.get("username"),
                    data.get("password"),
                )
                cookie = (
                    f"tl_session={token}; Path=/; HttpOnly; "
                    f"SameSite=Strict; Max-Age={COOKIE_AGE}"
                )
                storage.add_audit("user_login", user["id"])
                return send_json(
                    self,
                    {"ok": True, "user": user},
                    200,
                    {"Set-Cookie": cookie},
                )

            if path == "/api/auth/logout":
                auth.logout(self.headers.get("Cookie", ""))
                cookie = "tl_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
                return send_json(
                    self,
                    {"ok": True},
                    200,
                    {"Set-Cookie": cookie},
                )

            user = self.require_user()
            if not user:
                return

            if path == "/api/admin/console/presentation-kit/load":
                if not self.require_admin(user):
                    return
                if data.get("confirm") is not True:
                    return send_json(self, {"error": "请先确认导入演示数据"}, 400)
                return send_json(self, import_demo_data(user), 201)

            if path == "/api/admin/console/presentation-kit/clear":
                if not self.require_admin(user):
                    return
                if data.get("confirm") is not True:
                    return send_json(self, {"error": "请先确认清除演示数据"}, 400)
                return send_json(self, clear_demo_data(user))

            if path == "/api/auth/password":
                auth.change_own_password(
                    user["id"],
                    data.get("old_password"),
                    data.get("new_password"),
                )
                storage.add_audit("password_changed", user["id"])
                return send_json(self, {"ok": True, "message": "密码已修改"})

            if path == "/api/candidates":
                if not data.get("name"):
                    return send_json(self, {"error": "人才姓名不能为空"}, 400)

                old = storage.find_one("candidates", data.get("id")) if data.get("id") else None
                if old and not storage.can_edit(old, user):
                    return send_json(self, {"error": "无权修改该人才档案"}, 403)

                data["owner_id"] = old.get("owner_id") if old else user["id"]
                saved = storage.upsert("candidates", data)
                storage.add_audit("candidate_saved", user["id"], {"record_id": saved["id"]})
                return send_json(self, saved, 201)

            if path == "/api/jobs":
                if not data.get("title"):
                    return send_json(self, {"error": "岗位名称不能为空"}, 400)

                old = storage.find_one("jobs", data.get("id")) if data.get("id") else None
                if old and not storage.can_edit(old, user):
                    return send_json(self, {"error": "无权修改该岗位"}, 403)

                data["owner_id"] = old.get("owner_id") if old else user["id"]
                saved = storage.upsert("jobs", data)
                storage.add_audit("job_saved", user["id"], {"record_id": saved["id"]})
                return send_json(self, saved, 201)

            if path == "/api/match":
                candidate, job = get_candidate_and_job(user, data)
                profile = data.get("profile", "general")

                if profile not in PROFILES:
                    return send_json(self, {"error": "评价模板无效"}, 400)

                result = result_dimensions(match_pair(candidate, job, profile))
                result["owner_id"] = user["id"]
                result = storage.save_result(result)
                storage.add_audit("match_completed", user["id"], {"result_id": result["result_id"]})
                return send_json(self, result, 201)

            if path == "/api/hard-check":
                candidate, job = get_candidate_and_job(user, data)
                gates = hard_gates(candidate, job)
                summary = {
                    "pass": sum(row["status"] == "pass" for row in gates),
                    "fail": sum(row["status"] == "fail" for row in gates),
                    "unknown": sum(row["status"] == "unknown" for row in gates),
                }

                return send_json(
                    self,
                    {
                        "candidate": candidate.get("name"),
                        "job": job.get("title"),
                        "gates": gates,
                        "summary": summary,
                    },
                )

            if path == "/api/batch-match":
                job = storage.find_one("jobs", data.get("job_id"))

                if not job:
                    return send_json(self, {"error": "请选择有效岗位"}, 400)

                if not storage.can_edit(job, user):
                    return send_json(self, {"error": "无权访问该岗位"}, 403)

                candidates = storage.visible_rows("candidates", user)
                candidate_ids = set(data.get("candidate_ids") or [])

                if candidate_ids:
                    candidates = [
                        row for row in candidates
                        if row.get("id") in candidate_ids
                    ]

                if not candidates:
                    return send_json(self, {"error": "没有可参与匹配的人才档案"}, 400)

                if len(candidates) > 200:
                    return send_json(self, {"error": "单次最多匹配200人"}, 413)

                profile = data.get("profile", "general")
                if profile not in PROFILES:
                    return send_json(self, {"error": "评价模板无效"}, 400)

                batch_id = f"batch-{uuid.uuid4().hex[:10]}"
                results = []

                for candidate in candidates:
                    result = result_dimensions(match_pair(candidate, job, profile))
                    result["owner_id"] = user["id"]
                    result["batch_id"] = batch_id
                    results.append(result)

                ranked = [
                    row for row in results
                    if row.get("scores", {}).get("status") == "ready_for_review"
                ]
                ranked.sort(
                    key=lambda row: row.get("scores", {}).get("overall") or 0,
                    reverse=True,
                )

                for index, row in enumerate(ranked, start=1):
                    row["rank"] = index

                # 所有匹配先在内存中完成，再一次性写入结果文件。
                results = storage.save_results(results)
                ranked = [
                    row for row in results
                    if row.get("scores", {}).get("status") == "ready_for_review"
                ]
                ranked.sort(key=lambda row: row.get("rank", 0))
                storage.add_audit(
                    "batch_match_completed",
                    user["id"],
                    {"batch_id": batch_id, "count": len(results)},
                )

                return send_json(
                    self,
                    {
                        "batch_id": batch_id,
                        "job": {"id": job["id"], "title": job["title"]},
                        "results": [compact_result(row) for row in results],
                        "ranked": [compact_result(row) for row in ranked],
                        "needs_review": [
                            compact_result(row)
                            for row in results
                            if row.get("scores", {}).get("status") != "ready_for_review"
                        ],
                    },
                    201,
                )

            if path == "/api/reassess":
                candidate, job = get_candidate_and_job(user, data)

                if not storage.can_edit(candidate, user):
                    return send_json(self, {"error": "只能对自己有权编辑的人才档案进行补证重评"}, 403)

                update = data.get("evidence_update") or {}

                if not isinstance(update, dict):
                    return send_json(self, {"error": "补充证据必须是JSON对象"}, 400)

                updated_candidate = dict(candidate)
                updated_candidate.update(update)
                updated_candidate["id"] = candidate["id"]
                updated_candidate["owner_id"] = candidate.get("owner_id")
                updated_candidate = storage.upsert("candidates", updated_candidate)

                result = result_dimensions(
                    match_pair(
                        updated_candidate,
                        job,
                        data.get("profile", "general"),
                    )
                )
                result["owner_id"] = user["id"]
                result["reassessed_from"] = data.get("previous_result_id")
                saved = storage.save_result(result)
                storage.add_audit(
                    "evidence_reassessed",
                    user["id"],
                    {"result_id": saved["result_id"]},
                )
                return send_json(self, saved, 201)

            if path == "/api/import":
                candidate_rows = data.get("candidates") or []
                job_rows = data.get("jobs") or []

                if len(candidate_rows) + len(job_rows) > 200:
                    return send_json(self, {"error": "单次最多导入200条记录"}, 413)

                imported = {"candidates": 0, "jobs": 0}

                for row in candidate_rows:
                    if isinstance(row, dict) and row.get("name"):
                        row = dict(row)
                        row.pop("id", None)
                        row["owner_id"] = user["id"]
                        storage.upsert("candidates", row)
                        imported["candidates"] += 1

                for row in job_rows:
                    if isinstance(row, dict) and row.get("title"):
                        row = dict(row)
                        row.pop("id", None)
                        row["owner_id"] = user["id"]
                        storage.upsert("jobs", row)
                        imported["jobs"] += 1

                storage.add_audit("data_imported", user["id"], imported)
                return send_json(self, {"ok": True, **imported}, 201)

            if path == "/api/users":
                if not self.require_admin(user):
                    return

                new_user = auth.create_user(
                    data.get("username"),
                    data.get("password"),
                    data.get("display_name"),
                )
                storage.add_audit("user_created_by_admin", user["id"], {"target_user": new_user["id"]})
                return send_json(self, {"ok": True, "user": auth.public_user(new_user)}, 201)

            if path.startswith("/api/users/"):
                if not self.require_admin(user):
                    return

                user_id = unquote(path.rsplit("/", 1)[-1])
                updated = auth.admin_update_user(
                    user_id,
                    data.get("username"),
                    data.get("display_name"),
                    data.get("new_password", ""),
                )
                storage.add_audit("user_admin_edit", user["id"], {"target_user": user_id})
                return send_json(self, {"ok": True, "user": updated})

            return send_json(self, {"error": "未知接口"}, 404)

        except json.JSONDecodeError:
            return send_json(self, {"error": "JSON格式错误"}, 400)
        except PermissionError as error:
            return send_json(self, {"error": str(error)}, 403)
        except ValueError as error:
            return send_json(self, {"error": str(error)}, 400)
        except Exception as error:
            print("[ERROR]", type(error).__name__, str(error))
            return send_json(self, {"error": "服务器内部错误，请查看启动窗口"}, 500)

    def do_DELETE(self):
        # 删除记录仍需对当前账号进行权限检查。
        path = urlsplit(self.path).path
        user = self.require_user()

        if not user:
            return

        parts = path.strip("/").split("/")

        if len(parts) != 3 or parts[0] != "api":
            return send_json(self, {"error": "未知接口"}, 404)

        collection = parts[1]
        record_id = unquote(parts[2])

        if collection == "users":
            if not self.require_admin(user):
                return

            try:
                ok = auth.admin_delete_user(record_id)
                return send_json(self, {"ok": ok}, 200 if ok else 404)
            except ValueError as error:
                return send_json(self, {"error": str(error)}, 400)

        if collection not in {"candidates", "jobs"}:
            return send_json(self, {"error": "未知接口"}, 404)

        record = storage.find_one(collection, record_id)

        if not record:
            return send_json(self, {"error": "记录不存在"}, 404)

        if not storage.can_edit(record, user):
            return send_json(self, {"error": "无权删除该记录"}, 403)

        ok = storage.remove(collection, record_id)
        storage.add_audit(f"{collection}_deleted", user["id"], {"record_id": record_id})
        return send_json(self, {"ok": ok}, 200 if ok else 404)


def main():
    # 初始化本地数据后启动回环地址上的服务。
    parser = argparse.ArgumentParser(description="TalentLens本地网站服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("本地版本只允许绑定本机回环地址")

    storage.ensure()
    auth.ensure_admin()

    server = None
    selected_port = args.port

    # 默认端口被占用时尝试之后的端口。
    for port in range(args.port, args.port + 30):
        try:
            server = ThreadingHTTPServer((args.host, port), TalentLensHandler)
            selected_port = port
            break
        except OSError:
            continue

    if server is None:
        raise RuntimeError("未找到可用的本地端口，请关闭占用端口的程序后重试")

    server.daemon_threads = True
    url = f"http://{args.host}:{selected_port}/"

    print("")
    print("TalentLens 双向人岗匹配与人才评价分析系统")
    print(f"本地服务已启动：{url}")
    print(f"数据目录：{storage.DATA_DIR}")
    print("按 Ctrl+C 可以停止服务。")
    print("")

    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭TalentLens...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
