"""读取并校验离线演示数据。"""

from pathlib import Path
import json


ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "5-yanshi_data"


def read_json(name):
    # 只读取项目中单独保存的演示文件。
    path = DEMO_DIR / name

    if not path.is_file():
        raise FileNotFoundError(f"演示数据文件不存在：{name}")

    return json.loads(path.read_text(encoding="utf-8"))


def load_dataset():
    # 导入之前校验数量、编号和人岗引用是否一致。
    manifest = read_json("manifest.json")
    candidates = read_json("candidates.json")
    jobs = read_json("jobs.json")
    matches = read_json("matches.json")

    if manifest.get("data_type") != "synthetic_demo":
        raise ValueError("演示数据类型不正确")

    if not all(isinstance(rows, list) for rows in (candidates, jobs, matches)):
        raise ValueError("演示数据格式不正确")

    counts = manifest.get("counts", {})
    actual = {
        "candidates": len(candidates),
        "jobs": len(jobs),
        "matches": len(matches),
    }

    # 样本数量必须和清单一致才可以继续导入。
    if actual != counts:
        raise ValueError("演示数据数量与清单不一致")

    candidate_ids = {row.get("id") for row in candidates if isinstance(row, dict)}
    job_ids = {row.get("id") for row in jobs if isinstance(row, dict)}

    if len(candidate_ids) != len(candidates) or None in candidate_ids:
        raise ValueError("人才样本存在重复或无效编号")

    if len(job_ids) != len(jobs) or None in job_ids:
        raise ValueError("岗位样本存在重复或无效编号")

    # 逐条检查匹配编号与引用的人岗编号。
    match_ids = set()

    for row in matches:
        if not isinstance(row, dict):
            raise ValueError("匹配样本格式不正确")

        match_id = row.get("id")

        if not match_id or match_id in match_ids:
            raise ValueError("匹配样本存在重复或无效编号")

        if row.get("candidate_id") not in candidate_ids:
            raise ValueError("匹配样本引用了不存在的人才")

        if row.get("job_id") not in job_ids:
            raise ValueError("匹配样本引用了不存在的岗位")

        match_ids.add(match_id)

    return {
        "manifest": manifest,
        "candidates": candidates,
        "jobs": jobs,
        "matches": matches,
    }
