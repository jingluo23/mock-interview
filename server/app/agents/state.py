"""LangGraph 全局状态（设计书 4.2.2）。

messages / evaluations 使用 operator.add reducer：候选人回答以增量方式
注入（input 的 list 会被追加而非覆盖历史）。
"""
import operator
from typing import Annotated, TypedDict


class InterviewState(TypedDict, total=False):
    # ---- 输入材料 ----
    session_id: str                 # str 化的 BIGINT
    company: str
    position: str
    jd_text: str
    resume_text: str
    difficulty: str                 # easy / normal / hard

    # ---- 会前产物（A1~A4）----
    resume_insight: dict
    jd_profile: dict
    company_intel: dict
    question_bank: dict             # {hr/tech/director: {outline, questions[]}}

    # ---- 会话控制 ----
    stage: str                      # preparing / interviewing / reviewing / done
    round_index: int                # 0=HR 1=Tech 2=Director
    progress: dict                  # {roundIndex, questionSeq, probeDepth, maxProbe, asked[]}

    # ---- 消息与评估（累加式 reducer）----
    messages: Annotated[list[dict], operator.add]
    evaluations: Annotated[list[dict], operator.add]

    # ---- 导演指令与会后产物 ----
    director_command: dict          # {action, reason, probeHint, energy}
    force_end: bool                 # 提前结束标记
    review_summary: dict            # A9 会后汇总（分轮均分/五维雷达基准）
    final_report: dict              # A10 产物


# 消息元素协议（与前端 MessageBubble 消费字段一致）：
# {role: interviewer/candidate/system/director, agent: hr/tech/director|None,
#  content: str, round: int}
