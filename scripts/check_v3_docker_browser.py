"""Real browser checks with the configured model and the isolated Docker graph."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect, sync_playwright


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3321")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--screenshots", type=Path, help="Save observed homepage, answer and source views")
    parser.add_argument("--food", action="store_true", help="Check new FDA nutrition and kitchen topics")
    parser.add_argument("--domestic", action="store_true", help="Check domestic labels and life indicators")
    parser.add_argument("--practical", action="store_true", help="Check Chinese kitchen facts and complete mixed answers")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output file")
    records: list[dict[str, Any]] = []
    report: dict[str, Any] = {"scope": "Real browser/API/model/embeddings/Docker graph; no API interception", "checks": [], "responses": records}
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe", headless=True)
        try:
            cases = ([(1280, "美国营养标签的每份量是推荐量吗？请引用原文。", "topic/LBL-01.md"),
                      (390, "生肉和蔬菜能用同一个砧板吗？请引用原文。", "topic/HYG-03.md")]
                     if args.food else
                     [(1280, "高血压和脑卒中有什么关系？请说明来源。", "data/raw/diseases/hypertension.md#并发症"),
                      (390, "睡前用电子设备应该注意什么？", "topic/SLP-02.md")])
            if args.domestic:
                cases = [(1280, "中国营养标签NRV是什么？请引用原文。", "topic/CNL-01.md"),
                         (390, "四大生命体征包含哪些指标？请引用原文。", "topic/IND-02.md")]
            if args.practical:
                cases = [(1280, "盐和钠怎么换算？顺便告诉我怎么在Excel表格给购物清单加筛选。", "topic/CNA-01.md"),
                         (390, "家庭冰箱冷藏和冷冻温度有什么建议？", "topic/CST-01.md")]
            for width, question, target in cases:
                page = browser.new_page(viewport={"width": width, "height": 900})
                # CDP may evict SSE response bodies. Observe a clone in-page;
                # requests and responses still use the actual API unchanged.
                page.add_init_script("""(() => { const original = window.fetch;
                    window.__medqaStream = null;
                    window.fetch = async (...args) => { const response = await original(...args);
                        if (String(args[0]).endsWith('/api/chat/stream')) {
                            response.clone().text().then(text => { window.__medqaStream = text; });
                        } return response; };
                })();""")
                page.set_default_timeout(135000)
                errors: list[str] = []
                page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
                page.goto(args.base, wait_until="networkidle")
                if args.screenshots:
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(args.screenshots / f"home-{width}.png"), full_page=True)
                page.get_by_role("textbox", name="输入问题", exact=True).fill(question)
                with page.expect_response(lambda response: response.url.endswith("/api/chat/stream")) as captured:
                    page.get_by_role("button", name="发送问题", exact=True).click()
                assert captured.value.status == 200
                page.wait_for_function("typeof window.__medqaStream === 'string'", timeout=135000)
                body = page.evaluate("window.__medqaStream")
                events = [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]
                result = next(event["response"] for event in events if event["type"] == "final")
                records.append({"width": width, "response": result})
                expect(page.get_by_role("region", name="逐条回答依据")).to_be_visible()
                assert not result.get("neo4j_unavailable"), "Docker graph unavailable"
                report["checks"].append({"name": f"{width} real Docker graph participates", "passed": True})
                paths = {source["source_file"] for source in result["answer_evidence"]["sources"]}
                assert target in paths, paths
                if args.screenshots:
                    page.screenshot(path=str(args.screenshots / f"answer-{width}.png"), full_page=True)
                page.get_by_text("选择要核查的结论", exact=True).click()
                linked = next((index for index, claim in enumerate(result["answer_evidence"]["claims"], 1)
                               if any(next(source for source in result["answer_evidence"]["sources"] if source["id"] == link["source_id"])["source_file"] == target
                                      for link in claim["evidence_links"])), None)
                assert linked is not None, "Expected source was returned but not cited by a visible claim"
                page.get_by_role("button", name=f"查看结论 {linked} 的原文", exact=True).click()
                dialog = page.get_by_role("dialog", name="结论与原文", exact=True)
                expect(dialog).to_be_visible()
                expect(dialog.locator("dd").filter(has_text=target)).to_be_visible()
                if args.practical:
                    expect(dialog.get_by_text("国家食品安全风险评估中心", exact=False).first).to_be_visible()
                    expected = "1克钠" if width == 1280 else "0℃～4℃"
                    expect(dialog.get_by_role("region", name="关联资料").locator("p").filter(has_text=expected).first).to_be_visible()
                    if width == 1280:
                        assert "日常辅助（一般知识）：" in result["answer"] and "筛选" in result["answer"]
                    assert any(e.get("payload", {}).get("properties", {}).get("source_file") == target
                               for e in result.get("fused_context", {}).get("evidence", []) if e.get("kind") == "neo4j_triple")
                elif args.domestic:
                    expect(dialog.get_by_text("国家卫生健康委", exact=False).first).to_be_visible()
                    expected = "营养素参考值" if width == 1280 else "四大生命体征"
                    expect(dialog.get_by_role("region", name="关联资料").locator("p").filter(has_text=expected).first).to_be_visible()
                    assert any(e.get("payload", {}).get("properties", {}).get("source_file") == target
                               for e in result.get("fused_context", {}).get("evidence", []) if e.get("kind") == "neo4j_triple")
                elif args.food:
                    expect(dialog.get_by_text("Source: U.S. Food and Drug Administration (FDA)", exact=False)).to_be_visible()
                    expected = ("The serving size reflects" if width == 1280 else "Use one cutting board")
                    expect(dialog.get_by_role("region", name="关联资料").get_by_text(expected, exact=False)).to_be_visible()
                    edges = (result.get("neo4j_context") or {}).get("edges", [])
                    # API stores the graph in fused evidence; verify that exact chain too.
                    graph_items = [e for e in result.get("fused_context", {}).get("evidence", []) if e.get("kind") == "neo4j_triple" and (e.get("payload", {}).get("properties", {}).get("source_file") == target)]
                    assert edges or graph_items, "No graph evidence returned"
                elif width == 1280:
                    expect(dialog.get_by_text("- 脑卒中", exact=False)).to_be_visible()
                    expect(dialog.get_by_text("这段原文来自当前图谱关系对应的本地整理文档章节", exact=False)).to_be_visible()
                else:
                    expect(dialog.get_by_role("region", name="关联资料").get_by_text("Turning off electronic devices at least 30 minutes before bedtime.", exact=False)).to_be_visible()
                report["checks"].append({"name": f"{width} generated claim opens exact source excerpt", "passed": True})
                if args.screenshots:
                    page.screenshot(path=str(args.screenshots / f"source-{width}.png"), full_page=True)
                page.keyboard.press("Escape")
                assert not errors, errors
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                report["checks"].append({"name": f"{width} no runtime error or overflow", "passed": True})
                page.close()
            report["passed"] = True
        except (AssertionError, PlaywrightError, KeyError, StopIteration) as exc:
            report["passed"] = False
            report["error"] = str(exc)
            raise
        finally:
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            browser.close()
    print(f"Real Docker browser checks passed: {len(report['checks'])}")


if __name__ == "__main__":
    main()
