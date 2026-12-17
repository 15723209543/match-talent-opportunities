"""TalentLens双向匹配引擎测试。"""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
BACK_DIR = ROOT / "3-back"
sys.path.insert(0, str(BACK_DIR))

from engine import match_pair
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


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.candidate = make_candidate()
        self.job = make_job()

    def test_metric_count(self):
        self.assertEqual(len(METRICS), 80)
        self.assertEqual(
            sum(item["side"] == "recruiter" for item in METRICS),
            42,
        )
        self.assertEqual(
            sum(item["side"] == "candidate" for item in METRICS),
            38,
        )

    def test_result_shape(self):
        result = match_pair(self.candidate, self.job)

        self.assertEqual(len(result["recruiter_dimensions"]), 42)
        self.assertEqual(len(result["candidate_dimensions"]), 38)
        self.assertIn(
            result["scores"]["status"],
            {
                "ready_for_review",
                "insufficient_data",
                "hard_requirement_unverified",
                "hard_failure",
            },
        )

    def test_hard_skill_failure(self):
        candidate = make_candidate()
        candidate["skills"] = [{"name": "Figma", "level": 3}]
        candidate["skills_confirmed_complete"] = True
        self.job["required_skills"][0]["hard"] = True

        result = match_pair(candidate, self.job)

        self.assertEqual(result["scores"]["status"], "hard_failure")
        self.assertIsNone(result["scores"]["overall"])

    def test_protected_field_warning(self):
        candidate = make_candidate()
        candidate["age"] = 28

        result = match_pair(candidate, self.job)

        self.assertIn(
            "protected_fields_excluded_from_scoring",
            result["warnings"],
        )
        self.assertIn(
            "candidate.age",
            result["fairness_audit"]["protected_field_paths"],
        )


if __name__ == "__main__":
    unittest.main()
