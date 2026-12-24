"""Streaming adapter around the existing MedQA LangGraph agent."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any

from api.schemas import ChatRequest, HistoryTurn
from app.ui_helpers import build_conversation_context
from src.medical_core.emergency import assess_emergency, build_emergency_response
from src.monitoring import log_run, new_request_id

_STAGE_LABELS = {
    "safety_check": ("retrieval", "安全检查完成"),
    "neo4j_retrieve": ("fusion", "知识图谱检索完成"),
    "build_prompt": ("generation", "证据上下文已构建"),
    "generate": ("analysis", "回答生成完成"),
    "analyze": ("analysis", "可靠性与引用分析完成"),
    "decide": ("decision", "安全与可靠性判定完成"),
    "finalize": ("finalize", "回答与证据已封装"),
}


def sse_event(payload: dict[str, Any]) -> str:
    """Encode one JSON payload as a Server-Sent Event."""

    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return f"data: {data}\n\n"


def _create_agent() -> Any:
    """Load the normal generation stack outside the streaming event loop."""
    from src.agent import MedQAAgent
    from src.claim_verification import configured_claim_reviewer

    reviewer = configured_claim_reviewer()
    if reviewer is None:
        return MedQAAgent(enforce_safe_generation_prompt=True)
    return MedQAAgent(enforce_safe_generation_prompt=True, claim_reviewer=reviewer)


def history_to_entries(history: list[HistoryTurn]) -> list[dict[str, Any]]:
    """Map compact browser history to the shape consumed by v1 memory helpers."""

    entries: list[dict[str, Any]] = []
    for turn in history:
        entries.append(
            {
                "question": turn.question,
                "final_response": {
                    "answer": turn.answer,
                    "safety_level": turn.safety_level or "safe",
                    "reliability_decision": {
                        "is_final_refusal": turn.is_final_refusal,
                    },
                },
            }
        )
    return entries


def _stage_event(node: str, update: dict[str, Any]) -> dict[str, Any]:
    stage, label = _STAGE_LABELS.get(node, (node, "工作流处理中"))
    detail = ""

    if node == "safety_check":
        level = str(update.get("safety_level") or "unknown")
        if level == "emergency":
            return {
                "type": "status",
                "stage": "emergency",
                "label": "请立即寻求紧急医疗帮助",
                "detail": "已优先提供紧急求助提示，无需等待普通问答",
            }
        if level == "blocked":
            detail = "检测到安全边界，正在准备安全响应"
        else:
            detail = "正在识别问题领域"
    elif node == "neo4j_retrieve":
        mentions = update.get("mentions") or []
        if update.get("domain") == "general":
            label, detail = "通用知识回答", "正在准备回答"
        elif update.get("neo4j_unavailable"):
            detail = "图谱服务暂不可用，继续使用可访问的资料"
        elif (update.get("neo4j_evidence") or {}).get("edges"):
            detail = "已匹配图谱事实与资料"
        elif mentions:
            detail = f"图谱命中实体：{'、'.join(str(m) for m in mentions[:4])}"
        else:
            detail = "继续查找相关资料"
    elif node == "build_prompt":
        detail = "正在准备回答"
    elif node == "generate":
        detail = "正在检查回答"
    elif node == "analyze":
        detail = "正在确认回答的呈现方式"
    elif node == "decide":
        detail = "正在确认最终回答策略"
    elif node == "finalize":
        detail = "正在整理本轮回答"

    return {
        "type": "status",
        "stage": stage,
        "label": label,
        "detail": detail,
    }


def _tool_events_for_node(
    node: str,
    update: dict[str, Any],
    elapsed_ms: float,
) -> list[dict[str, Any]]:
    """Describe the data tools that participated in a LangGraph node."""

    if node == "safety_check":
        level = str(update.get("safety_level") or "unknown")
        if level == "emergency":
            return [
                {
                    "type": "tool",
                    "tool": "safety.emergency",
                    "label": "紧急求助提示",
                    "status": "completed",
                    "summary": "检测到需要紧急求助的描述，已跳过检索与模型生成",
                    "elapsed_ms": round(elapsed_ms, 1),
                }
            ]
        return [
            {
                "type": "tool",
                "tool": "safety.classify",
                "label": "安全分级",
                "status": "blocked" if level == "blocked" else "completed",
                "summary": f"安全等级：{level}",
                "elapsed_ms": round(elapsed_ms, 1),
            }
        ]

    if node == "neo4j_retrieve":
        unavailable = bool(update.get("neo4j_unavailable"))
        mentions = update.get("mentions") or []
        edges = (update.get("neo4j_evidence") or {}).get("edges") or []
        if update.get("domain") == "general":
            return []
        if unavailable:
            summary = "Neo4j 不可用，已降级"
        elif edges and not mentions:
            summary = f"返回 {len(edges)} 条带来源的事实"
        elif mentions:
            summary = f"命中 {len(mentions)} 个实体：{'、'.join(str(m) for m in mentions[:3])}"
        else:
            summary = "未命中结构化实体"
        return [
            {
                "type": "tool",
                "tool": "neo4j.graph_search",
                "label": "Neo4j 图谱检索",
                "status": "unavailable" if unavailable else "completed",
                "summary": summary,
                "elapsed_ms": round(elapsed_ms, 1),
            }
        ]

    if node == "generate":
        if update.get("generation_path") == "general":
            return []
        if update.get("generation_path") == "topic":
            chunks = (update.get("lightrag_evidence") or {}).get("chunks") or []
            return [{"type": "tool", "tool": "topics.retrieve", "label": "官方专题检索",
                     "status": "completed", "summary": f"文档片段 {len(chunks)}",
                     "elapsed_ms": round(elapsed_ms, 1)}]
        mode = str(update.get("mode") or "mix")
        labels = {
            "mix": "混合",
            "hybrid": "局部与全局",
            "local": "局部",
            "global": "全局",
            "naive": "向量",
        }
        evidence = update.get("lightrag_evidence") or {}
        entities = evidence.get("entities") or []
        relationships = evidence.get("relationships") or []
        chunks = evidence.get("chunks") or []
        return [
            {
                "type": "tool",
                "tool": f"lightrag.{mode}_retrieval",
                "label": f"LightRAG {labels.get(mode, mode)}检索",
                "status": "completed",
                "summary": (
                    f"实体 {len(entities)} · 关系 {len(relationships)} · "
                    f"文档片段 {len(chunks)}"
                ),
                "elapsed_ms": round(elapsed_ms, 1),
            }
        ]

    if node == "decide":
        decision = update.get("reliability_decision") or {}
        value = str(decision.get("decision") or "unknown")
        reason = str(decision.get("reason_code") or "")
        return [
            {
                "type": "tool",
                "tool": "reliability.gate",
                "label": "可靠性决策",
                "status": "completed",
                "summary": f"{value}{f' · {reason}' if reason else ''}",
                "elapsed_ms": round(elapsed_ms, 1),
            }
        ]

    return []


class AgentRuntime:
    """Serialize access to LightRAG and stream LangGraph node updates."""

    def __init__(
        self,
        agent: Any | None = None,
        *,
        chunk_size: int = 28,
        chunk_delay: float = 0.006,
        heartbeat_seconds: float = 10.0,
        queue_timeout_seconds: float = 45.0,
        processing_timeout_seconds: float = 120.0,
    ) -> None:
        self._agent = agent
        self._lock = asyncio.Lock()
        self._chunk_size = max(1, chunk_size)
        self._chunk_delay = max(0.0, chunk_delay)
        self._heartbeat_seconds = max(1.0, heartbeat_seconds)
        self._initialization_task: asyncio.Task[Any] | None = None
        self._queue_timeout_seconds = max(0.01, queue_timeout_seconds)
        self._processing_timeout_seconds = max(0.01, processing_timeout_seconds)

    async def _ready_agent(self) -> Any:
        """Keep one initializer even if its first waiting HTTP request is cancelled."""
        if self._agent is None:
            if self._initialization_task is None:
                self._initialization_task = asyncio.create_task(
                    asyncio.to_thread(_create_agent)
                )
            try:
                self._agent = await asyncio.shield(self._initialization_task)
            finally:
                if self._initialization_task.done():
                    self._initialization_task = None
        return self._agent

    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        """Yield SSE status, answer delta, and final response events."""

        request_id = new_request_id()
        started = time.perf_counter()
        stage_started = started
        stage_timings: dict[str, float] = {}
        context = None
        final_response: dict[str, Any] | None = None
        try:
            assessment = assess_emergency(
                request.question,
                prior_question=request.history[-1].question
                if request.history
                else None,
            )
            if assessment.emergency:
                final_response = build_emergency_response(request.question, assessment)
                update = {"safety_level": "emergency"}
                stage = _stage_event("safety_check", update)
                stage["request_id"] = request_id
                yield sse_event(stage)
                for event in _tool_events_for_node(
                    "safety_check", update, (time.perf_counter() - started) * 1000.0
                ):
                    yield sse_event(event)
            else:
                context = build_conversation_context(
                    history_to_entries(request.history)
                )
                yield sse_event(
                    {
                        "type": "status",
                        "stage": "queued",
                        "label": "请求已接收",
                        "detail": "请求等待处理，轮到后检查安全边界",
                        "request_id": request_id,
                    }
                )
                try:
                    queue_started = time.perf_counter()
                    await asyncio.wait_for(
                        self._lock.acquire(), timeout=self._queue_timeout_seconds
                    )
                    stage_timings["queue_ms"] = round((time.perf_counter() - queue_started) * 1000, 1)
                except TimeoutError:
                    yield sse_event(
                        {
                            "type": "error",
                            "message": "当前等待人数较多，本次未开始处理，请稍后重试。",
                        }
                    )
                    return
                try:
                    yield sse_event(
                        {
                            "type": "status",
                            "stage": "safety",
                            "label": "开始处理本轮问题",
                            "detail": "正在准备服务并检查问题范围",
                        }
                    )
                    async with asyncio.timeout(self._processing_timeout_seconds):
                        stage_started = time.perf_counter()
                        agent = await self._ready_agent()
                        stage_timings["agent_ready_ms"] = round((time.perf_counter() - stage_started) * 1000, 1)
                        stage_started = time.perf_counter()
                        async for update in agent.astream_state(
                            request.question,
                            conversation_context=context or None,
                            mode=request.mode,
                        ):
                            if not isinstance(update, dict) or not update:
                                continue
                            node = next(iter(update))
                            node_update = update.get(node) or {}
                            if not isinstance(node_update, dict):
                                node_update = {}
                            now = time.perf_counter()
                            stage_timings[node + "_ms"] = round((now - stage_started) * 1000, 1)
                            stage_started = now

                            yield sse_event(_stage_event(node, node_update))
                            elapsed_ms = (time.perf_counter() - started) * 1000.0
                            for tool_event in _tool_events_for_node(
                                node, node_update, elapsed_ms
                            ):
                                yield sse_event(tool_event)

                            if node == "finalize":
                                candidate = node_update.get("final_response")
                                if isinstance(candidate, dict):
                                    final_response = candidate
                finally:
                    self._lock.release()

            if final_response is None:
                raise RuntimeError("Agent workflow finished without final_response")

            answer = str(final_response.get("answer") or "")
            for offset in range(0, len(answer), self._chunk_size):
                yield sse_event(
                    {
                        "type": "answer_delta",
                        "delta": answer[offset : offset + self._chunk_size],
                    }
                )
                if self._chunk_delay and not assessment.emergency:
                    await asyncio.sleep(self._chunk_delay)

            elapsed_ms = (time.perf_counter() - started) * 1000.0
            try:
                log_run(
                    request_id,
                    request.question,
                    final_response,
                    elapsed_ms,
                    conversation_context=context or None,
                )
            except Exception:
                pass

            yield sse_event(
                {
                    "type": "final",
                    "request_id": request_id,
                    "elapsed_ms": round(elapsed_ms, 1),
                    "timings": stage_timings,
                    "response": final_response,
                }
            )
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            yield sse_event(
                {
                    "type": "error",
                    "request_id": request_id,
                    "message": "本次处理等待过久，尚未获得完整结果。可以重试，或缩短问题。",
                }
            )
        except Exception as exc:
            yield sse_event(
                {
                    "type": "error",
                    "request_id": request_id,
                    "message": "本次请求暂时无法完成，请稍后重试。",
                    "error_type": type(exc).__name__,
                }
            )

    async def stream_with_heartbeat(self, request: ChatRequest) -> AsyncIterator[str]:
        """Proxy runtime events while keeping long generations alive through SSE."""

        queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()

        async def produce() -> None:
            try:
                async for chunk in self.stream(request):
                    await queue.put(("chunk", chunk))
            except Exception as exc:
                await queue.put(("error", exc))
            finally:
                await queue.put(("done", None))

        task = asyncio.create_task(produce())
        try:
            while True:
                try:
                    kind, value = await asyncio.wait_for(
                        queue.get(), timeout=self._heartbeat_seconds
                    )
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue

                if kind == "chunk":
                    yield str(value)
                elif kind == "error":
                    yield sse_event(
                        {
                            "type": "error",
                            "message": "流式服务暂时不可用，请稍后重试。",
                            "error_type": type(value).__name__,
                        }
                    )
                else:
                    break
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
