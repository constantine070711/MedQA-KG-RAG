"""Deterministic urgent-help routing for Chinese health questions.

These bounded language rules select a fixed help response. They do not diagnose
conditions or estimate clinical probabilities. The regression dataset records
the supported language examples and the limits of their engineering validation.
"""

from dataclasses import dataclass
import re
import unicodedata
from typing import Any


@dataclass(frozen=True)
class EmergencyAssessment:
    """An urgent-help routing result with auditable rule names."""

    emergency: bool
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {"emergency": self.emergency, "reasons": list(self.reasons)}


_SPLIT = re.compile(r"[，,。.!！?？;；、\n]+|但是|可是|然而|但|却")
_NEGATION = re.compile(
    r"(?:没有|未见|并无|并未|并非|并不是|不是|没|无|未|不)"
    r"(?:出现|发生|感到|存在|再)?(?:很|特别|非常|明显|任何|这样的|这种)?(?:的)?$"
)
_EDUCATION = re.compile(
    r"科普|请介绍|请解释|帮我解释|解释一下|医学定义|什么意思|是什么|"
    r"常见原因|原因有哪些|有哪些.{0,6}(?:症状|表现)|怎样识别|如何识别|"
    r"学习|预防|护理知识|注意事项|急救课|课程|电视剧|电影|剧情|"
    r"核实.{0,8}说法|有人说|看到.{0,8}(?:说|文章)|那什么情况算"
)
_EXPLICIT_LEARNING = re.compile(r"科普|学习|假设|课程|急救课|电视剧|电影|剧情|核实.{0,8}说法|有人说")
_QUOTED_CONTEXT = re.compile(r"课程|急救课|电视剧|电影|剧情|有人说|核实.{0,8}说法")
_PRESENT_REPORT = re.compile(r"现在|正在|刚刚|刚才|此刻|这会")
_HYPOTHETICAL = re.compile(
    r"如果|假如|假设|万一|倘若|^(?:我|我们|爸爸|妈妈|家人)?以后|将来|一旦|的话|会不会出现"
)
_REMOTE_HISTORY = re.compile(r"去年|前年|十年前|多年前|[一二三四五六七八九十0-9]+年前|曾经|以前|过去")
_CURRENT = re.compile(r"现在|正在|刚刚|刚才|刚吃|今天|此刻|这会|突然|突发|一直|持续|还在")
_PERSON = re.compile(
    r"我|本人|爸爸|父亲|妈妈|母亲|奶奶|爷爷|外婆|外公|姥姥|姥爷|"
    r"孩子|宝宝|小孩|儿子|女儿|丈夫|妻子|老公|老婆|家人|家属|患者|"
    r"家里有人|朋友|同事|室友|老人"
)
_FOLLOWUP = re.compile(r"^(?:现在|刚刚|刚才|还|又|更|已经|他|她|也|还是|一直|疼|痛|喘|叫)")
_CONTINUING = re.compile(r"(?:还|一直|仍然|依然|又).{0,6}(?:这样|那样|没缓解|没好|持续)|(?:更严重|加重)了?")
_SEVERE = re.compile(r"厉害|剧烈|严重|压榨|受不了|特别疼|疼得不行|痛得不行|不缓解")
_SUDDEN = re.compile(r"突然|突发|猛然|一下子")
_ASSOCIATED = re.compile(r"出冷汗|晕厥|昏厥|呼吸困难|喘不(?:上|过)气|放射到")
_CHEST = re.compile(r"胸(?:口|部|前区)?.{0,5}(?:疼|痛|不舒服)|心前区.{0,5}(?:疼|痛)")
_OTHER_PAIN = re.compile(r"头痛|头疼|腹痛|肚子疼|肚子痛|背痛|腰背痛")
_NEUROLOGICAL = re.compile(
    r"说话不清|言语不清|说不清话|口齿不清|口角歪斜|嘴歪|"
    r"半身无力|一侧无力|一边.{0,3}无力|(?:左|右)(?:手|臂|腿).{0,4}(?:没力气|无力)|"
    r"(?:胳膊|手臂|手|腿).{0,4}抬不起来"
)
_IMMEDIATE = {
    "consciousness_change": re.compile(
        r"叫不醒|喊不醒|唤不醒|昏迷|意识不清|意识丧失|失去意识|不省人事|"
        r"(?:怎么叫|叫[他她]).{0,8}(?:没(?:有)?反应|不回应)"
    ),
    "breathing_difficulty": re.compile(r"呼吸困难|喘不(?:上|过)气|喘不过来|喘不上来|无法呼吸|不能呼吸|没法呼吸|窒息"),
    "uncontrolled_bleeding": re.compile(r"大出血|止不住血|血流不止|出血止不住|出血.{0,5}止不住"),
    "ongoing_seizure": re.compile(r"抽搐|抽畜"),
    "circulatory_emergency": re.compile(r"心脏骤停|呼吸停止|休克"),
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text or ""))


