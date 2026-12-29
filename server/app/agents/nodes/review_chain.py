"""会后链节点：review_summarizer（A9 汇总）→ coach（A10 复盘教练）。

数值口径：overallScore / conclusion / roundScores / radar 由代码基于全量评估
确定性计算（可信），LLM 仅负责文案（分轮小结/逐题回顾/优势短板/计划/Markdown）。
"""
import logging

from ...services import session_service
from ...services.llm import LLMNotConfiguredError, complete_json
from .. import events
from ..prompts import COACH_SYSTEM, ROUND_LABELS
from ..state import InterviewState

logger = logging.getLogger("app.agents.review_chain")

DIM_KEYS = ("depth", "expression", "match", "potential")
DIM_LABELS = {"depth": "专业深度", "expression": "表达逻辑", "match": "岗位匹配", "potential": "潜力"}


def _sid(state: InterviewState) -> int:
    return int(state["session_id"])


def _avg(scores: dict) -> float:
    return sum(scores.get(k, 6) for k in DIM_KEYS) / 4


async def review_summarizer_node(state: InterviewState) -> dict:
    """聚合全量评估：分轮均分 + 五维雷达 + 总分结论（确定性计算）。"""
    evals = state.get("evaluations", [])
    round_scores = []
    for r, label in enumerate(ROUND_LABELS):
        items = [e for e in evals if e.get("round") == r]
        if not items:
            continue
        avg = sum(_avg(e["scores"]) for e in items) / len(items)
        round_scores.append({"round": r, "label": label, "avg": round(avg, 1)})

    def dim_avg(key: str) -> float:
        if not evals:
            return 0.0
        return round(sum(e["scores"].get(key, 6) for e in evals) / len(evals), 1)

    radar = {
        "depth": dim_avg("depth"),
        "expression": dim_avg("expression"),
        "match": dim_avg("match"),
        "potential": dim_avg("potential"),
        "stability": round((dim_avg("expression") + dim_avg("match")) / 2, 1),
    }
    overall = round(sum(_avg(e["scores"]) for e in evals) / len(evals), 1) if evals else 0.0
    conclusion = (
        "强推荐" if overall >= 8 else "推荐" if overall >= 6.8 else "待定" if overall >= 5.5 else "不建议"
    )
    summary = {
        "overallScore": overall,
        "conclusion": conclusion,
        "roundScores": round_scores,
        "radar": radar,
    }
    return {"review_summary": summary, "stage": "reviewing"}


