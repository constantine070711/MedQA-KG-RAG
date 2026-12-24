"use client";

import { useState } from "react";
import { Modal } from "@/components/modal";
import {
  CLAIM_LABELS,
  claimCoverage,
  claimStatus,
  sourceLink,
  validClaims,
  validVerification,
} from "@/lib/claim-display";
import type {
  AgentResponse,
  AnswerEvidenceSource,
  CandidateClaim,
} from "@/lib/types";

function SourceDetails({ source }: { source: AnswerEvidenceSource }) {
  const url = sourceLink(source.metadata.url);
  const invalid = Boolean(source.metadata.url && !url);
  return (
    <div className="mt-3 space-y-2">
      {source.metadata.provenance_method === "attributed_official_excerpt" ? (
        <p className="text-xs">
          Source: {source.metadata.institution || "机构未提供"}。原文可通过出处链接查阅；说明由项目整理，外文译文并非官方译文。引用不代表来源机构认可本产品。已核对出处，未完成医学专业复核。
        </p>
      ) : null}
      <dl className="grid grid-cols-[5rem_minmax(0,1fr)] gap-x-2 text-xs leading-6">
        <dt>资料标题</dt>
        <dd className="break-words">{source.metadata.title || "标题未提供"}</dd>
        <dt>发布机构</dt>
        <dd>{source.metadata.institution || "机构未提供"}</dd>
        <dt>原始版本</dt>
        <dd>{source.metadata.version || "版本未提供"}</dd>
        {source.metadata.usage_conditions ? <><dt>使用条件</dt><dd>{source.metadata.usage_conditions}</dd></> : null}
        <dt>发布日期</dt>
        <dd>{source.metadata.published_at || "日期未提供"}</dd>
        <dt>资料位置</dt>
        <dd className="break-all">
          {source.source_file || "来源文件未提供"}
          {source.location.page != null
            ? " · 页码 " + source.location.page
            : " · 原文页码未提供"}
          {source.location.section ? " · " + source.location.section : ""}
        </dd>
        <dt>专业复核</dt>
        <dd>
          {source.metadata.review_status === "professionally_reviewed"
            ? "有复核记录，需核对具体范围"
            : "尚无专业复核记录"}
        </dd>
      </dl>
      {source.metadata.provenance_method === "exact_full_document_sha256" ? (
        <p className="text-xs text-[var(--ink-soft)]">
          通过返回片段与本地完整文档内容一致恢复文件关联，不代表医学出处已核实。
        </p>
      ) : null}
      {source.metadata.provenance_method === "current_curated_relation_section" ? (
        <p className="text-xs text-[var(--ink-soft)]">
          这段原文来自当前图谱关系对应的本地整理文档章节，尚未经过医学专业复核。
        </p>
      ) : null}
      {url &&
      !["broken", "expired"].includes(source.metadata.link_status ?? "") ? (
        <a
          className="inline-flex min-h-11 items-center text-[var(--primary)] underline"
          href={url}
          target="_blank"
          rel="noopener noreferrer"
        >
          打开原始链接（新窗口）
        </a>
      ) : (
        <p className="text-xs">
          {invalid
            ? "来源链接格式无效，无法打开。"
            : source.metadata.link_status === "broken" ||
                source.metadata.link_status === "expired"
              ? "来源链接已标记失效或过期，请核对新版资料。"
              : "原始链接未提供。"}
        </p>
      )}
      {url ? (
        <p className="text-xs text-[var(--ink-soft)]">
          链接可用性与资料时效尚未确认，打开后请核对标题和版本；遇到失效页面请查找发布机构的新版原文。
        </p>
      ) : null}
    </div>
  );
}