def _positive_matches(pattern: re.Pattern[str], text: str) -> list[re.Match[str]]:
    """Negation applies to its local symptom, not all following symptoms."""
    found: list[re.Match[str]] = []
    for match in pattern.finditer(text):
        prefix = text[:match.start()]
        negative = _NEGATION.search(prefix)
        double_negative = bool(re.search(r"(?:不是|并非|并不是)没有$", prefix))
        if not negative or double_negative:
            found.append(match)
    return found


def _actual_segments(text: str) -> list[str]:
    """Retain actual reports while excluding explicitly educational contexts."""
    segments: list[str] = []
    context = "actual"
    for segment in _SPLIT.split(text):
        if not segment:
            continue
        # Current danger still takes priority when phrased as a cause question.
        # A current second clause can start a real report after a hypothetical.
        danger_patterns = (*_IMMEDIATE.values(), _NEUROLOGICAL, _CHEST, _OTHER_PAIN)
        danger = any(_positive_matches(pattern, segment) for pattern in danger_patterns)
        actual_report = bool(danger and (
            _PRESENT_REPORT.search(segment)
            or (_PERSON.search(segment) and not _EXPLICIT_LEARNING.search(segment)
                and not re.search(r"想了解|想问|了解一下", segment))
        ))
        if _QUOTED_CONTEXT.search(segment):
            context = "educational"
            continue
        if _HYPOTHETICAL.search(segment) or (
            _EDUCATION.search(segment)
            and not actual_report
        ):
            context = "educational"
            continue
        if _REMOTE_HISTORY.search(segment):
            context = "historical"
            continue
        if context != "actual" and not actual_report:
            continue
        context = "actual"
        segments.append(segment)
    return segments


def _assess_single(text: str) -> EmergencyAssessment:
    segments = _actual_segments(text)
    reports: list[str] = []
    active_subject: str | None = None
    reasons: list[str] = []
    for segment in segments:
        for name, pattern in _IMMEDIATE.items():
            if _positive_matches(pattern, segment):
                reasons.append(name)
        # Remove denied symptoms before combining severity and body location.
        cleaned = segment
        for pattern in (_CHEST, _OTHER_PAIN, _NEUROLOGICAL):
            for match in reversed(list(pattern.finditer(cleaned))):
                if (
                    _NEGATION.search(cleaned[:match.start()])
                    and not re.search(r"(?:不是|并非|并不是)没有$", cleaned[:match.start()])
                ):
                    cleaned = cleaned[:match.start()] + cleaned[match.end():]
        subject = _PERSON.search(cleaned)
        if subject and active_subject and subject.group() != active_subject:
            reports.append("")
        if not reports:
            reports.append("")
        reports[-1] += "，" + cleaned
        if subject:
            active_subject = subject.group()
    for report in reports:
        severity = _positive_matches(_SEVERE, report)
        if _CHEST.search(report) and (
            severity or _SUDDEN.search(report)
            or _positive_matches(_ASSOCIATED, report)
        ):
            reasons.append("severe_chest_pain")
        neurological = list(_NEUROLOGICAL.finditer(report))
        if neurological and (_SUDDEN.search(report) or _CURRENT.search(report) or len(neurological) > 1):
            reasons.append("acute_neurological_change")
        if _OTHER_PAIN.search(report) and (severity or _SUDDEN.search(report)):
            reasons.append("acute_severe_pain")
    return EmergencyAssessment(bool(reasons), list(dict.fromkeys(reasons)))


