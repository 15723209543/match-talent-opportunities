"""TalentLens网站核心功能测试。"""

import sys
import tempfile
import unittest
from unittest.mock import patch
import http.client
import json
import gzip
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACK = ROOT / "3-back"
sys.path.insert(0, str(BACK))

import auth
import demo_data
import reporting
import server
import storage
from engine import hard_gates, match_pair
from metric_catalog import METRICS

def make_candidate():
    return {
        "name": "测试候选人",
        "skills": [
            {"name": "Python", "level": 3, "years": 2, "evidence": "完成过数据处理项目"}
        ],
        "skills_confirmed_complete": True,
        "experience_years": 3,
        "education": [{"level": "bachelor", "field": "计算机"}],
        "experiences": [
            {"title": "开发工程师", "achievements": ["完成数据处理项目并提升处理效率20%"]}
        ],
        "preferred_locations": ["上海"],
        "preferred_work_modes": ["hybrid"],
        "salary_expectation": {"min": 12000, "max": 18000},
        "employment_types": ["full-time"],
        "availability": "2027-01-01",
        "values": ["数据驱动"],
        "growth_goals": ["技术成长"],
    }


def make_job():
    return {
        "title": "测试岗位",
        "required_skills": [
            {"name": "Python", "level": 2, "years": 1, "hard": False, "weight": 1}
        ],
        "preferred_skills": [],
        "min_experience_years": 1,
        "experience_hard": False,
        "education": {"min_level": "bachelor", "hard": False},
        "location": "上海",
        "work_modes": ["hybrid"],
        "salary_range": {"min": 10000, "max": 20000},
        "employment_type": "full-time",
        "availability_required": "2027-02-01",
        "values": ["数据驱动"],
        "growth_offerings": ["技术成长"],
    }


class TalentLensWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        storage.ensure()
        auth.ensure_admin()

    def test_metric_catalog_has_eighty_items(self):
        self.assertEqual(len(METRICS), 80)
        self.assertEqual(
            sum(item["side"] == "recruiter" for item in METRICS),
            42,
        )
        self.assertEqual(
            sum(item["side"] == "candidate" for item in METRICS),
            38,
        )

    def test_new_install_starts_without_candidates_or_jobs(self):
        original_data_dir = storage.DATA_DIR

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()

                self.assertEqual(storage.get("candidates"), [])
                self.assertEqual(storage.get("jobs"), [])
                self.assertEqual(storage.get("results"), [])
        finally:
            storage.DATA_DIR = original_data_dir

    def test_legacy_demo_rows_are_removed_without_deleting_user_rows(self):
        original_data_dir = storage.DATA_DIR

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.DATA_DIR.mkdir(parents=True, exist_ok=True)
                storage.write_json(
                    storage.DATA_DIR / "candidates.json",
                    [
                        {"id": "candidate-demo-001", "name": "旧示例"},
                        {"id": "candidate-real-001", "owner_id": "user-1", "name": "本人资料"},
                    ],
                )
                storage.write_json(
                    storage.DATA_DIR / "jobs.json",
                    [
                        {"id": "job-demo-001", "title": "旧示例岗位"},
                        {"id": "job-real-001", "owner_id": "user-1", "title": "本人岗位"},
                    ],
                )

                storage.ensure()

                self.assertEqual(
                    [row["id"] for row in storage.get("candidates")],
                    ["candidate-real-001"],
                )
                self.assertEqual(
                    [row["id"] for row in storage.get("jobs")],
                    ["job-real-001"],
                )
        finally:
            storage.DATA_DIR = original_data_dir

    def test_demo_dataset_contains_two_hundred_people_and_match_pairs(self):
        dataset = demo_data.load_dataset()

        self.assertEqual(len(dataset["candidates"]), 200)
        self.assertEqual(len(dataset["jobs"]), 40)
        self.assertEqual(len(dataset["matches"]), 200)
        self.assertTrue(
            all(row.get("data_source") == "synthetic_demo" for row in dataset["candidates"])
        )
        self.assertTrue(
            all(row.get("data_source") == "synthetic_demo" for row in dataset["jobs"])
        )


    def test_demo_import_is_repeatable_and_can_be_cleared(self):
        original_data_dir = storage.DATA_DIR

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()

                admin = {"id": "user-admin-fixed", "role": "admin"}
                first = server.import_demo_data(admin)
                second = server.import_demo_data(admin)

                self.assertEqual(first["imported_counts"]["candidates"], 200)
                self.assertEqual(first["imported_counts"]["jobs"], 40)
                self.assertEqual(first["imported_counts"]["matches"], 200)
                self.assertEqual(second["imported_counts"], first["imported_counts"])
                self.assertEqual(len(storage.get("candidates")), 200)
                self.assertEqual(len(storage.get("jobs")), 40)
                self.assertEqual(len(storage.get("results")), 200)

                normal_user = {"id": "user-normal-test", "role": "user"}
                self.assertEqual(storage.visible_rows("candidates", normal_user), [])
                self.assertEqual(storage.visible_rows("jobs", normal_user), [])
                self.assertEqual(storage.visible_rows("results", normal_user), [])

                cleared = server.clear_demo_data(admin)
                self.assertEqual(cleared["removed_counts"]["candidates"], 200)
                self.assertEqual(cleared["removed_counts"]["jobs"], 40)
                self.assertEqual(cleared["removed_counts"]["matches"], 200)
                self.assertEqual(storage.get("candidates"), [])
                self.assertEqual(storage.get("jobs"), [])
                self.assertEqual(storage.get("results"), [])
        finally:
            storage.DATA_DIR = original_data_dir


    def test_demo_api_rejects_non_admin_users(self):
        original_data_dir = storage.DATA_DIR
        httpd = None

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()
                auth.ensure_admin()

                admin_token, _ = auth.login(auth.ADMIN_NAME, auth.ADMIN_PASSWORD)
                normal_user = auth.create_user("viewer_demo_test", "pass123456")
                user_token, _ = auth.login(normal_user["username"], "pass123456")

                httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.TalentLensHandler)
                thread = threading.Thread(target=httpd.serve_forever, daemon=True)
                thread.start()
                port = httpd.server_address[1]

                def call(method, path, token="", body=None):
                    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    headers = {}

                    if token:
                        headers["Cookie"] = "tl_session=" + token

                    raw = None

                    if body is not None:
                        headers["Content-Type"] = "application/json"
                        raw = json.dumps(body).encode("utf-8")

                    connection.request(method, path, body=raw, headers=headers)
                    response = connection.getresponse()
                    payload = response.read()
                    status = response.status
                    connection.close()
                    return status, payload

                status_path = "/api/admin/console/presentation-kit/status"
                load_path = "/api/admin/console/presentation-kit/load"

                self.assertEqual(call("GET", status_path)[0], 401)
                self.assertEqual(call("GET", status_path, user_token)[0], 403)
                self.assertEqual(
                    call("POST", load_path, user_token, {"confirm": True})[0],
                    403,
                )
                self.assertEqual(call("GET", status_path, admin_token)[0], 200)

                import_status, import_payload = call(
                    "POST",
                    load_path,
                    admin_token,
                    {"confirm": True},
                )
                self.assertEqual(import_status, 201)
                imported = json.loads(import_payload.decode("utf-8"))
                self.assertEqual(imported["imported_counts"]["candidates"], 200)

                normal_list_status, normal_list_payload = call(
                    "GET",
                    "/api/candidates",
                    user_token,
                )
                self.assertEqual(normal_list_status, 200)
                self.assertEqual(json.loads(normal_list_payload.decode("utf-8")), [])

                admin_list_status, admin_list_payload = call(
                    "GET",
                    "/api/candidates",
                    admin_token,
                )
                self.assertEqual(admin_list_status, 200)
                self.assertEqual(len(json.loads(admin_list_payload.decode("utf-8"))), 200)
        finally:
            if httpd:
                httpd.shutdown()
                httpd.server_close()

            storage.DATA_DIR = original_data_dir


    def test_frontend_has_no_product_release_version_label(self):
        html = (ROOT / "2-front" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "2-front" / "app.js").read_text(encoding="utf-8")

        self.assertNotRegex(html, r"\bV\d+\.\d+(?:\.\d+)?\b")
        self.assertNotRegex(script, r"请输入版本号")



    def test_storage_cache_avoids_reloading_unchanged_json_files(self):
        original_data_dir = storage.DATA_DIR
        original_read_json = storage.read_json

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)

                for name in storage.COLLECTIONS:
                    original_read_json(storage.DATA_DIR / f"{name}.json", [])

                    if not (storage.DATA_DIR / f"{name}.json").exists():
                        storage.write_json(storage.DATA_DIR / f"{name}.json", [])

                read_names = []

                def count_reads(path, default):
                    read_names.append(Path(path).name)
                    return original_read_json(path, default)

                with patch.object(storage, "read_json", side_effect=count_reads):
                    storage.ensure()
                    initial_reads = len(read_names)

                    for _ in range(5):
                        storage.get("candidates")
                        storage.get("jobs")
                        storage.get("results")

                    self.assertEqual(len(read_names), initial_reads)

                    storage.write_json(
                        storage.DATA_DIR / "candidates.json",
                        [{"id": "external-row", "name": "外部更新"}],
                    )
                    updated = storage.get("candidates")

                    self.assertEqual(len(updated), 1)
                    self.assertEqual(updated[0]["id"], "external-row")
                    self.assertEqual(len(read_names), initial_reads + 1)
        finally:
            storage.DATA_DIR = original_data_dir


    def test_save_results_writes_the_collection_once(self):
        original_data_dir = storage.DATA_DIR
        original_write_json = storage.write_json

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()
                writes = []

                def count_writes(path, rows):
                    writes.append(Path(path).name)
                    return original_write_json(path, rows)

                with patch.object(storage, "write_json", side_effect=count_writes):
                    saved = storage.save_results([
                        {"scores": {"status": "ready_for_review"}, "meta": {"candidate_name": "甲"}},
                        {"scores": {"status": "insufficient_data"}, "meta": {"candidate_name": "乙"}},
                        {"scores": {"status": "ready_for_review"}, "meta": {"candidate_name": "丙"}},
                    ])

                self.assertEqual(len(saved), 3)
                self.assertEqual(len({row["result_id"] for row in saved}), 3)
                self.assertEqual(writes, ["results.json"])
                self.assertEqual(len(storage.get("results")), 3)
        finally:
            storage.DATA_DIR = original_data_dir


    def test_workspace_payload_restores_latest_batch_ranking(self):
        original_data_dir = storage.DATA_DIR

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()

                storage.save_results([
                    {
                        "batch_id": "batch-old",
                        "meta": {"candidate_name": "旧批次甲", "job_id": "job-1", "job_title": "岗位一"},
                        "scores": {"status": "ready_for_review", "overall": 80},
                        "rank": 1,
                    }
                ])
                storage.save_results([
                    {
                        "batch_id": "batch-new",
                        "meta": {"candidate_name": "新批次甲", "job_id": "job-2", "job_title": "岗位二"},
                        "scores": {"status": "ready_for_review", "overall": 92},
                        "rank": 1,
                    },
                    {
                        "batch_id": "batch-new",
                        "meta": {"candidate_name": "新批次乙", "job_id": "job-2", "job_title": "岗位二"},
                        "scores": {"status": "insufficient_data", "overall": None},
                    },
                ])

                payload = server.workspace_payload(
                    {"id": "user-admin-fixed", "role": "admin"}
                )
                latest = payload["latest_batch"]

                self.assertEqual(latest["batch_id"], "batch-new")
                self.assertEqual(latest["job"]["title"], "岗位二")
                self.assertNotIn("results", latest)
                self.assertNotIn("ranked", latest)
                self.assertNotIn("needs_review", latest)
                self.assertEqual(
                    len([
                        row for row in payload["results"]
                        if row.get("batch_id") == latest["batch_id"]
                    ]),
                    2,
                )
        finally:
            storage.DATA_DIR = original_data_dir


    def test_frontend_action_views_are_distinct_and_demo_tags_are_hidden(self):
        app_source = (ROOT / "2-front" / "app.js").read_text(encoding="utf-8")

        self.assertIn("function render_overview_recent()", app_source)
        self.assertIn("function render_overview_flow()", app_source)
        self.assertIn("function render_hard_rules()", app_source)
        self.assertIn("function render_batch_ranking_page()", app_source)
        self.assertIn("state.action === \"recent\"", app_source)
        self.assertIn("state.action === \"flow\"", app_source)
        self.assertIn("state.action === \"explain\"", app_source)
        self.assertIn("state.action === \"ranked\"", app_source)
        self.assertNotIn("synthetic_demo", app_source)
        self.assertNotIn("模拟演示</span>", app_source)
        self.assertNotIn("当前工作区包含模拟演示数据", app_source)
        self.assertIn("const latest_batch = data.latest_batch;", app_source)
        self.assertIn("item.batch_id === latest_batch.batch_id", app_source)
        self.assertIn("state.batch_result = {", app_source)


    def test_workspace_payload_uses_compact_rows_for_large_demo_data(self):
        original_data_dir = storage.DATA_DIR

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()

                admin = {"id": "user-admin-fixed", "role": "admin"}
                server.import_demo_data(admin)

                full_results = storage.get("results")
                payload = server.workspace_payload(admin)

                full_size = len(json.dumps(full_results, ensure_ascii=False).encode("utf-8"))
                summary_size = len(json.dumps(payload["results"], ensure_ascii=False).encode("utf-8"))

                self.assertEqual(len(payload["candidates"]), 200)
                self.assertEqual(len(payload["jobs"]), 40)
                self.assertEqual(len(payload["results"]), 200)
                self.assertNotIn("recruiter_dimensions", payload["results"][0])
                self.assertNotIn("candidate_dimensions", payload["results"][0])
                self.assertLess(summary_size, full_size * 0.5)
                self.assertEqual(payload["dashboard"]["match_count"], 200)
        finally:
            storage.DATA_DIR = original_data_dir


    def test_workspace_http_uses_gzip_and_static_files_support_etag(self):
        original_data_dir = storage.DATA_DIR
        httpd = None

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()
                auth.ensure_admin()

                admin_token, _ = auth.login(auth.ADMIN_NAME, auth.ADMIN_PASSWORD)
                server.import_demo_data({"id": "user-admin-fixed", "role": "admin"})

                httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.TalentLensHandler)
                thread = threading.Thread(target=httpd.serve_forever, daemon=True)
                thread.start()
                port = httpd.server_address[1]

                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                connection.request(
                    "GET",
                    "/api/workspace",
                    headers={
                        "Cookie": "tl_session=" + admin_token,
                        "Accept-Encoding": "gzip",
                    },
                )
                response = connection.getresponse()
                compressed = response.read()
                self.assertEqual(response.status, 200)
                self.assertEqual(response.getheader("Content-Encoding"), "gzip")
                payload = json.loads(gzip.decompress(compressed).decode("utf-8"))
                self.assertEqual(len(payload["results"]), 200)
                connection.close()

                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                connection.request("GET", "/app.js")
                first = connection.getresponse()
                etag = first.getheader("ETag")
                first.read()
                self.assertTrue(etag)
                connection.close()

                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                connection.request("GET", "/app.js", headers={"If-None-Match": etag})
                second = connection.getresponse()
                second.read()
                self.assertEqual(second.status, 304)
                connection.close()
        finally:
            if httpd:
                httpd.shutdown()
                httpd.server_close()

            storage.DATA_DIR = original_data_dir


    def test_demo_status_reads_manifest_without_loading_full_dataset(self):
        original_data_dir = storage.DATA_DIR

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                storage.DATA_DIR = Path(temp_dir)
                storage.ensure()

                with patch.object(
                    demo_data,
                    "load_dataset",
                    side_effect=AssertionError("状态接口不应加载完整演示数据"),
                ):
                    status = server.demo_data_status()

                self.assertEqual(status["dataset_counts"]["candidates"], 200)
                self.assertFalse(status["is_imported"])
        finally:
            storage.DATA_DIR = original_data_dir


    def test_pair_can_be_scored_without_bundled_demo_data(self):
        result = match_pair(make_candidate(), make_job())

        self.assertIn(
            result["scores"]["status"],
            {
                "ready_for_review",
                "insufficient_data",
                "hard_requirement_unverified",
                "hard_failure",
            },
        )
        self.assertEqual(result["method"]["metric_count"], 80)
        self.assertEqual(len(result["recruiter_dimensions"]), 42)
        self.assertEqual(len(result["candidate_dimensions"]), 38)

    def test_frontend_does_not_display_fixed_admin_credentials(self):
        html = (ROOT / "2-front" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "2-front" / "app.js").read_text(encoding="utf-8")

        self.assertNotIn(auth.ADMIN_NAME, html)
        self.assertNotIn(auth.ADMIN_PASSWORD, html)
        self.assertNotIn(auth.ADMIN_NAME, script)
        self.assertNotIn(auth.ADMIN_PASSWORD, script)

    def test_fixed_admin_is_present_and_not_changeable(self):
        admin = next(
            item for item in auth.list_users()
            if item["fixed"]
        )

        self.assertTrue(admin["fixed"])
        self.assertEqual(admin["role"], "admin")
        self.assertEqual(admin["username"], "系统管理账号")
        self.assertNotEqual(admin["username"], auth.ADMIN_NAME)

        with self.assertRaises(ValueError):
            auth.create_user(auth.ADMIN_NAME, "abcdef")

        with self.assertRaises(ValueError):
            auth.change_own_password(
                admin["id"],
                auth.ADMIN_PASSWORD,
                "newpassword",
            )

        with self.assertRaises(ValueError):
            auth.admin_delete_user(admin["id"])

    def test_captcha_is_single_use(self):
        captcha = auth.make_captcha()
        answer = auth.CAPTCHAS[captcha["captcha_id"]]["answer"]

        self.assertTrue(
            auth.check_captcha(captcha["captcha_id"], answer)
        )
        self.assertFalse(
            auth.check_captcha(captcha["captcha_id"], answer)
        )

    def test_user_password_is_hashed(self):
        username = "test" + __import__("uuid").uuid4().hex[:10]
        user = auth.create_user(username, "abcdef123")

        try:
            self.assertNotIn("password", user)
            self.assertIn("password_hash", user)
            self.assertNotEqual(user["password_hash"], "abcdef123")
            self.assertTrue(
                auth.password_ok(
                    "abcdef123",
                    user["password_salt"],
                    user["password_hash"],
                )
            )
        finally:
            auth.admin_delete_user(user["id"])

    def test_report_html_escapes_untrusted_names(self):
        result = {
            "meta": {
                "candidate_name": "<script>alert(1)</script>",
                "job_title": "岗位",
                "generated_at": "2026-12-16",
            },
            "scores": {
                "status": "insufficient_data",
                "overall": None,
                "recruiter": None,
                "candidate": None,
            },
            "confidence": {"score": 20},
            "executive_summary": "资料不足",
            "gates": [],
            "dimensions": [],
            "recommendations": {"priority_actions": []},
        }

        html = reporting.report_html(result)

        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_demo_reports_are_marked_as_synthetic(self):
        result = {
            "data_source": "synthetic_demo",
            "meta": {
                "candidate_name": "演示候选人",
                "job_title": "演示岗位",
                "generated_at": "2026-12-16",
            },
            "scores": {"status": "insufficient_data"},
            "confidence": {"score": 55},
            "executive_summary": "模拟演示结果",
            "gates": [],
            "dimensions": [],
            "recommendations": {"priority_actions": []},
        }

        html = reporting.report_html(result)
        markdown = reporting.report_markdown(result)

        self.assertIn("模拟演示数据", html)
        self.assertIn("虚构样本", html)
        self.assertIn("模拟演示数据", markdown)
        self.assertIn("虚构样本", markdown)


    def test_frontend_has_distinct_matching_and_report_subpages(self):
        frontend = (ROOT / "2-front" / "app.js").read_text(encoding="utf-8")

        required_renderers = [
            "function render_matching_latest()",
            "function render_matching_reassess()",
            "function render_persona_reports()",
            "function render_persona_report_preview(result, persona)",
            "function render_report_detail_main(result)",
        ]

        for renderer in required_renderers:
            with self.subTest(renderer=renderer):
                self.assertIn(renderer, frontend)

        self.assertIn('if (state.action === "latest")', frontend)
        self.assertIn('if (state.action === "reassess")', frontend)
        self.assertIn('if (state.action === "persona")', frontend)


    def test_batch_ranking_is_not_duplicated_in_the_right_panel(self):
        frontend = (ROOT / "2-front" / "app.js").read_text(encoding="utf-8")

        self.assertNotIn("render_batch_ranking_side", frontend)
        self.assertIn("function render_batch_ranking_page()", frontend)
        self.assertIn("正式排序名单", frontend)
        self.assertIn("完整排名和待复核名单已在主区域展示", frontend)


    def test_hard_gates_use_three_states(self):
        candidate = {
            "skills": None,
            "skills_confirmed_complete": False,
        }
        job = {
            "required_skills": [
                {"name": "Python", "hard": True}
            ]
        }

        gates = hard_gates(candidate, job)

        self.assertEqual(len(gates), 1)
        self.assertEqual(gates[0]["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