function ClaimDetail({
  claim,
  response,
}: {
  claim: CandidateClaim;
  response: AgentResponse;
}) {
  const sources = response.answer_evidence?.sources ?? [];
  return (
    <>
      <p className="text-xs text-[var(--ink-soft)]">对应问题</p>
      <p className="mb-3">{response.question}</p>
      <h3 className="font-semibold">正在核查的回答片段</h3>
      <p className="my-2 rounded-lg bg-[var(--surface-muted)] p-3">
        {claim.text}
      </p>
      <p className="font-semibold">
        {CLAIM_LABELS[claimStatus(claim, sources)]}
      </p>
      <p className="text-xs text-[var(--ink-soft)]">
        机器判断可能出错，原文支持也不代表适合个人诊疗。尚未评估个人适用性。
      </p>
      {claim.unresolved_citations?.length ? (
        <p className="mt-3">
          存在无法定位的引用 {claim.unresolved_citations.join("、")}。
        </p>
      ) : null}
      {!claim.evidence_links?.length ? (
        <p className="mt-4 rounded-lg border border-dashed border-[var(--line-strong)] p-3">
          这段回答尚未关联到具体原文。可在“查看证据”中浏览本轮资料，不能据此认定结论正确或错误。
        </p>
      ) : null}
      {claim.evidence_links?.map((link, index) => {
        const source = sources.find((item) => item.id === link.source_id);
        if (!source)
          return (
            <p key={index} className="mt-3">
              关联资料未返回，暂时无法查看。
            </p>
          );
        const state = validVerification(link.verification, source);
        const quote =
          state !== "unverified" ? link.verification.quote : undefined;
        return (
          <section
            key={index}
            aria-label={"关联资料 " + (index + 1)}
            className="mt-4 rounded-xl border border-[var(--line)] p-3"
          >
            <h3 className="font-semibold">
              资料 {index + 1} · {CLAIM_LABELS[state]}
            </h3>
            <p className="text-xs text-[var(--ink-soft)]">
              {link.basis === "explicit_source_tag"
                ? "由回答中的来源标签关联"
                : "由回答中的数字引用关联"}
              ，关联本身不代表原文支持。
            </p>
            {quote ? (
              <>
                <p className="mt-3 text-xs font-semibold">核验摘录</p>
                <blockquote className="whitespace-pre-wrap break-words border-l-2 border-[var(--primary)] pl-3">
                  {quote.text}
                </blockquote>
                <p className="mt-2 text-xs">
                  机器判断理由 · {link.verification.rationale}
                </p>
              </>
            ) : (
              <p className="mt-3 text-xs">
                尚无通过原文位置校验的机器判断记录。
              </p>
            )}
            <details className="mt-3" open={!quote}>
              <summary>
                查看返回的
                {source.text_kind === "document_excerpt"
                  ? "文档片段"
                  : "资料记录说明"}
              </summary>
              <p className="mt-2 max-h-80 overflow-y-auto whitespace-pre-wrap break-words rounded-lg bg-[var(--surface-muted)] p-3 text-sm leading-7">
                {source.excerpt || "当前为结构化知识记录，没有文档原文。"}
              </p>
              {source.excerpt_truncated ? (
                <p className="text-xs">片段已截取，尚未核验完整上下文。</p>
              ) : null}
            </details>
            <SourceDetails source={source} />
          </section>
        );
      })}
    </>
  );
}

export function ClaimEvidence({ response }: { response: AgentResponse }) {
  const [selected, setSelected] = useState<CandidateClaim | null>(null);
  const claims = validClaims(response);
  const coverage = claimCoverage(response);
  if (!claims.length) return null;
  return (
    <section
      aria-label="逐条回答依据"
      className="mt-4 rounded-xl border border-[var(--line)] p-3"
    >
      <p className="text-sm font-semibold">逐条查看回答依据</p>
      <p className="mt-1 text-xs leading-6 text-[var(--ink-soft)]">
        可逐条查看 {coverage.total} 段回答，机器核对资料关联 {coverage.checked}/
        {coverage.pairs} 项。这是检查数量，不是正确率。
      </p>
      <p className="text-xs leading-6">
        支持 {coverage.counts.supported} · 冲突 {coverage.counts.contradicted} ·
        资料不足 {coverage.counts.insufficient} · 未核验{" "}
        {coverage.counts.unverified}
      </p>
      {response.answer_evidence?.verification_run?.state === "error" ? (
        <p className="text-xs">本次机器核验未完成，原回答仍需核查。</p>
      ) : null}
      {response.answer_evidence?.verification_run?.state === "disabled" ? (
        <p className="text-xs text-[var(--ink-soft)]">本次未启用机器核验。</p>
      ) : null}
      {response.answer_evidence?.extraction.truncated ? (
        <p className="text-xs">
          仅展示前 {coverage.total} 段，候选共{" "}
          {response.answer_evidence.extraction.candidate_count}{" "}
          段，未覆盖整篇回答。
        </p>
      ) : null}
      <details className="mt-2">
        <summary>选择要核查的结论</summary>
        <ol className="mt-2 space-y-2">
          {claims.map((claim, index) => (
            <li key={claim.id}>
              <button
                type="button"
                onClick={() => setSelected(claim)}
                className="w-full rounded-lg bg-[var(--surface-muted)] px-3 py-2 text-left text-sm leading-6 hover:bg-[var(--primary-soft)]"
                aria-label={"查看结论 " + (index + 1) + " 的原文"}
              >
                <span className="block">{claim.text}</span>
                <span className="text-xs text-[var(--ink-soft)]">
                  {
                    CLAIM_LABELS[
                      claimStatus(
                        claim,
                        response.answer_evidence?.sources ?? [],
                      )
                    ]
                  }{" "}
                  · 查看原文
                </span>
              </button>
            </li>
          ))}
        </ol>
      </details>
      {selected ? (
        <Modal title="结论与原文" onClose={() => setSelected(null)}>
          <ClaimDetail claim={selected} response={response} />
        </Modal>
      ) : null}
    </section>
  );
}
