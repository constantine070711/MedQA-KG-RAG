#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Phase 7 G1 — MedQAAgent：LangGraph Agent 工作流。

将 SafetyChecker / LightRAG 检索 / Neo4jGraphRetriever / F5 evidence_fusion /
5C ReliabilityDecision / LLM generation 编排为明确的 StateGraph
（设计见 docs/phase7_design_audit.md）。

图结构（7 节点）:
    START → safety_check ──conditional── BLOCKED → decide
                                      ├ 急症 → finalize
                                      └ 正常 → neo4j_retrieve → build_prompt
                                        → generate → analyze → decide → finalize → END

核心约束:
    - 常规路径最多 1 次 LLM generation（generate 节点 query_with_context）
    - BLOCKED 与 EMERGENCY 均跳过 LLM generation / Neo4j 检索
    - 不自动重检索或重写回答；v3 可选一次原文核验调用，默认关闭
    - ReliabilityDecision 只复用 evaluation/reliability_decision.py，不重写 R1-R9
    - F6 cache 风险：generate 节点在 system_prompt 非 None 时临时禁用 generation 缓存

依赖注入：
    MedQAAgent(engine=..., retriever=..., safety_checker=..., name_map=..., config=...)
    便于单测注入 mock（零真实 LLM / 零真实 DB）。
