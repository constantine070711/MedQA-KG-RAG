"""Offline checks that retrieved documents reach the generation prompt.

The helper tests use only the standard library. The Agent/engine and LightRAG
contract tests run when the corresponding runtime dependencies are installed.
No test initializes an embedding model, database, or external model client.
"""

from copy import deepcopy
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from src.retrieval_prompt import escape_prompt_text, prepare_retrieval_prompt


DOCUMENT = "DOC_ONLY_78C4 文档中的合成事实 {clinical_fact}"
GRAPH_ENTITY = (
    "GRAPH_ONLY_7C58 {unknown} {context_data} {content_data} "
    "{response_type} {user_prompt} {unknown!r} {{图谱字面}}"
)
MEMORY = (
    'MEMORY_ONLY_2F65 用户记录 {"note": "学习用途"} {{保留}} '
    '{context_data} {content_data} {response_type} {user_prompt} '
    '{unknown:>10} {unknown[0]} {unknown.name} {'
)


def render_prompt(template: str, *, mode: str = "mix") -> str:
    """Apply the same template fields as the pinned LightRAG runtime."""
    fields = {"response_type": "Multiple Paragraphs", "user_prompt": "n/a"}
    fields["content_data" if mode == "naive" else "context_data"] = DOCUMENT
    return template.format(**fields)


class TestPrepareRetrievalPrompt(unittest.TestCase):
    def test_empty_prompt_keeps_lightrag_default(self) -> None:
        for value in (None, ""):
            with self.subTest(value=value):
                self.assertFalse(prepare_retrieval_prompt(value))

    def test_custom_safety_prompt_receives_retrieved_document(self) -> None:
        original = "根据资料作答，不得给出个人诊断。"
        rendered = render_prompt(prepare_retrieval_prompt(original))
        self.assertIn(original, rendered)
        self.assertEqual(rendered.count(DOCUMENT), 1)

    def test_existing_context_is_not_duplicated(self) -> None:
        original = "医学资料开始\n{context_data}\n医学资料结束"
        rendered = render_prompt(prepare_retrieval_prompt(original))
        self.assertEqual(rendered, original.replace("{context_data}", DOCUMENT))

    def test_lightrag_template_fields_are_preserved(self) -> None:
        original = "{response_type}\n{context_data}\n{user_prompt}"
        self.assertEqual(
            render_prompt(prepare_retrieval_prompt(original)),
            "Multiple Paragraphs\n" + DOCUMENT + "\nn/a",
        )

    def test_dynamic_braces_are_literal_text(self) -> None:
        values = (
            '{"drug": "example", "details": {"note": "合成数据"}}',
            "{unknown}",
            "不完整左花括号 {",
            "不完整右花括号 }",
            "{unknown!r} {unknown[0]} {unknown.name} {unknown:>10}",
        )
        for original in values:
            with self.subTest(original=original):
                rendered = render_prompt(prepare_retrieval_prompt(original))
                self.assertIn(original, rendered)
                self.assertEqual(rendered.count(DOCUMENT), 1)

    def test_python_template_escape_keeps_standard_meaning(self) -> None:
        rendered = render_prompt(prepare_retrieval_prompt("{{图谱实体}}"))
        self.assertIn("{图谱实体}", rendered)
        self.assertNotIn("{{图谱实体}}", rendered)

    def test_explicit_escaping_preserves_dynamic_text_and_reserved_names(self) -> None:
        for original in (GRAPH_ENTITY, MEMORY):
            with self.subTest(original=original):
                template = prepare_retrieval_prompt(escape_prompt_text(original))
                rendered = render_prompt(template)
                self.assertIn(original, rendered)
                self.assertEqual(rendered.count(DOCUMENT), 1)

    def test_escaped_context_text_does_not_replace_retrieval_slot(self) -> None:
        original = "字面示例 {{context_data}}"
        rendered = render_prompt(prepare_retrieval_prompt(original))
        self.assertIn("字面示例 {context_data}", rendered)
        self.assertEqual(rendered.count(DOCUMENT), 1)

    def test_context_field_matches_lightrag_mode(self) -> None:
        for mode in ("mix", "local", "global", "hybrid", "naive"):
            for field in ("context_data", "content_data"):
                with self.subTest(mode=mode, field=field):
                    template = prepare_retrieval_prompt("原文 {" + field + "}", mode=mode)
                    self.assertEqual(render_prompt(template, mode=mode), "原文 " + DOCUMENT)

    def test_unknown_nested_fields_keep_inner_reserved_names_literal(self) -> None:
        originals = (
            "{outer:{context_data}}",
            '{"note": "{context_data}", "nested": {"value": "literal"}}',
        )
        for original in originals:
            with self.subTest(original=original):
                rendered = render_prompt(prepare_retrieval_prompt(original))
                self.assertIn(original, rendered)
                self.assertEqual(rendered.count(DOCUMENT), 1)

    def test_unmatched_opening_brace_keeps_later_document_slot(self) -> None:
        original = "未配对左括号 {\n原文开始\n{context_data}\n原文结束"
        rendered = render_prompt(prepare_retrieval_prompt(original))
        self.assertEqual(rendered, original.replace("{context_data}", DOCUMENT))


