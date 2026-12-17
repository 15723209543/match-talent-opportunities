"""TalentLens报告生成与下载。"""

from html import escape
import csv
import io
import json


PERSONAS = {
    "hr": {
        "name": "招聘人员版",
        "focus": "岗位硬条件、能力证据、风险核验与结构化面试。",
        "items": [
            "先核验硬性条件，再查看企业侧能力证据。",
            "重点检查缺失资料、低分指标和候选人接受岗位的约束。",
            "系统结果只用于辅助筛选，最终判断须由招聘人员复核。",
        ],
    },
    "candidate": {
        "name": "求职者版",
        "focus": "岗位是否符合个人目标、偏好、薪酬与长期发展。",
        "items": [
            "先查看求职者侧匹配情况与主要差距。",
            "向企业确认尚未提供的工作安排、成长机会和福利信息。",
            "结合个人真实目标决定是否继续沟通，不把分数当作唯一依据。",
        ],
    },
    "interviewer": {
        "name": "面试官版",
        "focus": "能力证据追问、评分一致性与公平性核验。",
        "items": [
            "围绕低分或未知指标准备结构化追问。",
            "要求候选人提供可核验的项目、职责和结果证据。",
            "避免询问或使用受保护属性，不以单一指标作结论。",
        ],
    },
    "manager": {
        "name": "人才发展管理者版",
        "focus": "内部流动、能力差距、培养优先级与发展路径。",
        "items": [
            "结合目标岗位识别可迁移能力与关键差距。",
            "优先补齐高权重且资料不足的指标证据。",
            "将匹配结果转化为发展计划，并安排阶段性复核。",
        ],
    },
}


def safe_text(value):
    if value is None:
        return "—"

    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)

    return str(value)


def report_markdown(result, persona="hr"):
    # 按角色组织报告内容，最后拼成 Markdown 文本。
    persona_info = PERSONAS.get(persona, PERSONAS["hr"])
    meta = result.get("meta", {})
    scores = result.get("scores", {})
    gates = result.get("gates", [])
    dimensions = result.get("dimensions", [])
    recommendations = result.get("recommendations", {}).get("priority_actions", [])
    status_names = {
        "ready_for_review": "可进入人工复核",
        "insufficient_data": "资料不足",
        "hard_requirement_unverified": "硬条件待核验",
        "hard_failure": "存在硬条件不符",
    }

    lines = [
        "# TalentLens 双向人岗匹配与人才评价报告",
        "",
        f"- 报告视角：{persona_info['name']}",
        f"- 候选人：{safe_text(meta.get('candidate_name'))}",
        f"- 目标岗位：{safe_text(meta.get('job_title'))}",
        f"- 生成时间：{safe_text(meta.get('generated_at'))}",
        *(
            ["- 数据性质：模拟演示数据（虚构样本，仅用于功能演示）"]
            if result.get("data_source") == "synthetic_demo"
            else []
        ),
        f"- 结果状态：{status_names.get(scores.get('status'), scores.get('status', '—'))}",
        f"- 正式综合分：{safe_text(scores.get('overall'))}",
        f"- 岗位方视角：{safe_text(scores.get('recruiter'))}",
        f"- 求职者视角：{safe_text(scores.get('candidate'))}",
        f"- 资料置信度：{safe_text(result.get('confidence', {}).get('score'))}",
        "",
        "## 系统结论",
        "",
        safe_text(result.get("executive_summary")),
        "",
        "## 本报告关注点",
        "",
        persona_info["focus"],
        "",
    ]

    for item in persona_info["items"]:
        lines.append(f"- {item}")

    lines.extend(["", "## 硬性条件核验", ""])

    if gates:
        for gate in gates:
            lines.append(
                f"- {safe_text(gate.get('gate'))}：{safe_text(gate.get('status'))}"
            )
    else:
        lines.append("当前岗位未配置需要单独核验的硬性条件。")

    lines.extend(["", "## 主要指标", ""])

    top_dimensions = sorted(
        [
            row for row in dimensions
            if row.get("score") is not None
        ],
        key=lambda row: row.get("contribution") or 0,
        reverse=True,
    )[:12]

    for row in top_dimensions:
        lines.append(
            f"- {safe_text(row.get('name'))}："
            f"{safe_text(row.get('score'))}分，"
            f"贡献 {safe_text(row.get('contribution'))}"
        )

    lines.extend(["", "## 待补资料与复核建议", ""])

    if recommendations:
        for item in recommendations:
            lines.append(f"- {safe_text(item)}")
    else:
        lines.append("暂无自动生成的补充建议，请结合原始资料人工复核。")

    lines.extend(
        [
            "",
            "## 使用边界",
            "",
            "本报告用于辅助理解岗位与候选人的双向适配情况，不应单独用于录用、淘汰、晋升、解雇或薪酬决定。资料缺失、置信度不足或硬性条件未核验时，不形成正式综合分。涉及真实人事数据时，应完成授权、告知、最小化处理、留存管理和人工复核。",
        ]
    )

    return "\n".join(lines) + "\n"