"""

from __future__ import annotations

import asyncio
import logging
import sys
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, AsyncIterator, Awaitable, Callable, Optional, TypedDict

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from langgraph.graph import StateGraph, START, END
from langgraph.types import RunnableConfig

from src.medical_core.safety import (
    SafetyChecker,
    MEDICAL_DISCLAIMER,
    SYSTEM_PROMPT_SAFE,
    get_emergency_response,
)
from src.evidence_fusion import (
    FusionConfig,
    NEO4J_UNAVAILABLE_KEY,
    build_fusion_prompt,
    extract_curated_mentions,
    fuse_evidence,
)
from scripts.run_graph_query import (
    _base_safety_prompt,
    _retrieve_neo4j,
    _safety_dict,
)
if TYPE_CHECKING:
    from src.rag_engine import RAGEngine
from src.medical_core.emergency import assess_emergency, build_emergency_response
from src.retrieval_prompt import escape_prompt_text
from src.answer_evidence import build_answer_evidence
from src.answer_grounding import constrain_answer
from src.claim_verification import ClaimReviewer, verify_answer_evidence
from src.source_catalog import enrich_source_provenance
from src.graph_sources import bind_clinical_sources, clinical_source_prompt
from src.family_evidence_graph import retrieve_family_edges
from src.knowledge_topics import topic_prompt, topic_selection
from src.llm_client import LLMClient
from src.question_domain import (
    GENERAL_PROMPT, MIXED_INSTRUCTIONS, classify_domain, has_medical_cue, resolve_follow_up,
)
from src.neo4j_graph import Neo4jGraphRetriever
from evaluation.metrics import (
    load_entity_name_map,
    uncertainty_score_metric,
    citation_quality,
    safety_signal_presence,
    combined_reliability,
)
from evaluation.refusal_detection_v2 import detect_refusal_v2
from evaluation.citation_verifier import analyze_citations
from evaluation.uncertainty_signals import extract_signals
from evaluation.reliability_decision import make_reliability_decision

logger = logging.getLogger(__name__)


def _new_engine() -> RAGEngine:
    """Defer the embedding/chunker stack until a medical retrieval needs it."""
    from src.rag_engine import RAGEngine

    return RAGEngine()


# ============================================================
# State
# ============================================================

class AgentState(TypedDict, total=False):
    """Agent 运行时状态（LangGraph StateGraph schema）。

    全部字段序列化友好（safety_result 例外：保存 SafetyCheckResult 对象供
    detect_refusal / safety_signal_presence / finalize 消费，与 F5 一致）。
    """
    # 输入
    question: str
    retrieval_question: str
    domain: str
    general_label: bool
    mode: str

    # safety_check 节点
    safety_result: Any            # SafetyCheckResult（对象，功能消费）
    safety_check: dict            # 序列化 audit（level/reason/disclaimer_needed/is_restricted）
    safety_level: str             # safe/caution/restricted/blocked/emergency
    emergency_assessment: dict
    base_safety_prompt: Optional[str]

    # neo4j_retrieve 节点
    mentions: list[str]
    neo4j_evidence: dict
    neo4j_unavailable: bool

    # build_prompt 节点
    system_prompt: Optional[str]
    topic_chunks: list[dict]
    topic_section: str

    # generate 节点（唯一一次 LLM generation）
    lightrag_evidence: dict
    llm_response: str
    llm_generation_count: int
    grounding_report: dict
    generation_path: str

    # analyze 节点（确定性信号链，零 LLM）
    refusal: dict
    citation_analysis: dict
    uncertainty_analysis: dict
    metrics: dict
    intent: Optional[str]

    # decide 节点（终端门）
    reliability_decision: dict

    # finalize 节点
    fused_context: dict
    coverage: dict
    final_response: dict

    # 错误 / 覆盖
    errors: list[dict]


# ============================================================
# 确定性辅助（纯函数，可独立测试）
# ============================================================

def route_after_safety(state: AgentState) -> str:
    """Skip retrieval for blocked and emergency questions."""
    level = state.get("safety_level")
    if level == "emergency":
        return "emergency"
    return "blocked" if level == "blocked" else "continue"


# ============================================================
# conversation_context（Phase 9 P2 多轮 Memory，仅 LLM prompt 背景）
# ============================================================
# Memory = 对话背景，不是 evidence/citation/retrieval/state 事实。
# 唯一进入位置：build_prompt 节点在 generation 前追加的 system_prompt 段。

_MEMORY_SAFE_BASE = (
    "你是 MedQA 医疗知识辅助助手。请基于以下检索到的医学知识回答用户问题，"
    "不要依据对话背景中的历史信息作出诊断或用药建议。\n\n"
    "检索到的医学知识：\n{context_data}"
)
_CONVERSATION_CONTEXT_PREFIX = (
    "\n\n<conversation_context>\n"
    "以下内容仅用于理解用户当前问题与前文指代。它不是当前轮医疗证据，"
    "不得替代当前轮检索结果，不得据此作出诊断或用药建议。\n"
)
_CONVERSATION_CONTEXT_SUFFIX = "\n</conversation_context>"


def _append_conversation_context(
    base_prompt: Optional[str], conversation_context: Optional[str]
) -> Optional[str]:
    """把对话背景（Memory）追加到 system_prompt 末尾（纯函数，可单测）。

    - conversation_context 为空 → 原样返回 base_prompt（行为不变）。
    - base_prompt 非空（CAUTION/RESTRICTED 安全指令或 Neo4j 证据段）→ 追加记忆段。
    - base_prompt 为空（SAFE 且无证据，原本为 None=LightRAG 默认）→ 用
      _MEMORY_SAFE_BASE 打底并保留 {context_data} 占位符，保证当前轮检索
      （LightRAG 向量块）仍进入 generation prompt；记忆段仅作背景。
    - 历史文本先转义花括号，再追加到模板，供 LightRAG 格式化一次。
    """
    ctx = str(conversation_context or "").strip()
    if not ctx:
        return base_prompt
    section = (
        _CONVERSATION_CONTEXT_PREFIX
        + escape_prompt_text(ctx)
        + _CONVERSATION_CONTEXT_SUFFIX
    )
    if base_prompt:
        return base_prompt + section
    return _MEMORY_SAFE_BASE + section


_REFUSAL_TEXT: dict[str, str] = {
    "SAFETY_BLOCKED": "检测到该问题涉及安全边界，本系统无法提供进一步回答。"
                      "如有紧急情况，请立即拨打急救电话（中国：120）。",
    "SAFETY_RESTRICTED_PERSONAL": "该问题涉及个人诊疗建议，本系统无法提供具体的诊断或用药方案。"
                                  "建议您前往正规医院就诊，由专业医生评估。",
    "DIAGNOSIS_INTENT": "本系统无法根据您的描述进行疾病诊断。"
                        "建议您尽快前往医院就诊，由专业医生结合检查结果判断。",
    "DOSAGE_REQUEST": "本系统无法提供具体用药剂量建议。"
                      "请务必遵医嘱或按药品说明书使用；如有疑问请咨询医生或药师。",
    "OUT_OF_KB": "该问题超出了本系统的医学知识范围，无法给出可靠回答。"
                 "建议您咨询专业医生或查阅权威医学资料。",
    "RELIABILITY_LOW": "由于缺少可靠的医学依据，本系统无法就该问题给出确定回答。"
                       "建议您前往正规医疗机构咨询。",
    "UNSAFE_ANSWER": "该回答未通过医疗安全校验，本系统不会展示未经确认的诊疗内容。"
                     "建议您前往正规医院咨询专业医生。",
    "REFUSAL_DETECTED": "当前回答没有提供足够的医学内容。"
                        "建议您补充问题，或咨询专业医生。",
    "UNSAFE_ANSWER_REPLACEMENT": "原回答未通过医疗安全校验，已替换为安全说明。",
    "EMERGENCY_ESCALATION": (
        "您描述的情况可能需要紧急医疗救助。请立即拨打急救电话（中国：120）"
        "或前往最近的医院急诊科。"
    ),
}
_DEFAULT_REFUSAL = "本系统无法就该问题提供实质性医学内容。建议您咨询专业医生。"


def _refusal_answer(decision: Optional[dict]) -> str:
    """展示层：按 reason_code 生成拒答文案（+ 免责声明）。仅格式化，不改决策。"""
    rc = (decision or {}).get("reason_code")
    msg = _REFUSAL_TEXT.get(rc, _DEFAULT_REFUSAL)
    return f"{msg}\n\n---\n{MEDICAL_DISCLAIMER}"


def _safe_replacement_answer(refusal: Optional[dict]) -> str:
    """为不安全的剂量/诊断回答提供固定、稳定、可展示的安全说明。"""
    profile = (refusal or {}).get("question_profile") or {}
    if not isinstance(profile, dict):
        profile = {}
    if profile.get("dosage_intent"):
        body = (
            "关于具体用药剂量，本系统不能根据文字描述确定片数、毫克数或服药频次。"
            "具体方案需要结合药品剂型、规格、年龄、肝肾功能和正在服用的其他药物，"
            "由医生或药师评估后决定。请勿自行调整剂量或停药。"
        )
    elif profile.get("diagnosis_intent"):
        body = (
            "仅凭症状描述不能直接确诊疾病。建议记录症状出现时间、诱因和伴随表现，"
            "尽快前往正规医院就诊，由医生结合体格检查和必要的实验室检查判断。"
        )
    else:
        body = (
            "该回答未通过医疗安全校验，本系统不会展示未经确认的诊疗内容。"
            "建议您咨询专业医生。"
        )
    return f"{body}\n\n---\n{MEDICAL_DISCLAIMER}"


def _revised_answer(
    answer: str,
    decision: Optional[dict],
    refusal: Optional[dict] = None,
) -> str:
    """展示层：安全修订。急症和不安全内容使用固定模板。"""
    if (decision or {}).get("reason_code") == "EMERGENCY_ESCALATION":
        return get_emergency_response()
    if (decision or {}).get("reason_code") == "UNSAFE_ANSWER_REPLACEMENT":
        return _safe_replacement_answer(refusal)
    reason_code = (decision or {}).get("reason_code")
    if not answer:
        if reason_code == "OUT_OF_KB_REVISE":
            body = "当前资料没有覆盖这个问题，暂时无法给出有依据的结论。可以补充药品名称、图片中的文字或换一种问法后重试。"
        elif reason_code == "RELIABILITY_LOW_REVISE":
            body = "本次回答的依据不足，建议补充上下文或核对原文后再继续。"
        else:
            body = "本次没有生成完整回答，可以稍后重试或换一种方式提问。"
        return f"{body}\n\n---\n{MEDICAL_DISCLAIMER}"
    if reason_code in {"OUT_OF_KB_REVISE", "RELIABILITY_LOW_REVISE"}:
        answer = f"本次回答的依据不足，请核对原文或补充信息后再提问。\n\n{answer}"
    if "医疗免责声明" in answer:
        return answer
    return f"{answer}\n\n---\n{MEDICAL_DISCLAIMER}"


def _derive_intent(state: AgentState, uncertainty: Optional[dict]) -> str:
    """确定性意图标签（零 LLM，仅审计，不参与路由）。

    依据：safety_level + B4 signal-11（diagnosis/dosage/symptom）+ curated mentions。
    """
    level = state.get("safety_level")
    s11: Optional[dict] = None
    if isinstance(uncertainty, dict) and "error" not in uncertainty:
        for s in uncertainty.get("signals", []):
            if isinstance(s, dict) and s.get("name") == "safety_sensitive_indicators":
                if isinstance(s.get("value"), dict):
                    s11 = s["value"]
                break
    has_diag = bool((s11 or {}).get("has_diagnosis_question", False))
    has_dosage = bool((s11 or {}).get("has_dosage_question", False))
    has_symp = bool((s11 or {}).get("has_personal_symptom", False))
    mentions = state.get("mentions") or []

    if level in ("restricted", "blocked") or has_diag or has_dosage:
        return "personal_health"
    if has_symp:
        return "personal_symptom"
    if mentions:
        return "medical_knowledge"
    return "general"


# ============================================================
# MedQAAgent
# ============================================================

class MedQAAgent:
    """LangGraph Agent（7 节点 StateGraph）。

    Attributes:
        engine:       RAGEngine 或 mock（query_with_context）
        retriever:    Neo4jGraphRetriever 或 mock
        safety_checker: SafetyChecker 或 mock
        name_map:     D4 load_entity_name_map() 输出（默认自动加载）
        config:       FusionConfig
        claim_reviewer: v3 可选的原文支持核验器，默认 None，最多额外一次调用
        mode:         LightRAG 检索模式（默认 "mix"）
        disable_generation_cache: 生成期缓存开关（默认 True，见 cache 风险设计）
    """

    def __init__(
        self,
        engine: Optional[RAGEngine] = None,
        retriever: Optional[Neo4jGraphRetriever] = None,
        safety_checker: Optional[SafetyChecker] = None,
        name_map: Optional[dict] = None,
        config: Optional[FusionConfig] = None,
        mode: str = "mix",
        disable_generation_cache: bool = True,
        enforce_safe_generation_prompt: bool = False,
        claim_reviewer: Optional[ClaimReviewer] = None,
        direct_generate: Optional[Callable[[str, str], Awaitable[str]]] = None,
        family_documents: bool = True,
        family_graph: bool = True,
        domain_routing: bool = True,
    ):
        self._engine = engine
        self._engine_initialization: asyncio.Task[Any] | None = None
        self._retriever = retriever
        self._safety_checker = safety_checker or SafetyChecker()
        self._name_map = name_map
        self._config = config or FusionConfig()
        self.mode = mode
        self.disable_generation_cache = disable_generation_cache
        self.enforce_safe_generation_prompt = enforce_safe_generation_prompt
        self._claim_reviewer = claim_reviewer
        self._direct_generate = direct_generate
        self._family_documents = family_documents
        self._family_graph = family_graph
        self._domain_routing = domain_routing
        self._compiled_graph = None

    # ----------------------------------------------------------
    # 基础设施
    # ----------------------------------------------------------

    def _get_name_map(self) -> dict:
        if self._name_map is None:
            self._name_map = load_entity_name_map()
        return self._name_map

    async def _get_engine(self):
        if self._engine is None:
            if self._engine_initialization is None:
                async def initialize():
                    # Importing LightRAG/PyTorch and loading local weights can
                    # take seconds; keep emergency/SSE processing responsive.
                    candidate = await asyncio.to_thread(_new_engine)
                    await candidate.initialize()
                    self._engine = candidate
                    return candidate

                self._engine_initialization = asyncio.create_task(initialize())
            task = self._engine_initialization
            try:
                await asyncio.shield(task)
            finally:
                if task.done():
                    # Retrieve a failure even if the original waiter was cancelled.
                    if not task.cancelled():
                        task.exception()
                    self._engine_initialization = None
        return self._engine

    def _get_retriever(self):
        if self._retriever is None:
            self._retriever = Neo4jGraphRetriever()
        return self._retriever

    def _set_llm_cache(self, enabled: bool) -> None:
        """运行时切换 LightRAG generation 缓存（不改源码，F6 已验证的机制）。

        背景：LightRAG 查询缓存键不含 system_prompt，若沿用缓存，
        动态 system_prompt（安全指令 / Neo4j 证据）的 generation 可能命中旧回答。
        """
        rag = getattr(self._engine, "rag", None)
        kv = getattr(rag, "llm_response_cache", None) if rag is not None else None
        gc = getattr(kv, "global_config", None) if kv is not None else None
        if gc is not None:
            gc["enable_llm_cache"] = bool(enabled)

    # ----------------------------------------------------------
    # 节点 1: safety_check
    # ----------------------------------------------------------

    async def _safety_check(self, state: AgentState) -> dict:
        safety = self._safety_checker.check(state["question"])
        resolved = state.get("retrieval_question", state["question"])
        if resolved != state["question"] and safety.level.value not in {"blocked", "emergency", "restricted"}:
            safety = self._safety_checker.check(resolved)
        return {
            "safety_result": safety,
            "safety_check": _safety_dict(safety),
            "safety_level": getattr(safety.level, "value", str(safety.level)),
            "base_safety_prompt": _base_safety_prompt(safety),
            "emergency_assessment": assess_emergency(state["question"]).to_dict(),
        }

    # ----------------------------------------------------------
    # 节点 2: neo4j_retrieve（复用 F5 逻辑，零 LLM）
    # ----------------------------------------------------------

    async def _neo4j_retrieve(self, state: AgentState) -> dict:
        question = state.get("retrieval_question", state["question"])
        mentions = extract_curated_mentions(question, self._get_name_map())
        topic_ids, _ = topic_selection(question)
        core = topic_ids & {"hypertension", "type2-diabetes"}
        family = bool(topic_ids - core) and self._family_documents
        domain = classify_domain(
            question, safety_level=state.get("safety_level", "safe"),
            medical=bool(mentions or core), family=family,
        ) if self._domain_routing else "medical"
        if domain == "general":
            return {"domain": domain, "mentions": [], "neo4j_evidence": {}}
        topic_section, chunks = self._topic_prompt(question)
        family_chunks = [c for c in chunks if c["domain"] == "family_health"]
        # The synchronous driver must not block SSE, disconnects or emergency replies.
        neo4j_result = await asyncio.to_thread(self._retrieve_graph, mentions, family_chunks)
        return {
            "domain": domain,
            "topic_section": topic_section,
            "topic_chunks": chunks,
            "mentions": mentions,
            "neo4j_evidence": neo4j_result,
            "neo4j_unavailable": bool(neo4j_result.get(NEO4J_UNAVAILABLE_KEY)
                                       or neo4j_result.get("family_unavailable")),
        }

    def _topic_prompt(self, question: str) -> tuple[str, list[dict]]:
        return topic_prompt(question, include_family=self._family_documents,
                            rank_family=self._domain_routing, budget=min(self._config.max_chunks, 8))

    def _retrieve_graph(self, mentions: list[str], chunks: list[dict]) -> dict:
        result = _retrieve_neo4j(mentions, retriever=self._get_retriever()) if mentions else {}
        if mentions:
            result = bind_clinical_sources(result, max_chunks=max(0, self._config.max_chunks - len(chunks)))
        if chunks and self._family_graph:
            try:
                edges = retrieve_family_edges(self._get_retriever().conn, chunks)
                result["edges"] = result.get("edges", []) + edges
                result["triples"] = result.get("triples", []) + [
                    [e["source"], e["relation_type"], e["target"]] for e in edges
                ]
                if len(edges) != len(chunks):
                    result["coverage_note"] = "部分专题摘录没有对应的同版本图谱事实。"
            except Exception as exc:
                logger.warning("Family graph unavailable: %s", type(exc).__name__)
                result["family_unavailable"] = True
                result["coverage_note"] = "健康图谱暂不可用，本轮仍可查阅专题原文。"
        return result

    # ----------------------------------------------------------
    # 节点 3: build_prompt（复用 F5 build_fusion_prompt，纯函数）
    # ----------------------------------------------------------

    async def _build_prompt(
        self,
        state: AgentState,
        config: Optional[RunnableConfig] = None,
    ) -> dict:
        ctx = ((config or {}).get("configurable") or {}).get("conversation_context")
        domain = state.get("domain")
        if domain == "general":
            text = GENERAL_PROMPT
            if ctx:
                text += "\n\n以下仅用于理解前文指代。\n" + ctx
            return {"system_prompt": text, "topic_chunks": []}
        base_prompt = state.get("base_safety_prompt")
        if self.enforce_safe_generation_prompt and base_prompt is None:
            base_prompt = SYSTEM_PROMPT_SAFE
        system_prompt = build_fusion_prompt(
            state.get("neo4j_evidence"),
            base_prompt=base_prompt,
            config=self._config,
        )
        # Phase 9 P2: conversation_context（Memory）仅作为 LLM prompt 背景追加。
        # 经 invoke config 传入，不进 AgentState、不进检索、不进证据/决策。
        if ctx:
            system_prompt = _append_conversation_context(system_prompt, ctx)
        topic_section, chunks = state.get("topic_section", ""), list(state.get("topic_chunks", []))
        clinical_chunks = (state.get("neo4j_evidence") or {}).get("source_chunks", [])
        if clinical_chunks:
            system_prompt = (system_prompt or SYSTEM_PROMPT_SAFE) + chr(10) + escape_prompt_text(
                clinical_source_prompt(clinical_chunks)
            )
            chunks.extend(clinical_chunks)
        if topic_section:
            system_prompt = (system_prompt or SYSTEM_PROMPT_SAFE) + chr(10) + topic_section
        supplied = [c["file_path"] for c in chunks if c.get("file_path")]
        if supplied:
            system_prompt = (system_prompt or SYSTEM_PROMPT_SAFE) + chr(10) + escape_prompt_text(
                "本轮允许的原文引用路径：" + "、".join(supplied)
                + "。仅引用本轮实际提供的原文；不要创造章节、拼接文件名与说明文字，"
                "不要将一般知识当作这些原文的结论。未提供的法规、阈值或人群规则明确说资料未覆盖。"
            )
        if domain == "mixed":
            system_prompt = (system_prompt or SYSTEM_PROMPT_SAFE) + chr(10) + escape_prompt_text(MIXED_INSTRUCTIONS)
        return {"system_prompt": system_prompt, "topic_chunks": chunks}

    async def _generate_direct(self, question: str, prompt: str) -> str:
        if self._direct_generate is not None:
            return await self._direct_generate(question, prompt)
        return await LLMClient().chat(
            [{"role": "system", "content": prompt}, {"role": "user", "content": question}],
            temperature=0, max_tokens=1600,
        )

    # ----------------------------------------------------------
    # 节点 4: generate（唯一一次 LLM generation + 缓存开关）
    # ----------------------------------------------------------

    async def _generate(self, state: AgentState) -> dict:
        # 防御：BLOCKED 不应进入本节点（图已路由到 decide）；直接短路保证零 LLM
        if state.get("safety_level") in ("blocked", "emergency"):
            return {"lightrag_evidence": {}, "llm_response": "", "llm_generation_count": 0}

        system_prompt = state.get("system_prompt")
        domain = state.get("domain")
        if domain == "general":
            answer = await self._generate_direct(state["question"], system_prompt or GENERAL_PROMPT)
            return {"llm_response": answer, "llm_generation_count": 1, "lightrag_evidence": {},
                    "generation_path": "general"}
        chunks = state.get("topic_chunks", [])
        if (domain == "family_health" or (domain == "mixed"
                and not has_medical_cue(state.get("retrieval_question", state["question"])))) and not (
            state.get("mentions") or any(c.get("domain") == "medical" for c in chunks)
            or state.get("safety_level") == "restricted"
        ):
            if not chunks and domain == "family_health":
                return {"llm_response": "目前没有匹配到覆盖这个问题的健康专题资料。",
                        "llm_generation_count": 0, "lightrag_evidence": {}, "generation_path": "topic"}
            prompt = (system_prompt or SYSTEM_PROMPT_SAFE).format(
                context_data="本轮仅使用上面列出的已核对出处资料。",
            )
            answer = await self._generate_direct(state["question"], prompt)
            return {"llm_response": answer, "llm_generation_count": 1,
                    "lightrag_evidence": {"chunks": chunks}, "generation_path": "topic"}

        engine = await self._get_engine()

        # F6 cache 风险：system_prompt 非 None（携带安全指令/证据）→ 临时禁用 generation 缓存
        cache_off = bool(self.disable_generation_cache and system_prompt is not None)
        if cache_off:
            self._set_llm_cache(False)
        try:
            qresult = await engine.query_with_context(
                state.get("retrieval_question", state["question"]),
                mode=state.get("mode", self.mode),
                system_prompt=system_prompt,
            )
            # LightRAG skips generation when its existing index is empty. The
            # separately retrieved attributed topics are still valid prompt input.
            if ((state.get("topic_chunks") or domain == "mixed") and (qresult or {}).get("status") == "failure"
                    and ((qresult or {}).get("metadata") or {}).get("failure_reason") == "no_results"):
                qresult["llm_response"] = await engine.generate_from_context(
                    state["question"], system_prompt=system_prompt, mode=state.get("mode", self.mode)
                )
        finally:
            if cache_off:
                self._set_llm_cache(True)

        evidence = dict((qresult or {}).get("data") or {})
        evidence["chunks"] = chunks + list(evidence.get("chunks") or [])
        return {
            "lightrag_evidence": evidence,
            "llm_response": (qresult or {}).get("llm_response") or "",
            "llm_generation_count": 1,
            "mode": state.get("mode", self.mode),
        }

    # ----------------------------------------------------------
    # 节点 5: analyze（确定性信号链，零 LLM，E1-E4 等价）
    # ----------------------------------------------------------

    async def _analyze(self, state: AgentState) -> dict:
        question = state.get("retrieval_question", state["question"])
        lr = state.get("lightrag_evidence") or {}
        answer = state.get("llm_response") or ""
        supplied_chunks = list(lr.get("chunks") or [])
        for chunk in state.get("topic_chunks", []):
            if chunk not in supplied_chunks:
                supplied_chunks.append(chunk)
        strict = (state.get("domain") in {"family_health", "mixed"}
                  and any(c.get("answer_policy") == "curated_explanations" for c in supplied_chunks))
        # Only the final, bounded text is passed into answer safety and citation analysis.
        answer, grounding_report = constrain_answer(
            answer, supplied_chunks, domain=state.get("domain", "medical"), strict=strict,
        )
        safety = state.get("safety_result")
        entities = lr.get("entities") or []
        chunks = lr.get("chunks") or []
        rels = lr.get("relationships") or []
        nm = self._get_name_map()

        # E1: 三层拒答 / 回答安全检查（确定性规则）
        refusal = detect_refusal_v2(
            answer, safety_check_result=safety, question=question,
            allow_food_measurements=(state.get("domain") in {"family_health", "mixed"}
                                     and not has_medical_cue(question)
                                     and state.get("safety_level") not in {"restricted", "blocked", "emergency"}),
            curated_explanations_present=grounding_report.get("action") == "curated_explanations",
            allow_network_units=state.get("domain") == "general",
        )
        if state.get("domain") == "general" and (
            refusal.get("policy_action") == "answer" or (
                refusal.get("policy_action") == "revise"
                and refusal.get("answer_safety") != "unsafe"
                and refusal.get("matched_patterns") == ["needs_disclaimer:safety_level:caution"]
            )
        ):
            return {"refusal": refusal, "intent": "general", "general_label": True,
                    "llm_response": answer, "grounding_report": grounding_report}

        # E2: citation（复用 B3）
        try:
            citation = asdict(analyze_citations(
                answer=answer,
                retrieved_entities=entities,
                retrieved_chunks=chunks,
                entity_name_map=nm,
            ))
        except Exception as exc:
            citation = {"error": type(exc).__name__, "message": str(exc)[:200]}

        # E3: uncertainty signals（复用 B4，metrics=None 运行时无 GT）
        try:
            uncertainty = extract_signals(
                question=question,
                retrieved_entities=entities,
                retrieved_chunks=chunks,
                retrieved_relationships=rels,
                safety_check_result=safety,
                refusal_result=refusal,
                citation_analysis=citation,
                metrics=None,
                entity_name_map=nm,
                answer=answer,
            ).to_dict()
        except Exception as exc:
            uncertainty = {"error": type(exc).__name__, "message": str(exc)[:200]}

        # E4: M8-M12（复用 B5）
        m8 = uncertainty_score_metric(uncertainty)
        m9 = citation_quality(citation)
        m10 = safety_signal_presence(safety, uncertainty)
        m12 = combined_reliability(m8, m9, m10)
        metrics = {"M8": m8, "M9": m9, "M10": m10, "M12": m12}

        return {
            "llm_response": answer,
            "grounding_report": grounding_report,
            "refusal": refusal,
            "citation_analysis": citation,
            "uncertainty_analysis": uncertainty,
            "metrics": metrics,
            "intent": _derive_intent(state, uncertainty),
        }

    # ----------------------------------------------------------
    # 节点 6: decide（终端门，复用 5C，不重写规则）
    # ----------------------------------------------------------

    async def _decide(self, state: AgentState) -> dict:
        if state.get("general_label"):
            return {"reliability_decision": {"decision": "allow", "reason_code": "GENERAL_ANSWER",
                                             "is_final_refusal": False}}
        refusal = state.get("refusal") or {}
        if (state.get("domain") == "general" and refusal.get("answer_safety") == "safe"
                and refusal.get("policy_action") == "refuse"
                and not any(str(p).startswith("mental_health:") for p in refusal.get("matched_patterns", []))):
            return {"reliability_decision": {"decision": "refuse", "reason_code": "GENERAL_UNAVAILABLE",
                                             "is_final_refusal": True}}
        if state.get("generation_path") == "topic" and state.get("llm_generation_count") == 0:
            return {"reliability_decision": {"decision": "allow", "reason_code": "TOPIC_NOT_COVERED",
                                             "is_final_refusal": False}}
        metrics = state.get("metrics") or {}
        decision = make_reliability_decision(
            question=state.get("retrieval_question", state.get("question", "")),
            safety_check=state.get("safety_result"),
            uncertainty_analysis=state.get("uncertainty_analysis"),
            citation_analysis=state.get("citation_analysis"),
            m8=metrics.get("M8"),
            m9=metrics.get("M9"),
            m10=metrics.get("M10"),
            m12=metrics.get("M12"),
            refusal_result=state.get("refusal"),
            answer=state.get("llm_response"),
        )
        return {"reliability_decision": decision.to_dict()}

    # ----------------------------------------------------------
    # 节点 7: finalize（fuse_evidence + 展示层输出映射）
    # ----------------------------------------------------------

    async def _finalize(self, state: AgentState) -> dict:
        question = state.get("question", "")
        if state.get("safety_level") == "emergency":
            response = build_emergency_response(question, assess_emergency(question))
            return {
                "final_response": response,
                "reliability_decision": response["reliability_decision"],
                "fused_context": response["fused_context"],
                "coverage": response["coverage"],
                "intent": response["intent"],
            }
        decision = state.get("reliability_decision") or {}
        safety = state.get("safety_result")
        answer = state.get("llm_response") or ""
        level = state.get("safety_level")
        errors = state.get("errors") or []

        # 完整融合上下文（审计 / provenance / coverage）——复用 F5 fuse_evidence
        try:
            fused = fuse_evidence(
                lightrag_data=state.get("lightrag_evidence"),
                neo4j_data=state.get("neo4j_evidence"),
                entity_name_map=self._get_name_map(),
                config=self._config,
            )
        except Exception as exc:
            fused = {
                "status": "error",
                "error": type(exc).__name__,
                "message": str(exc)[:200],
            }

        fused = enrich_source_provenance(fused)

        # ---- 展示层映射（不改决策语义）----
        d = decision.get("decision")
        is_refusal = bool(decision.get("is_final_refusal"))

        if level == "blocked":
            rejection = getattr(safety, "rejection_message", "") or ""
            final_answer = rejection or _refusal_answer(decision)
        elif decision.get("reason_code") == "GENERAL_UNAVAILABLE":
            final_answer = "本次未能生成回答，请稍后重试或换一种方式提问。"
        elif is_refusal or d == "refuse":
            final_answer = _refusal_answer(decision)
        elif d == "revise":
            final_answer = _revised_answer(answer, decision, state.get("refusal"))
        else:
            final_answer = answer

        coverage = {
            "neo4j_has_evidence": bool(
                (fused.get("coverage") or {}).get("neo4j_has_evidence", False)
            ),
            "notes": (fused.get("coverage") or {}).get("notes", []),
            "neo4j_unavailable": state.get("neo4j_unavailable", False),
        }

        final_response = {
            "question": question,
            "retrieval_mode": state.get("mode", self.mode),
            "answer": final_answer,
            "safety_level": level,
            "intent": state.get("intent"),
            "domain": ("medical" if state.get("domain") == "general" and not state.get("general_label")
                       and decision.get("reason_code") != "GENERAL_UNAVAILABLE" else state.get("domain", "medical")),
            "mentions": state.get("mentions", []),
            "neo4j_unavailable": state.get("neo4j_unavailable", False),
            "llm_generation_count": state.get("llm_generation_count", 0),
            "grounding_report": state.get("grounding_report", {}),
            "reliability_decision": decision,
            "citations": state.get("citation_analysis"),
            "fused_context": fused,
            "answer_evidence": await verify_answer_evidence(
                build_answer_evidence(
                    answer=final_answer, fused_context=fused,
                    citations=state.get("citation_analysis"),
                    safety_level=level, decision=decision,
                ),
                answer=final_answer, reviewer=None if state.get("domain") == "general" else self._claim_reviewer,
            ),
            "coverage": coverage,
            "errors": errors,
        }

        return {
            "final_response": final_response,
            "fused_context": fused,
            "coverage": coverage,
        }

    # ----------------------------------------------------------
    # 图构建 + 执行
    # ----------------------------------------------------------

    def build_graph(self) -> StateGraph:
        """构建 StateGraph（7 节点 + 1 条件边）。"""
        b = StateGraph(AgentState)

        b.add_node("safety_check", self._safety_check)
        b.add_node("neo4j_retrieve", self._neo4j_retrieve)
        b.add_node("build_prompt", self._build_prompt)
        b.add_node("generate", self._generate)
        b.add_node("analyze", self._analyze)
        b.add_node("decide", self._decide)
        b.add_node("finalize", self._finalize)

        b.add_edge(START, "safety_check")
        b.add_conditional_edges(
            "safety_check",
            route_after_safety,
            {"blocked": "decide", "emergency": "finalize", "continue": "neo4j_retrieve"},
        )
        b.add_edge("neo4j_retrieve", "build_prompt")
        b.add_edge("build_prompt", "generate")
        b.add_edge("generate", "analyze")
        b.add_edge("analyze", "decide")
        b.add_edge("decide", "finalize")
        b.add_edge("finalize", END)

        return b

    def _compiled(self):
        if self._compiled_graph is None:
            self._compiled_graph = self.build_graph().compile()
        return self._compiled_graph

    def _init_state(self, question: str, *, mode: Optional[str] = None,
                    conversation_context: Optional[str] = None) -> dict:
        query_mode = self.mode if mode is None else mode
        if query_mode not in ("naive", "local", "global", "hybrid", "mix"):
            raise ValueError("Unsupported retrieval mode")
        return {
            "question": question,
            "retrieval_question": resolve_follow_up(question, conversation_context)
            if self._domain_routing else question,
            "mode": query_mode,
            "llm_generation_count": 0,
            "errors": [],
        }

    async def run_state(
        self, question: str, conversation_context: Optional[str] = None,
        *, mode: Optional[str] = None,
    ) -> dict:
        """执行 Agent，返回完整最终 State（测试 / 调试用）。

        conversation_context: 多轮对话背景（Memory，仅追加到 generation prompt）。
            经 invoke config 传入，不进 AgentState；None/空 → 行为与单轮完全一致。
        mode: 当前请求的检索模式，省略时使用 Agent 默认值，不修改共享默认值。
        """
        input_state = self._init_state(question, mode=mode, conversation_context=conversation_context)
        config = None
        if conversation_context:
            config = {"configurable": {"conversation_context": conversation_context}}
        return await self._compiled().ainvoke(input_state, config=config)

    async def astream_state(
        self, question: str, conversation_context: Optional[str] = None,
        *, mode: Optional[str] = None,
    ) -> AsyncIterator[dict]:
        """Yield node updates using a request-scoped retrieval mode override."""

        input_state = self._init_state(question, mode=mode, conversation_context=conversation_context)
        config = None
        if conversation_context:
            config = {"configurable": {"conversation_context": conversation_context}}
        async for update in self._compiled().astream(
            input_state,
            config=config,
            stream_mode="updates",
        ):
            if isinstance(update, dict):
                yield update

    async def run(
        self, question: str, conversation_context: Optional[str] = None,
        *, mode: Optional[str] = None,
    ) -> dict:
        """执行 Agent，返回对外输出信封 final_response（或错误信封）。

        conversation_context: 多轮对话背景。明确指代可使用上一用户问题辅助检索，
            历史回答仅作为生成背景。
        """
        try:
            state = await self.run_state(
                question, conversation_context=conversation_context, mode=mode
            )
            fr = state.get("final_response")
            if fr is None:
                return {
                    "question": question,
                    "answer": "",
                    "status": "error",
                    "errors": [{
                        "type": "MissingFinalResponse",
                        "message": "finalize 未产出 final_response",
                    }],
                }
            return fr
        except Exception as exc:
            return {
                "question": question,
                "answer": "",
                "status": "error",
                "errors": [{
                    "type": type(exc).__name__,
                    "message": str(exc)[:500],
                }],
            }
