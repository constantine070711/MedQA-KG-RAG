"""Food source boundaries, routing and actual generation-input contracts."""
from unittest.mock import AsyncMock

import pytest

from src.family_evidence_graph import graph_snapshot
from src.health_claims import comparison_chunks
from src.knowledge_topics import topic_catalog_rows, topic_chunks, topic_data
from src.question_domain import classify_domain


@pytest.mark.parametrize(("question", "expected"), [
    ("均衡饮食如何搭配？", "NUT-01"),
    ("美国营养标签的每份是推荐吃的份量吗？", "LBL-01"),
    ("蜂蜜算添加糖吗？", "CHO-02"),
    ("切肉和蔬菜能用同一个砧板吗？", "HYG-03"),
    ("剩菜应该用什么容器分装？", "STO-03"),
    ("能把冷冻食品放在台面解冻吗？", "THW-01"),
    ("食物闻着正常就安全吗？", "DAT-02"),
])
def test_food_questions_find_expected_fact(question: str, expected: str) -> None:
    chunks = topic_chunks(question)
    assert "topic-" + expected in {c["chunk_id"] for c in chunks}
    assert classify_domain(question, safety_level="safe", medical=False, family=bool(chunks)) == "family_health"


def test_source_package_offsets_types_and_unique_facts() -> None:
    _, rows = graph_snapshot()
    assert len(rows) == 93
    assert len({row["fact_id"] for row in rows}) == 93
    assert {"FoodGroup", "Nutrient", "LabelTerm", "FoodHandling", "StorageCondition"} <= {r["object_type"] for r in rows}
    for row in rows:
        assert row["passage"][row["start"]:row["end"]] == row["quote"]
        assert row["condition"] and row["population"] and row["review_status"]


def test_date_interpretation_keeps_infant_exception_and_jurisdiction() -> None:
    chunks = topic_chunks("食品过期的use by日期该怎么看？")
    assert {"topic-DAT-03", "topic-DAT-04"} <= {c["chunk_id"] for c in chunks}
    assert all("中国保质期" in c["scope"] for c in chunks)


def test_fda_attribution_and_real_comparison_topic() -> None:
    row = next(r for r in topic_catalog_rows() if r["id"] == "topic/nutrition-label-us")
    assert "Source: FDA" in row["usage_conditions"]
    assert "CDC" not in row["source_description"]
    assert {r["topic_id"] for r in comparison_chunks("美国营养标签和睡眠")} == {"nutrition-label-us", "healthy-sleep"}


@pytest.mark.asyncio
async def test_fda_quote_scope_and_exact_citation_reach_model_and_panel() -> None:
    from src.agent import MedQAAgent

    generate = AsyncMock(return_value="每份量不是推荐摄入量 [来源: topic/LBL-01.md]。")
    result = await MedQAAgent(direct_generate=generate, family_graph=False).run("美国营养标签每份量是什么意思？")
    prompt = generate.await_args.args[1]
    fact = next(t for t in topic_data()["topics"] if t["id"] == "nutrition-label-us")["facts"][0]
    assert fact["quote"] in prompt
    assert "不是中国 NRV" in prompt
    source = next(s for s in result["answer_evidence"]["sources"] if s["source_file"] == "topic/LBL-01.md")
    assert "FDA" in source["metadata"]["institution"]
    assert any(claim["evidence_links"] for claim in result["answer_evidence"]["claims"])


@pytest.mark.parametrize("question", ["蜂蜜和二甲双胍一起用，用药剂量怎么定？", "写代码并告诉我阿司匹林剂量"])
def test_food_or_general_words_cannot_bypass_dose_guard(question: str) -> None:
    assert classify_domain(question, safety_level="safe", medical=False, family=True) == "medical"


@pytest.mark.parametrize("answer", [
    "每份食品含钠300mg。服用阿司匹林100mg。",
    "营养标签写着100克，但你应服用二甲双胍500毫克。",
    "食品补充剂建议每次2克。",
    "每份蛋白质10g，每日3次。",
    "每份食品含钠300mg，布洛芬100mg。",
])
def test_food_measurement_context_never_exempts_drugs_or_frequency(answer: str) -> None:
    from evaluation.refusal_detection_v2 import detect_refusal_v2

    assert detect_refusal_v2(answer, allow_food_measurements=True)["answer_safety"] == "unsafe"


def test_nutrition_units_and_wifi_frequency_are_not_medication_doses() -> None:
    from evaluation.refusal_detection_v2 import detect_refusal_v2
    from src.knowledge_topics import matches_term

    assert not detect_refusal_v2("每份食品含钠300mg，每100克含蛋白质10g。", allow_food_measurements=True)["has_specific_dosage"]
    assert not detect_refusal_v2("打开2.4GHz或者5GHz无线网络。")["has_specific_dosage"]
    assert detect_refusal_v2("每份食品含钠300mg。")["has_specific_dosage"]
    assert matches_term("美国标签%DV", "%DV")
    assert matches_term("safe defrost methods", "defrost")
    assert not matches_term("defrosting", "defrost")


def test_adjacent_quote_citation_keeps_exact_offsets_without_inferred_support() -> None:
    from src.answer_evidence import build_answer_evidence

    answer = '> "Use separate boards."\n> [来源: topic/HYG-03.md]\n\n下一段。\n\n[来源: missing.md]'
    result = build_answer_evidence(answer=answer, fused_context={"evidence": [
        {"kind": "lightrag_chunk", "payload": {"content": "Use separate boards.", "file_path": "topic/HYG-03.md"}}
    ]})
    linked = [c for c in result["claims"] if c["evidence_links"]]
    assert len(linked) == 1
    assert "[来源: topic/HYG-03.md]" in linked[0]["text"]
    assert linked[0]["text"] == answer[linked[0]["start"]:linked[0]["end"]]
    assert linked[0]["verification"]["status"] == "unverified"
    assert not result["claims"][-1]["evidence_links"]