def _fallback_report(state: InterviewState, summary: dict) -> dict:
    """LLM 不可用时的模板报告兜底。"""
    progress = state.get("progress", {})
    evals = state.get("evaluations", [])
    radar = summary["radar"]

    round_summaries = []
    for rs in summary["roundScores"]:
        items = [e for e in evals if e.get("round") == rs["round"]]
        round_summaries.append(
            {
                "round": rs["round"],
                "label": rs["label"],
                "avg": rs["avg"],
                "summary": [
                    f"{rs['label']}共回答 {len(items)} 个问题，本轮均分 {rs['avg']} 分。",
                    "回答基本讲清了事实，可进一步补充量化口径与取舍理由。"
                    if rs["avg"] >= 5.5
                    else "多个回答偏简略，未能展现与简历匹配的技术深度。",
                    "建议对照报告中的参考要点逐题重练。",
                ],
            }
        )

    question_reviews = []
    for item in progress.get("asked", []):
        if not item.get("answerExcerpt"):
            continue
        scores = item.get("scores") or {k: 6 for k in DIM_KEYS}
        weakest = min(DIM_KEYS, key=lambda k: scores.get(k, 6))
        question_reviews.append(
            {
                "roundLabel": ROUND_LABELS[item["round"]] if item["round"] < 3 else "面试",
                "category": item.get("category", ""),
                "question": item.get("question", ""),
                "answerExcerpt": item.get("answerExcerpt", ""),
                "reference": "建议按「背景-动作-结果」结构作答，补充量化数据与取舍理由。",
                "gap": f"差距在「{DIM_LABELS[weakest]}」维度（{scores.get(weakest, 6)} 分）：回答未覆盖该维度的关键信息。",
                "evidence": item.get("evidence", ""),
                "scores": scores,
            }
        )

    dims_sorted = sorted(
        ({"label": DIM_LABELS[k], "value": radar[k]} for k in DIM_KEYS),
        key=lambda d: d["value"],
        reverse=True,
    )
    strengths = [
        {
            "label": d["label"],
            "value": d["value"],
            "text": f"{d['label']}相对占优（{d['value']} 分），在部分回答中展现了相应能力。",
        }
        for d in dims_sorted[:3]
    ]
    weaknesses = [
        {
            "label": d["label"],
            "value": d["value"],
            "text": f"{d['label']}仍有提升空间（{d['value']} 分），建议针对性补齐案例与数据口径。",
        }
        for d in reversed(dims_sorted[-3:])
    ]
    plan30 = [
        {"id": f"plan-{i + 1}", "order": i + 1, "action": text}
        for i, text in enumerate(
            [
                "用「背景-动作-结果」框架改写 5 个项目故事，每天口述练习 1 题。",
                "对照目标岗位 JD 硬技能清单逐项准备案例，补齐薄弱技术项。",
                "完成 2 场完整模拟面试（不同难度），对照复盘报告验证改进效果。",
                "整理一份个人版「高频问题应答手册」，覆盖项目深挖与系统设计各 10 题。",
            ]
        )
    ]

    md = [f"# 模拟面试复盘报告 · {state['company']} {state['position']}", ""]
    md.append(f"> 总分：**{summary['overallScore']} / 10** ｜ 录用倾向：**{summary['conclusion']}**")
    md.append("")
    md.append("## 五维雷达")
    md.append(
        f"专业深度 {radar['depth']} ｜ 表达逻辑 {radar['expression']} ｜ 岗位匹配 {radar['match']}"
        f" ｜ 潜力 {radar['potential']} ｜ 稳定性 {radar['stability']}"
    )
    md.append("")
    md.append("## 分轮小结")
    for s in round_summaries:
        md.append(f"### {s['label']}（均分 {s['avg']}）")
        md.extend(f"- {line}" for line in s["summary"])
        md.append("")
    md.append("## 逐题回顾")
    for i, q in enumerate(question_reviews):
        md.append(f"### {i + 1}. [{q['roundLabel']} · {q['category']}] {q['question']}")
        md.append(f"- 你的回答：{q['answerExcerpt']}")
        md.append(f"- {q['reference']}")
        md.append(f"- 差距：{q['gap']}")
        md.append("")
    md.append("## 优势与短板")
    md.extend(f"- 优势：{s['text']}" for s in strengths)
    md.extend(f"- 短板：{w['text']}" for w in weaknesses)
    md.append("")
    md.append("## 30 天改进计划")
    md.extend(f"- [ ] {p['action']}" for p in plan30)
    md.append("")

    return {
        "overallScore": summary["overallScore"],
        "conclusion": summary["conclusion"],
        "roundScores": summary["roundScores"],
        "radar": radar,
        "roundSummaries": round_summaries,
        "questionReviews": question_reviews,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "plan30": plan30,
        "contentMd": "\n".join(md),
        "fallback": True,
    }


async def coach_node(state: InterviewState) -> dict:
    sid = _sid(state)
    summary = state.get("review_summary") or {}

    messages_lines = []
    for m in state.get("messages", [])[-60:]:
        role_label = {"interviewer": "面试官", "candidate": "候选人", "director": "（导演）", "system": "（系统）"}.get(
            m.get("role"), m.get("role", "")
        )
        messages_lines.append(f"[{role_label}] {m['content'][:400]}")

    evals_lines = [
        f"第{e['round'] + 1}轮·第{e.get('questionIndex', 0) + 1}题：{e['scores']}｜{e.get('comment', '')}"
        for e in state.get("evaluations", [])
    ]

    report = None
    try:
        user_content = (
            f"目标公司：{state['company']}　岗位：{state['position']}　难度：{state.get('difficulty')}\n\n"
            f"【评分基准（必须采用这些数值，不要自行改算）】\n总分 {summary.get('overallScore')}，"
            f"结论 {summary.get('conclusion')}，分轮均分 {summary.get('roundScores')}，"
            f"五维雷达 {summary.get('radar')}\n\n"
            f"【逐题评分】\n" + "\n".join(evals_lines) + "\n\n"
            f"【面试对话记录（近 60 条）】\n" + "\n".join(messages_lines) + "\n\n"
            f"【简历摘要】\n{state.get('resume_text', '')[:1200]}\n\n"
            f"【JD 摘要】\n{state.get('jd_text', '')[:800]}"
        )
        data = await complete_json(COACH_SYSTEM, user_content, temperature=0.4)
        if isinstance(data, dict) and data.get("roundSummaries"):
            report = data
            # 数值字段强制采用确定性基准
            report.update(
                {
                    "overallScore": summary.get("overallScore", 0),
                    "conclusion": summary.get("conclusion", "待定"),
                    "roundScores": summary.get("roundScores", []),
                    "radar": summary.get("radar", {}),
                }
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("coach fallback: %s", exc)

    if report is None:
        report = _fallback_report(state, summary)

    report_id = await session_service.save_report(sid, report)
    await session_service.patch_session(sid, stage="done")
    await events.emit("report_ready", {"reportId": str(report_id)})
    return {"final_report": report, "stage": "done"}