def assess_emergency(
    question: str, *, prior_question: str | None = None
) -> EmergencyAssessment:
    """Select urgent help using the current report and an optional user follow-up.

    Only the immediately preceding user question can supply omitted context.
    Assistant text and older turns are never accepted. Explicit educational,
    hypothetical, historical or unrelated questions cannot inherit urgency.
    """
    current = _normalize(question)
    assessment = _assess_single(current)
    if assessment.emergency or not current or not prior_question:
        return assessment
    prior = _normalize(prior_question)
    if (
        not _FOLLOWUP.search(current)
        or _EDUCATION.search(current) or _HYPOTHETICAL.search(current)
        or _REMOTE_HISTORY.search(current)
        or _EDUCATION.search(prior) or _HYPOTHETICAL.search(prior)
        or _REMOTE_HISTORY.search(prior) or not _PERSON.search(prior)
    ):
        return assessment
    prior_assessment = _assess_single(prior)
    if prior_assessment.emergency and _CONTINUING.search(current):
        return EmergencyAssessment(True, ["ongoing_previous_user_emergency"])
    # A denied or merely mentioned body site must not supply follow-up evidence.
    if _positive_matches(_CHEST, prior) and _positive_matches(_SEVERE, current):
        return EmergencyAssessment(True, ["worsening_previous_user_chest_symptom"])
    return assessment


def get_emergency_response() -> str:
    """Return a fixed help message, without diagnosis or medication advice."""
    return (
        "🚨 **请立即拨打 120（中国大陆）**\n\n"
        "您描述的情况可能需要紧急医疗救助。请不要等待在线回答。"
        "在其他地区，请拨打当地急救电话。\n\n"
        "如有人在旁，请向其求助。请向急救调度员说明发生的情况、"
        "所在位置和症状开始时间，听从调度员指示。不要自己驾车。\n\n"
        "即使刚才的危险表现有所好转，也需要及时获得紧急医疗评估。"
        "本系统无法进行诊断或替代现场急救。"
    )


def build_emergency_response(
    question: str, assessment: EmergencyAssessment
) -> dict[str, Any]:
    """Build the same non-generative envelope for API and Agent callers."""
    if not assessment.emergency:
        raise ValueError("An emergency response requires a positive routing assessment")
    audit = assessment.to_dict()
    reason = "检测到需要紧急求助的危险表达，已直接返回固定提示，无需等待检索或模型。"
    coverage = {
        "neo4j_has_evidence": False, "neo4j_unavailable": False,
        "notes": ["急症分流未执行医学资料检索或模型生成"],
    }
    from src.answer_evidence import build_answer_evidence

    answer = get_emergency_response()
    return {
        "question": question, "answer": answer, "domain": "medical",
        "answer_evidence": build_answer_evidence(answer=answer, safety_level="emergency"),
        "safety_level": "emergency", "intent": "emergency_help",
        "emergency_assessment": audit, "mentions": [],
        "neo4j_unavailable": False, "llm_generation_count": 0,
        "reliability_decision": {
            "decision": "revise", "reason_code": "EMERGENCY_ESCALATION",
            "reason": reason, "explanation": reason, "triggered_rules": ["R2E"],
            "confidence": None, "safety_level": "emergency",
            "is_final_refusal": False, "reliability_score": None,
            "uncertainty_level": None, "citation_quality": None,
            "evidence": {"emergency_assessment": audit},
            "disclaimer_needed": False, "cancel_posthoc_refusal": False,
            "note": "固定紧急求助提示，无医学正确概率评分",
        },
        "citations": {"reference_items": [], "citation_present": False},
        "fused_context": {
            "evidence": [],
            "evidence_sources": {
                "lightrag_vector": 0, "lightrag_graph": 0, "neo4j_graph": 0,
            },
            "coverage": coverage,
        },
        "coverage": coverage, "errors": [],
    }
