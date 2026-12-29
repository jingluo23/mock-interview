"""面试主循环节点：A9 评估官 → A5 面试导演(Supervisor) → 当前轮面试官(A6/A7/A8)。

路由规则（设计书 4.2.4）在 director_node 内完成确定性修正，
route_by_command 仅依据最终 action 映射 CONTINUE / REVIEW。
所有 LLM 调用均有确定性降级路径，保证面试流程不中断。
"""
import copy
import logging
import re

from ...services import session_service
from ...services.llm import complete_json, stream_text
from .. import events
from ..prompts import (
    DIRECTOR_SYSTEM,
    END_CLOSING,
    EVALUATOR_SYSTEM,
    FALLBACK_NEXT_Q_TRANSITIONS,
    FALLBACK_PROBE_TEMPLATES,
    PERSONAS,
    ROUND_CLOSING,
    ROUND_LABELS,
    ROUND_TYPES,
    SYSTEM_END_CLOSING,
    SYSTEM_ROUND_CLOSING,
    interviewer_system,
)
from ..state import InterviewState

logger = logging.getLogger("app.agents.interview_loop")

DIM_KEYS = ("depth", "expression", "match", "potential")
_VAGUE_RE = re.compile(r"(不知道|不了解|不清楚|记不得|记不清)")


def _clamp(n, lo=1, hi=10) -> int:
    try:
        return max(lo, min(hi, int(round(float(n)))))
    except (TypeError, ValueError):
        return 6


def _sid(state: InterviewState) -> int:
    return int(state["session_id"])


def _bank_questions(state: InterviewState, round_index: int) -> list[dict]:
    return (state.get("question_bank", {}).get(ROUND_TYPES[round_index]) or {}).get("questions") or []


def _excerpt(text: str, max_len: int = 60) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    return t[:max_len] + "…" if len(t) > max_len else t


def _recent_history(state: InterviewState, limit: int = 12) -> list[dict]:
    """最近对话映射为 user/assistant（候选人=user，面试官=assistant）。"""
    history = []
    for m in state.get("messages", [])[-limit:]:
        if m.get("role") == "candidate":
            history.append({"role": "user", "content": m["content"]})
        elif m.get("role") == "interviewer":
            history.append({"role": "assistant", "content": m["content"]})
    return history


def _last_candidate(state: InterviewState) -> dict | None:
    for m in reversed(state.get("messages", [])):
        if m.get("role") == "candidate":
            return m
    return None


# ================= A9 评估官 =================

