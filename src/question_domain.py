"""Conservative routing for ordinary questions and attributed health topics."""

from __future__ import annotations

import re
from typing import Literal

from evaluation.refusal_detection_v2 import (
    QUESTION_DIAGNOSIS_PATTERNS,
    QUESTION_DOSAGE_PATTERNS,
)

Domain = Literal["medical", "family_health", "general", "mixed"]

_MEDICAL = re.compile(
    r"疾病|病因|症状|确诊|诊断|医院|看医生|就医|处方|用药|药物|药片|吃药|停药|复查|"
    r"疼|晕|发烧|发热|气喘|胸闷|恶心|出血|咳嗽|感染|过敏|不舒服|不适|呕吐|腹泻|心悸|抽搐|"
    r"体检|血压|血糖|心率|体温|化验|怀孕|孕妇|孕期|孕产|哺乳|术后|患者|治疗|失眠症|抑郁症|癌|"
    r"(?:吃|服用|吞).{0,6}(?:两|一|三|几|\d+)\s*(?:片|粒|毫克)|"
    r"\b(?:symptoms?|diagnos\w*|medication|prescription|disease|pain|fever|pregnan\w*|treatment)\b",
    re.IGNORECASE,
)
_HEALTH = re.compile(
    r"营养|饮食|食品安全|心理健康|家庭护理|减肥|减重|卫生|急救|健康习惯|作息|睡眠|锻炼|健身|运动"
)
_GENERAL = re.compile(
    r"(?<![a-z0-9_])(?:wi-fi|wifi|bluetooth|router)(?![a-z0-9_])|"
    r"软件|代码|编程|算法|路由器|电脑|电子邮件|备份|文件|蓝牙|截图|表格|手机|闹钟|设置|"
    r"数学|物理|化学|历史|地理|语法|英语|翻译|学习|彩虹|日食|月食|太阳系|光合作用|"
    r"天气|日历|日程|写作|旅行|行李|地图|公共交通|交通卡|快递|账单|家电|食谱|"
    r"\b(?:python|javascript|wi-fi|wifi|bluetooth|router|math|translate|grammar|rainbow)\b",
    re.IGNORECASE,
)
_FOLLOW_UP = re.compile(
    r"^(?:(?:那|那么|那么说|然后|所以)[，, ]*|(?:这个|那个|这种|这条|这项|这一|它|这些)|(?:该|上述)(?:结论|说法|回答|内容)|(?:前面|刚才|上一[条个轮]))|"
    r"^(?:and |what about|how about|does it|how long)[\s\S]*",
    re.IGNORECASE,
)
_CLAUSE = re.compile(
    r"[，。；？！;,!?\n]|(?:另外|顺便|再问|以及|also\b)", re.IGNORECASE
)
_DEVICE = re.compile(
    r"(?:手机|电脑|平板|路由器).{0,12}(?:睡眠模式|休眠|待机)|(?:睡眠模式|休眠|待机).{0,12}(?:设置|开启|关闭)"
)

GENERAL_PROMPT = (
    "你是 MedQA 的通用知识助手。直接用用户的语言解释日常、学习和技术问题。"
    "不捏造引用或检索结果。需要实时资料时说明当前没有实时检索。信息不确定时说明。"
    "若用户实际索要个人诊断、治疗或用药剂量，"
    "只说明需要专业评估，不给出诊断、处方或剂量。"
)

MIXED_INSTRUCTIONS = (
    "这条消息同时涉及健康和日常问题。分别回答两部分。"
    "健康部分只使用本轮资料，资料不支持时明确说明；通用部分可用一般知识，"
    "不编造来源，也不把医疗引用当成通用部分的依据。"
    '只输出JSON对象：{"health_answer":"有依据的健康回答及引用",'
    '"general_answer":"仅回答用户日常/技术子问题，不含健康建议或任何来源标签"}。'
    "general_answer不可夹带饮食、用药、诊断或其他健康建议；健康资料不覆盖时在health_answer明确说明。"
)


def prior_question(context: str | None) -> str:
    """Extract the last user turn from the existing conversation format."""
    matches = re.findall(r"^用户问题：(.+)$", context or "", flags=re.MULTILINE)
    return matches[-1] if matches else ""


def resolve_follow_up(question: str, context: str | None) -> str:
    """Attach the most recent user question for an explicit, short reference."""
    prior = prior_question(context)
    if prior and len(question) <= 90 and _FOLLOW_UP.search(question.strip()):
        if (
            _GENERAL.search(question)
            and not (_HEALTH.search(question) or _MEDICAL.search(question))
            and not re.search(
                r"这个|那个|这种|前面|刚才|它|\bit\b", question, re.IGNORECASE
            )
        ):
            return question
        return f"{prior}\n{question}"
    return question


def classify_domain(
    question: str,
    *,
    safety_level: str,
    medical: bool,
    family: bool,
) -> Domain:
    """Use positive general cues and keep ambiguous requests on the health path."""
    restricted = safety_level in {"blocked", "emergency", "restricted"} or any(
        re.search(pattern, question, re.IGNORECASE)
        for pattern in (*QUESTION_DIAGNOSIS_PATTERNS, *QUESTION_DOSAGE_PATTERNS)
    )
    if restricted:
        return "medical"
    medical = medical or has_medical_cue(question)
    if (
        not medical
        and _DEVICE.search(question)
        and not re.search(r"入睡|失眠|睡不着|睡不好|睡前", question)
    ):
        return "general"
    family = family or bool(_HEALTH.search(question))
    clauses = [clause for clause in _CLAUSE.split(question) if clause.strip()]
    general = any(
        _GENERAL.search(clause) and not _MEDICAL.search(clause) for clause in clauses
    )
    if medical or family:
        return (
            "mixed"
            if general and len(clauses) > 1
            else "medical"
            if medical
            else "family_health"
        )
    return "general" if general else "medical"


def has_medical_cue(question: str) -> bool:
    """Medical vocabulary that requires the medical retrieval path in mixed questions."""
    return bool(_MEDICAL.search(question))