class FormattingRAG:
    """Emulate the generation template boundary without running a model."""

    def __init__(self) -> None:
        self.prompts: list[str] = []
        self.templates: list[str | None] = []
        self.params: list[object] = []
        self.data = {
            "entities": [],
            "relationships": [],
            "chunks": [{"chunk_id": "doc-only", "content": DOCUMENT}],
        }

    def _record(self, param: object, system_prompt: str | None) -> None:
        self.templates.append(system_prompt)
        self.params.append(param)
        mode = param.mode
        default = "DEFAULT\n{content_data}" if mode == "naive" else "DEFAULT\n{context_data}"
        self.prompts.append(render_prompt(system_prompt or default, mode=mode))

    async def aquery_llm(
        self, question: str, param: object, system_prompt: str | None = None
    ) -> dict:
        self._record(param, system_prompt)
        return {
            "status": "success",
            "data": self.data,
            "metadata": {},
            "llm_response": {"content": "离线测试回答"},
        }

    async def aquery(
        self, question: str, param: object, system_prompt: str | None = None
    ) -> str:
        self._record(param, system_prompt)
        return "离线测试回答"


class TestEngineRetrievalPrompt(unittest.IsolatedAsyncioTestCase):
    async def test_dependency_failure_is_retryable_but_empty_retrieval_is_not(self) -> None:
        from unittest.mock import AsyncMock
        engine, rag = self.make_engine()
        rag.aquery_llm = AsyncMock(return_value={"status": "failure", "metadata": {}, "llm_response": {"content": None}})
        with self.assertRaisesRegex(RuntimeError, "暂时不可用"):
            await engine.query_with_context("合成问题")
        rag.aquery_llm.return_value = {"status": "failure", "metadata": {"failure_reason": "no_results"}, "llm_response": {"content": "No data"}}
        result = await engine.query_with_context("合成问题")
        self.assertEqual(result["llm_response"], "No data")

    @classmethod
    def setUpClass(cls) -> None:
        dependencies = ("lightrag", "langgraph", "neo4j", "sentence_transformers")
        missing = [name for name in dependencies if find_spec(name) is None]
        if missing:
            raise unittest.SkipTest("Runtime dependencies unavailable: " + ", ".join(missing))
        from src.agent import MedQAAgent
        from src.rag_engine import RAGEngine

        cls.agent_type = MedQAAgent
        cls.engine_type = RAGEngine

    def make_engine(self) -> tuple[object, FormattingRAG]:
        engine = self.engine_type.__new__(self.engine_type)
        rag = FormattingRAG()
        engine._rag = rag
        return engine, rag

    async def test_web_safety_levels_retain_documents_with_and_without_graph(self) -> None:
        questions = (
            ("二甲双胍是什么", "safe"),
            ("二甲双胍有什么副作用", "caution"),
            ("二甲双胍一天吃几片", "restricted"),
        )
        for question, expected_level in questions:
            for with_graph in (False, True):
                with self.subTest(level=expected_level, with_graph=with_graph):
                    engine, rag = self.make_engine()
                    agent = self.agent_type(enforce_safe_generation_prompt=True)
                    state = {"question": question}
                    state.update(await agent._safety_check(state))
                    self.assertEqual(state["safety_level"], expected_level)
                    state["neo4j_evidence"] = (
                        {"triples": [[GRAPH_ENTITY, "RELATED_TO", "合成实体"]]}
                        if with_graph else {}
                    )
                    state.update(await agent._build_prompt(state))
                    before = deepcopy(rag.data)
                    result = await engine.query_with_context(
                        question, system_prompt=state["system_prompt"]
                    )
                    self.assertEqual(len(rag.prompts), 1)
                    prompt = rag.prompts[0]
                    self.assertEqual(prompt.count(DOCUMENT), 1)
                    self.assertIn("不得主动提供具体药物剂量", prompt)
                    self.assertEqual(GRAPH_ENTITY in prompt, with_graph)
                    self.assertEqual(rag.data, before)
                    self.assertEqual(result["data"], before)
                    self.assertEqual(result["llm_response"], "离线测试回答")

    async def test_history_and_graph_braces_survive_without_becoming_evidence(self) -> None:
        engine, rag = self.make_engine()
        agent = self.agent_type(enforce_safe_generation_prompt=True)
        state = {"question": "二甲双胍是什么"}
        state.update(await agent._safety_check(state))
        state["neo4j_evidence"] = {
            "triples": [[GRAPH_ENTITY, "RELATED_TO", "合成实体"]]
        }
        state.update(await agent._build_prompt(
            state, config={"configurable": {"conversation_context": MEMORY}}
        ))
        result = await engine.query_with_context(
            state["question"], system_prompt=state["system_prompt"]
        )
        self.assertEqual(len(rag.prompts), 1)
        self.assertIn(DOCUMENT, rag.prompts[0])
        self.assertIn(GRAPH_ENTITY, rag.prompts[0])
        self.assertIn(MEMORY, rag.prompts[0])
        self.assertNotIn(MEMORY, str(result["data"]))
        self.assertNotIn(GRAPH_ENTITY, str(result["data"]))

    async def test_query_and_context_query_keep_default_templates(self) -> None:
        for method in ("query", "query_with_context"):
            with self.subTest(method=method):
                engine, rag = self.make_engine()
                await getattr(engine, method)("合成问题", system_prompt=None)
                self.assertEqual(rag.templates, [None])
                self.assertIn(DOCUMENT, rag.prompts[0])

    async def test_query_boundary_retrieval_and_mode_parameters(self) -> None:
        engine, rag = self.make_engine()
        original = '安全说明 {"data": "literal"}'
        result = await engine.query("合成问题", mode="local", system_prompt=original)
        self.assertEqual(result, "离线测试回答")
        self.assertEqual(len(rag.prompts), 1)
        self.assertIn(DOCUMENT, rag.prompts[0])
        self.assertIn(original, rag.prompts[0])
        self.assertEqual(rag.params[0].mode, "local")

    async def test_context_query_keeps_retrieval_limits(self) -> None:
        engine, rag = self.make_engine()
        await engine.query_with_context(
            "合成问题", mode="global", system_prompt="安全说明",
            top_k=7, chunk_top_k=3,
        )
        self.assertIn(DOCUMENT, rag.prompts[0])
        self.assertEqual(len(rag.prompts), 1)
        self.assertEqual(rag.params[0].mode, "global")
        self.assertEqual(rag.params[0].top_k, 7)
        self.assertEqual(rag.params[0].chunk_top_k, 3)

    async def test_naive_mode_injects_documents_at_both_generation_boundaries(self) -> None:
        for method in ("query", "query_with_context"):
            with self.subTest(method=method):
                engine, rag = self.make_engine()
                original = "安全说明 {unknown}，检索原文 {context_data}"
                await getattr(engine, method)(
                    "合成问题", mode="naive", system_prompt=original
                )
                self.assertEqual(len(rag.prompts), 1)
                self.assertIn("安全说明 {unknown}", rag.prompts[0])
                self.assertEqual(rag.prompts[0].count(DOCUMENT), 1)
                self.assertEqual(rag.params[0].mode, "naive")


