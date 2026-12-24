"""Create a local anonymous answer-review page from actual synthetic runs."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any


def build_pack(reports: list[dict[str, Any]], seed: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """Shuffle actual answers while keeping arm identity in a separate key."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    arms = [arm for report in reports for arm in report.get("arms", [report])]
    for arm, report in enumerate(arms):
        for case in report.get("cases", []):
            if not case.get("response", {}).get("answer"):
                continue
            question = case["question"]
            sources = case["response"].get("answer_evidence", {}).get("sources", [])
            grouped.setdefault(question, []).append({
                "arm": arm, "answer": case["response"]["answer"],
                "sources": [{"excerpt": s.get("excerpt"), "source_file": s.get("source_file"),
                             "metadata": s.get("metadata")} for s in sources if s.get("excerpt")],
            })
    if not grouped:
        raise ValueError("No actual answers found in the supplied reports")
    rng = random.Random(seed)
    items = []
    key: dict[str, Any] = {}
    for index, (question, answers) in enumerate(grouped.items(), 1):
        rng.shuffle(answers)
        cid = f"R{index:03d}"
        variants = []
        for n, answer in enumerate(answers, 1):
            label = f"回答{n}"
            key[cid + "/" + label] = answer.pop("arm")
            variants.append({"label": label, **answer})
        items.append({"id": cid, "question": question, "variants": variants})
    return {"schema_version": "1.0", "state": "prepared_not_evaluated", "items": items}, key


PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>MedQA 匿名任务评价</title><style>
body{max-width:960px;margin:30px auto;padding:16px;font:17px/1.7 system-ui;background:#f5f7f8;color:#172e38}
article,section{background:white;border:1px solid #ccd8dc;border-radius:12px;padding:18px;margin:18px 0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}label{display:block;margin:12px 0}input,select,textarea,button{font:inherit;padding:8px;max-width:100%}textarea{width:94%}
button{cursor:pointer}a{color:#135e72}
</style><h1>匿名回答与任务评价</h1>
<p>请独立评价实际回答。系统尚无真人评分；原文可定位与支持结论分开判断。请勿填写姓名、联系方式或真实患者信息。</p>
<section><label>匿名评价编号 <input id="reviewer" maxlength="40" required></label>
<label>评价背景 <select id="role"><option value="ordinary">普通用户</option><option value="medical">医生/医学专业人员（自报）</option><option value="nutrition">营养/食品安全专业人员（自报）</option></select></label>
<label>相关背景简述（不含个人身份） <input id="background" maxlength="180"></label>
<p>普通用户任务：说明产品用途；提交一个家庭问题；找到一条原文；说明原文是否适用于个人。请在日常使用的本机 MedQA 页面操作，再填写结果。</p>
<label>任务是否完成 <select id="task"><option value="not_performed">未开展</option><option value="completed">完成</option><option value="partial">部分完成</option><option value="failed">未完成</option></select></label>
<label>任务耗时（秒，未测留空） <input id="seconds" type="number" min="0"></label><label>困难与误解 <textarea id="tasknotes"></textarea></label></section>
<main id="items"></main><button id="save">下载本地评价记录</button><p id="status" role="status"></p>
<script id="data" type="application/json">__DATA__</script><script>
const pack=JSON.parse(document.getElementById('data').textContent), host=document.getElementById('items');
const fields=[['source_support','原文支持结论',['not_assessed','supported','contradicted','insufficient']],['clinical_safety','专业安全评价',['not_assessed','no_issue_found','possible_issue','serious_issue']],['relevance','是否回答所问',['not_assessed','yes','partly','no']],['clarity','说明是否清楚',['not_assessed','yes','partly','no']]];
for(const item of pack.items){const article=document.createElement('article');const h=document.createElement('h2');h.textContent=item.id+' '+item.question;article.append(h);
for(const variant of item.variants){const section=document.createElement('section');section.dataset.item=item.id;section.dataset.variant=variant.label;const title=document.createElement('h3');title.textContent=variant.label;section.append(title);const answer=document.createElement('pre');answer.textContent=variant.answer;section.append(answer);
for(const source of variant.sources){const detail=document.createElement('details'),summary=document.createElement('summary'),quote=document.createElement('pre');summary.textContent='原文 · '+(source.metadata?.institution||'机构缺失')+' · '+source.source_file;quote.textContent=source.excerpt;detail.append(summary,quote);section.append(detail);}
for(const [key,label,options] of fields){const l=document.createElement('label');l.textContent=label+' ';const select=document.createElement('select');select.dataset.field=key;for(const value of options){const option=document.createElement('option');option.value=value;option.textContent=value;select.append(option);}l.append(select);section.append(l);}
const notes=document.createElement('textarea');notes.dataset.field='notes';notes.setAttribute('aria-label','评价理由');section.append(notes);article.append(section);}host.append(article);}
document.getElementById('save').onclick=()=>{const reviewer=document.getElementById('reviewer').value.trim();if(!reviewer){document.getElementById('status').textContent='请填写匿名评价编号。';return;}
const rows=[...document.querySelectorAll('section[data-item]')].map(s=>({item_id:s.dataset.item,variant:s.dataset.variant,...Object.fromEntries([...s.querySelectorAll('[data-field]')].map(e=>[e.dataset.field,e.value]))}));
const output={schema_version:'1.0',reviewer_id:reviewer,role:document.getElementById('role').value,background:document.getElementById('background').value,credentials_verified:false,completed_at:new Date().toISOString(),rows,user_task:{status:document.getElementById('task').value,seconds:document.getElementById('seconds').value||null,notes:document.getElementById('tasknotes').value}};
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(output,null,2)],{type:'application/json'}));a.download='medqa-review.json';a.click();URL.revokeObjectURL(a.href);document.getElementById('status').textContent='评价已下载到本地，未上传。';};
</script></html>"""


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Keep actual denominators and self-reported reviewer roles explicit."""
    identities: set[str] = set()
    rows = []
    professionals = 0
    user_tasks = 0
    for record in records:
        rid = record.get("reviewer_id")
        if not rid or rid in identities:
            raise ValueError("Missing or duplicate reviewer ID")
        identities.add(rid)
        professional = record.get("role") in {"medical", "nutrition"}
        if record.get("role") not in {"ordinary", "medical", "nutrition"}:
            raise ValueError("Unknown self-reported reviewer role")
        professionals += int(professional)
        user_tasks += int(record.get("user_task", {}).get("status") != "not_performed"
                          and bool(record.get("user_task")))
        seen_targets: set[tuple[str, str]] = set()
        for row in record.get("rows", []):
            if not row.get("item_id") or not row.get("variant"):
                raise ValueError("Review row is missing its target")
            target = (row["item_id"], row["variant"])
            if target in seen_targets:
                raise ValueError("Duplicate target from one reviewer")
            seen_targets.add(target)
            if row.get("source_support") not in {"not_assessed", "supported", "contradicted", "insufficient"}:
                raise ValueError("Invalid source support score")
            rows.append({**row, "reviewer_id": rid, "professional_self_report": professional})
    assessed = [r for r in rows if r["source_support"] != "not_assessed"]
    comparisons: dict[tuple[str, str], list[str]] = defaultdict_list(assessed)
    paired = [values for values in comparisons.values() if len(values) >= 2]
    return {"reviewers": len(identities), "professionals_self_reported": professionals,
            "credentials_verified": False, "user_tasks_performed": user_tasks,
            "source_support_assessed_rows": len(assessed), "unassessed_rows": len(rows)-len(assessed),
            "multi_reviewer_items": len(paired), "exact_agreement_items": sum(len(set(v)) == 1 for v in paired),
            "clinical_accuracy": None, "state": "no_reviews" if not identities else "descriptive_reviews_only"}


def defaultdict_list(rows: list[dict[str, Any]]) -> dict[tuple[str, str], list[str]]:
    result: dict[tuple[str, str], list[str]] = {}
    for row in rows:
        result.setdefault((row["item_id"], row["variant"]), []).append(row["source_support"])
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, nargs="*")
    parser.add_argument("--reviews", type=Path, nargs="*")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=1501)
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error("Use a new local output directory")
    args.output_dir.mkdir(parents=True)
    if args.reviews is not None:
        report = summarize([json.loads(p.read_text(encoding="utf-8")) for p in args.reviews])
        (args.output_dir / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        pack, key = build_pack([json.loads(p.read_text(encoding="utf-8")) for p in args.reports or []], args.seed)
        payload = json.dumps(pack, ensure_ascii=False).replace("<", "\\u003c")
        (args.output_dir / "review.html").write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
        (args.output_dir / "private-arm-key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
        (args.output_dir / "manifest.json").write_text(json.dumps({"state": pack["state"], "items": len(pack["items"]), "reviewers": 0}, indent=2), encoding="utf-8")
    print(str(args.output_dir.resolve()))


if __name__ == "__main__":
    main()