async def evaluator_node(state: InterviewState) -> dict:
    progress = state["progress"]
    round_index = progress["roundIndex"]
    question_seq = progress["questionSeq"]
    cand = _last_candidate(state)

    questions = _bank_questions(state, round_index)
    current_q = questions[question_seq]["question"] if question_seq < len(questions) else "（题目缺失）"

    if cand:
        try:
            data = await complete_json(
                EVALUATOR_SYSTEM,
                f"当前问题：{current_q}\n\n候选人回答：\n{cand['content']}",
            )
            scores_data = data.get("scores", {})
            evaluation = {
                "scores": {k: _clamp(scores_data.get(k, 6)) for k in DIM_KEYS},
                "comment": str(data.get("comment", ""))[:500],
                "evidence": str(data.get("evidence", ""))[:300],
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("evaluator fallback: %s", exc)
            evaluation = {
                "scores": {k: 6 for k in DIM_KEYS},
                "comment": "评估服务暂不可用，已按中性分记录，不影响面试推进。",
                "evidence": _excerpt(cand["content"], 60),
            }
    else:
        evaluation = {
            "scores": {k: 6 for k in DIM_KEYS},
            "comment": "未捕获到候选人回答，跳过本题评估。",
            "evidence": "",
        }

    evaluation.update(
        {
            "round": round_index,
            "questionIndex": question_seq,
            "answerMsgId": (cand or {}).get("msgId"),
        }
    )

    # 落库 + 更新 asked 摘要
    sid = _sid(state)
    await session_service.add_evaluation(
        sid,
        round_index,
        int(cand["msgId"]) if cand and cand.get("msgId") else 0,
        evaluation["scores"],
        evaluation["comment"],
        evaluation["evidence"],
    )
    progress = copy.deepcopy(progress)
    for item in progress.get("asked", []):
        if item.get("round") == round_index and item.get("qIndex") == question_seq and cand:
            item["answerExcerpt"] = _excerpt(cand["content"], 120)
            item["scores"] = evaluation["scores"]
            item["evidence"] = evaluation["evidence"]

    await events.emit(
        "evaluation",
        {"scores": evaluation["scores"], "comment": evaluation["comment"], "evidence": evaluation["evidence"]},
    )
    return {"evaluations": [evaluation], "progress": progress}


# ================= A5 面试导演（Supervisor）=================

def _deterministic_decide(state: InterviewState, answer_text: str) -> dict:
    """导演 LLM 不可用时的确定性决策（追问/换题/换轮规则）。"""
    progress = state["progress"]
    round_index = progress["roundIndex"]
    probe_depth = progress["probeDepth"]
    question_seq = progress["questionSeq"]
    max_probe = progress["maxProbe"]
    questions = _bank_questions(state, round_index)
    text = str(answer_text or "")
    vague = bool(_VAGUE_RE.search(text))

    if probe_depth < max_probe and (len(text.strip()) < 60 or vague):
        action = "PROBE"
        reason = "回答偏短，先引导候选人展开再决定是否换题" if len(text.strip()) < 60 else "候选人出现卡壳，允许一次提示性追问"
    elif probe_depth < 1 and round_index == 1 and re.search(r"\d", text):
        action = "PROBE"
        reason = "技术面回答出现量化数据，追问数据口径验证真实性"
    elif question_seq < len(questions) - 1:
        action = "NEXT_QUESTION"
        reason = "当前话题信息量足够，切换到下一个考察点"
    elif round_index < 2:
        action = "NEXT_ROUND"
        reason = f"本轮题库已用完，{ROUND_LABELS[round_index]}表现合格，进入下一轮"
    else:
        action = "END"
        reason = "三轮考察全部完成，可以收尾并生成复盘报告"

    probe_hint = ""
    if action == "PROBE" and question_seq < len(questions):
        plans = questions[question_seq].get("probePlan") or []
        if plans:
            probe_hint = plans[probe_depth % len(plans)]

    energy = {"easy": 2, "normal": 3, "hard": 4}.get(state.get("difficulty", "normal"), 3)
    if len(text.strip()) < 30:
        energy = min(5, energy + 1)
    return {"action": action, "reason": reason, "probeHint": probe_hint, "energy": energy}


def apply_routing_rules(action: str, state: InterviewState) -> str:
    """设计书 4.2.4 四条确定性校验规则，防 LLM 幻觉路由。"""
    progress = state["progress"]
    round_index = progress["roundIndex"]
    probe_depth = progress["probeDepth"]
    question_seq = progress["questionSeq"]
    max_probe = progress["maxProbe"]
    questions = _bank_questions(state, round_index)

    if action == "PROBE" and probe_depth >= max_probe:
        action = "NEXT_QUESTION"
    if action == "NEXT_QUESTION" and question_seq >= len(questions) - 1:
        action = "NEXT_ROUND"
    if action == "NEXT_ROUND" and round_index >= len(ROUND_TYPES) - 1:
        action = "END"
    if action not in ("PROBE", "NEXT_QUESTION", "NEXT_ROUND", "END"):
        action = "PROBE" if probe_depth < max_probe else "NEXT_QUESTION"
    return action


async def director_node(state: InterviewState) -> dict:
    progress = state["progress"]
    round_index = progress["roundIndex"]
    question_seq = progress["questionSeq"]
    questions = _bank_questions(state, round_index)
    cand = _last_candidate(state)
    answer_text = cand["content"] if cand else ""

    if state.get("force_end"):
        command = {
            "action": "END",
            "reason": "候选人选择提前结束面试，进入会后复盘链",
            "probeHint": "",
            "energy": 3,
        }
    else:
        try:
            context = (
                f"当前轮次：第 {round_index + 1} 轮（{ROUND_LABELS[round_index]}），"
                f"本轮第 {question_seq + 1} 题（共 {len(questions)} 题），"
                f"当前题已追问 {progress['probeDepth']} 次（上限 {progress['maxProbe']}），"
                f"面试难度：{state.get('difficulty', 'normal')}。\n\n"
                f"当前题目：{questions[question_seq]['question'] if question_seq < len(questions) else '（缺失）'}\n"
                f"候选人最新回答：{answer_text[:800]}\n\n"
                f"最近评估分：{state['evaluations'][-1]['scores'] if state.get('evaluations') else '（无）'}"
            )
            data = await complete_json(DIRECTOR_SYSTEM, context)
            command = {
                "action": str(data.get("action", "")),
                "reason": str(data.get("reason", ""))[:200] or "（导演决策）",
                "probeHint": str(data.get("probeHint", ""))[:300],
                "energy": _clamp(data.get("energy", 3), 1, 5),
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("director fallback: %s", exc)
            command = _deterministic_decide(state, answer_text)

        # 确定性规则校验（防幻觉路由）
        command["action"] = apply_routing_rules(command["action"], state)
        if command["action"] == "PROBE" and not command.get("probeHint"):
            plans = questions[question_seq].get("probePlan") or [] if question_seq < len(questions) else []
            if plans:
                command["probeHint"] = plans[progress["probeDepth"] % len(plans)]

    await events.emit("director", command)
    return {"director_command": command}


def route_by_command(state: InterviewState) -> str:
    return "REVIEW" if state.get("director_command", {}).get("action") == "END" else "CONTINUE"


# ================= 面试官话语生成（A6/A7/A8 分发）=================

async def _speak(
    state: InterviewState,
    round_type: str,
    instruction: str,
    fallback: str,
    temperature: float = 0.75,
) -> str:
    """流式生成面试官话语：逐 token emit；LLM 失败时用固定文案补位。"""
    pieces: list[str] = []
    try:
        system = interviewer_system(round_type, state["company"], state["position"])
        async for chunk in stream_text(system, _recent_history(state), instruction, temperature):
            pieces.append(chunk)
            await events.emit("token", {"content": chunk})
        text = "".join(pieces).strip()
        if text:
            return text
    except Exception as exc:  # noqa: BLE001
        logger.warning("interviewer generation fallback: %s", exc)

    for ch in _chunk_text(fallback):
        await events.emit("token", {"content": ch})
    return fallback


def _chunk_text(text: str, size: int = 2) -> list[str]:
    chars = list(text)
    return ["".join(chars[i : i + size]) for i in range(0, len(chars), size)]


async def interviewer_node(state: InterviewState) -> dict:
    command = state["director_command"]
    action = command["action"]
    progress = copy.deepcopy(state["progress"])
    sid = _sid(state)

    round_index = progress["roundIndex"]
    round_type = ROUND_TYPES[round_index]
    questions = _bank_questions(state, round_index)
    question_seq = progress["questionSeq"]
    cand = _last_candidate(state)
    answer_excerpt = _excerpt(cand["content"], 18) if cand else ""

    new_messages: list[dict] = []
    content = ""

    if action == "PROBE":
        progress["probeDepth"] += 1
        hint = command.get("probeHint") or "这一点能再展开讲讲吗"
        instruction = (
            f"请针对候选人刚才的回答发起追问。追问方向：{hint}。\n"
            f"候选人回答摘录：「{answer_excerpt}」\n"
            "要求：先自然承接候选人的回答（可引用其中一词），再抛出追问，1~3 句。"
        )
        templates = FALLBACK_PROBE_TEMPLATES[round_type]
        fallback = templates[progress["probeDepth"] % len(templates)].format(hint=hint)
        content = await _speak(state, round_type, instruction, fallback)
        await session_service.mark_question_status(sid, round_index, question_seq, "probed")

    elif action == "NEXT_QUESTION":
        progress["questionSeq"] += 1
        progress["probeDepth"] = 0
        next_q = questions[progress["questionSeq"]]
        progress.setdefault("asked", []).append(
            {
                "round": round_index,
                "qIndex": progress["questionSeq"],
                "category": next_q.get("category", ""),
                "question": next_q.get("question", ""),
                "answerExcerpt": "",
            }
        )
        instruction = (
            f"请切换到下一个考察点。新题目：{next_q['question']}\n"
            f"考察意图：{next_q.get('intent', '')}\n"
            "要求：先一句简短过渡（对上一题收束），再自然抛出新题，2~4 句。"
        )
        transitions = FALLBACK_NEXT_Q_TRANSITIONS[round_type]
        fallback = f"{transitions[progress['questionSeq'] % len(transitions)]}{next_q['question']}"
        content = await _speak(state, round_type, instruction, fallback)
        await session_service.mark_question_status(sid, round_index, progress["questionSeq"], "asked")

    elif action == "NEXT_ROUND":
        # 1) 当前轮收尾（系统消息）
        await session_service.add_message(
            sid, round_index, "system", SYSTEM_ROUND_CLOSING.format(label=ROUND_LABELS[round_index])
        )
        new_messages.append(
            {
                "round": round_index,
                "role": "system",
                "agent": None,
                "content": SYSTEM_ROUND_CLOSING.format(label=ROUND_LABELS[round_index]),
            }
        )
        # 2) 推进轮次
        progress["roundIndex"] += 1
        progress["questionSeq"] = 0
        progress["probeDepth"] = 0
        next_type = ROUND_TYPES[progress["roundIndex"]]
        next_persona = PERSONAS[next_type]
        q0 = _bank_questions(state, progress["roundIndex"])[0]
        progress.setdefault("asked", []).append(
            {
                "round": progress["roundIndex"],
                "qIndex": 0,
                "category": q0.get("category", ""),
                "question": q0.get("question", ""),
                "answerExcerpt": "",
            }
        )
        # 3) round 事件（前端全屏轮次过场）
        await events.emit(
            "round",
            {
                "round": progress["roundIndex"],
                "roundType": next_type,
                "interviewer": f"{next_persona['name']} · {next_persona['title'].split(' · ')[0]}",
                "closing": ROUND_CLOSING[round_type],
            },
        )
        # 4) 新轮开场 + 首题
        fallback = f"{next_persona['greeting']}\n\n{q0['question']}"
        instruction = (
            f"你是新进入的面试官{next_persona['name']}（{next_persona['title']}）。"
            f"请做开场（可参考人设开场白：「{next_persona['greeting']}」），然后抛出第一个问题：\n{q0['question']}\n"
            "要求：开场 2~3 句自然寒暄/点明本轮定位，随后清楚抛出首题。"
        )
        content = await _speak(state, next_type, instruction, fallback, temperature=0.65)
        await session_service.mark_question_status(sid, progress["roundIndex"], 0, "asked")
        round_type = next_type  # 面试官消息归属新轮

    else:  # END
        fallback = END_CLOSING[round_type]
        instruction = (
            "面试到这里结束，请以当前人设收尾：感谢候选人的时间，告知稍后会生成复盘报告。2~3 句，"
            "可根据整场面试的氛围稍作个性化，但不要给出评分或结论。"
        )
        content = await _speak(state, round_type, instruction, fallback, temperature=0.6)

    # 导演节奏语（前端居中灰色气泡）
    await session_service.add_message(sid, progress["roundIndex"], "director", command.get("reason", ""))
    new_messages.append(
        {
            "round": progress["roundIndex"],
            "role": "director",
            "agent": None,
            "content": command.get("reason", ""),
            "action": action,
        }
    )

    # END：系统收尾消息 + 转 reviewing
    stage = "reviewing" if action == "END" else "interviewing"
    if action == "END":
        await session_service.add_message(sid, round_index, "system", SYSTEM_END_CLOSING)
        new_messages.append(
            {
                "round": round_index,
                "role": "system",
                "agent": None,
                "content": SYSTEM_END_CLOSING,
            }
        )

    # 面试官话语落库
    await session_service.add_message(sid, progress["roundIndex"], "interviewer", content, agent=round_type)
    new_messages.append(
        {
            "round": progress["roundIndex"],
            "role": "interviewer",
            "agent": round_type,
            "content": content,
        }
    )

    await session_service.patch_session(
        sid, stage=stage, current_round=progress["roundIndex"], progress=progress
    )
    return {"progress": progress, "messages": new_messages, "stage": stage}