class TestLightRAGPromptContract(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if find_spec("lightrag") is None:
            raise unittest.SkipTest("LightRAG runtime dependency unavailable")
        from lightrag import QueryParam, operate

        cls.query_param_type = QueryParam
        cls.operate = operate

    async def test_real_lightrag_formats_documents_without_model_call(self) -> None:
        model = AsyncMock()
        context = SimpleNamespace(
            context=DOCUMENT, raw_data={"chunks": [{"content": DOCUMENT}]}
        )
        original = "保留原文 " + GRAPH_ENTITY + "\n" + MEMORY
        with (
            patch.object(
                self.operate, "_build_query_context",
                AsyncMock(return_value=context),
            ) as retrieve,
            patch.object(
                self.operate, "get_keywords_from_query",
                AsyncMock(return_value=(["topic"], ["entity"])),
            ),
            patch.object(
                self.operate, "get_llm_cache_identity", return_value="offline"
            ),
        ):
            result = await self.operate.kg_query(
                "合成问题", None, None, None, None,
                self.query_param_type(mode="mix", only_need_prompt=True),
                {"role_llm_funcs": {"query": model}},
                system_prompt=prepare_retrieval_prompt(escape_prompt_text(original)),
            )
        retrieve.assert_awaited_once()
        model.assert_not_awaited()
        self.assertIn(DOCUMENT, result.content)
        self.assertIn(GRAPH_ENTITY, result.content)
        self.assertIn(MEMORY, result.content)
        self.assertEqual(result.raw_data, context.raw_data)

    async def test_real_naive_lightrag_formats_its_content_field(self) -> None:
        model = AsyncMock()
        chunks = [{"content": DOCUMENT, "file_path": "offline.md"}]
        referenced = [{"content": DOCUMENT, "reference_id": "1"}]
        raw_data = {"chunks": chunks}
        template = prepare_retrieval_prompt("安全说明 {unknown}", mode="naive")
        with (
            patch.object(
                self.operate, "_get_vector_context", AsyncMock(return_value=chunks)
            ),
            patch.object(
                self.operate, "process_chunks_unified", AsyncMock(return_value=chunks)
            ),
            patch.object(
                self.operate, "generate_reference_list_from_chunks",
                return_value=([{"reference_id": "1", "file_path": "offline.md"}], referenced),
            ),
            patch.object(self.operate, "convert_to_user_format", return_value=raw_data),
            patch.object(
                self.operate, "get_llm_cache_identity", return_value="offline"
            ),
        ):
            result = await self.operate.naive_query(
                "合成问题", None,
                self.query_param_type(mode="naive", only_need_prompt=True),
                {
                    "role_llm_funcs": {"query": model},
                    "tokenizer": SimpleNamespace(encode=lambda text: list(text)),
                },
                system_prompt=template,
            )
        model.assert_not_awaited()
        self.assertIn("DOC_ONLY_78C4", result.content)
        self.assertIn("安全说明 {unknown}", result.content)
        self.assertEqual(result.raw_data["chunks"], chunks)


if __name__ == "__main__":
    unittest.main()