def report_html(result, persona="hr"):
    # 报告输出为完整的离线 HTML 页面。
    persona_info = PERSONAS.get(persona, PERSONAS["hr"])
    meta = result.get("meta", {})
    scores = result.get("scores", {})
    gates = result.get("gates", [])
    dimensions = result.get("dimensions", [])
    recommendations = result.get("recommendations", {}).get("priority_actions", [])
    status_names = {
        "ready_for_review": "可进入人工复核",
        "insufficient_data": "资料不足",
        "hard_requirement_unverified": "硬条件待核验",
        "hard_failure": "存在硬条件不符",
    }

    # 四个核心分数单独排成卡片。
    score_cards = [
        ("综合分", scores.get("overall")),
        ("岗位方视角", scores.get("recruiter")),
        ("求职者视角", scores.get("candidate")),
        ("资料置信度", result.get("confidence", {}).get("score")),
    ]

    cards_html = "".join(
        '<div class="score-card"><span>'
        + escape(label)
        + '</span><strong>'
        + escape(safe_text(value))
        + "</strong></div>"
        for label, value in score_cards
    )

    # 硬条件单独列成核验表。
    gate_rows = "".join(
        "<tr><td>"
        + escape(safe_text(row.get("gate")))
        + "</td><td>"
        + escape(safe_text(row.get("status")))
        + "</td></tr>"
        for row in gates
    ) or '<tr><td colspan="2">当前岗位未配置单独核验的硬性条件</td></tr>'

    top_rows = sorted(
        [row for row in dimensions if row.get("score") is not None],
        key=lambda row: row.get("contribution") or 0,
        reverse=True,
    )[:15]

    metric_rows = "".join(
        "<tr><td>"
        + escape(safe_text(row.get("name")))
        + "</td><td>"
        + escape(safe_text(row.get("category")))
        + "</td><td>"
        + escape(safe_text(row.get("score")))
        + "</td><td>"
        + escape(safe_text(row.get("contribution")))
        + "</td></tr>"
        for row in top_rows
    )

    recommendation_html = "".join(
        "<li>" + escape(safe_text(item)) + "</li>"
        for item in recommendations
    ) or "<li>暂无自动生成的补充建议，请结合原始资料人工复核。</li>"

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TalentLens匹配评价报告</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#eef5ff;color:#17324f;font:16px/1.7 "Microsoft YaHei",sans-serif}}
main{{max-width:1080px;margin:36px auto;padding:0 22px 50px}}
header{{padding:30px 34px;border-radius:20px;background:linear-gradient(120deg,#123b68,#2469a7);color:#fff}}
header h1{{margin:0 0 8px;font-size:30px;letter-spacing:1px}}
header p{{margin:0;color:#dcecff}}
.meta{{display:flex;flex-wrap:wrap;gap:10px 24px;margin-top:18px;color:#e5f1ff}}
.panel{{margin-top:18px;padding:24px;border:1px solid #d9e6f5;border-radius:16px;background:#fff;box-shadow:0 10px 28px #163c6510}}
h2{{margin:0 0 14px;font-size:21px}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}
.score-card{{padding:18px;border-radius:12px;background:#f0f6ff}}
.score-card span{{display:block;color:#627b96;font-size:14px}}
.score-card strong{{display:block;margin-top:8px;font-size:27px;color:#1e5b93}}
table{{width:100%;border-collapse:collapse}}
th,td{{padding:11px 12px;text-align:left;border-bottom:1px solid #e8eef5}}
th{{color:#5b7390;background:#f5f8fc}}
.notice{{padding:14px 16px;border-left:4px solid #3984c6;background:#f2f7ff;border-radius:8px}}
footer{{margin-top:22px;color:#667d96;font-size:13px}}
@media(max-width:760px){{.cards{{grid-template-columns:repeat(2,1fr)}}header h1{{font-size:24px}}}}
</style>
</head>
<body>
<main>
<header>
<h1>TalentLens 双向人岗匹配与人才评价报告</h1>
<p>{escape(persona_info["name"])} · {escape(persona_info["focus"])}</p>
<div class="meta">
<span>候选人：{escape(safe_text(meta.get("candidate_name")))}</span>
<span>目标岗位：{escape(safe_text(meta.get("job_title")))}</span>
<span>生成时间：{escape(safe_text(meta.get("generated_at")))}</span>
<span>状态：{escape(status_names.get(scores.get("status"), "待复核"))}</span>
{('<span>数据性质：模拟演示数据（虚构样本）</span>' if result.get("data_source") == "synthetic_demo" else '')}
</div>
</header>
<section class="panel">
<h2>双向评价概览</h2>
<div class="cards">{cards_html}</div>
<p class="notice">{escape(safe_text(result.get("executive_summary")))}</p>
{('<p class="notice">演示数据说明：本报告基于程序生成的虚构样本，仅用于功能演示，不代表真实人员、企业或招聘记录。</p>' if result.get("data_source") == "synthetic_demo" else '')}
</section>
<section class="panel">
<h2>本报告关注点</h2>
<p>{escape(persona_info["focus"])}</p>
<ul>{''.join('<li>' + escape(item) + '</li>' for item in persona_info["items"])}</ul>
</section>
<section class="panel">
<h2>硬性条件核验</h2>
<table><thead><tr><th>核验项目</th><th>状态</th></tr></thead><tbody>{gate_rows}</tbody></table>
</section>
<section class="panel">
<h2>主要指标贡献</h2>
<table>
<thead><tr><th>指标</th><th>类别</th><th>指标分</th><th>贡献</th></tr></thead>
<tbody>{metric_rows}</tbody>
</table>
</section>
<section class="panel">
<h2>复核建议</h2>
<ul>{recommendation_html}</ul>
</section>
<footer>
本报告用于辅助理解岗位与候选人的双向适配情况，不应单独用于录用、淘汰、晋升、解雇或薪酬决定。资料缺失、置信度不足或硬性条件未核验时，不形成正式综合分。
</footer>
</main>
</body>
</html>
"""


def rows_csv(rows, fields):
    # 表格导出时对可能被当作公式的字段做处理。
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()

    for row in rows:
        writer.writerow(
            {
                key: safe_text(row.get(key))
                for key in fields
            }
        )

    return "\ufeff" + output.getvalue()


def results_csv(results):
    # 匹配结果表只导出适合汇总的字段。
    rows = []

    for result in results:
        meta = result.get("meta", {})
        scores = result.get("scores", {})
        rows.append(
            {
                "candidate_name": meta.get("candidate_name"),
                "job_title": meta.get("job_title"),
                "status": scores.get("status"),
                "overall": scores.get("overall"),
                "recruiter": scores.get("recruiter"),
                "candidate": scores.get("candidate"),
                "confidence": result.get("confidence", {}).get("score"),
                "saved_at": result.get("saved_at"),
            }
        )

    return rows_csv(
        rows,
        [
            "candidate_name",
            "job_title",
            "status",
            "overall",
            "recruiter",
            "candidate",
            "confidence",
            "saved_at",
        ],
    )


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"
