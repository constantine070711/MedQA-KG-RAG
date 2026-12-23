"use client";

import { useEffect, useState } from "react";
import { API_BASE } from "@/lib/api";
import { sourceLink } from "@/lib/claim-display";
import { Modal } from "@/components/modal";

interface Source {
  id: string;
  title: string;
  institution: string | null;
  version: string | null;
  published_at: string | null;
  url: string | null;
  curated_updated_at: string | null;
  usage_conditions: string | null;
  applicability: string;
  review_status: string;
}

export function SourceCatalog({ onClose }: { onClose: () => void }) {
  const [data, setData] = useState<{
    sources: Source[];
    limitations: string[];
  } | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/sources`, { signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((value) => {
        if (!Array.isArray(value.sources) || !Array.isArray(value.limitations))
          throw Error();
        setData(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, []);
  return (
    <Modal title="资料来源清单" onClose={onClose}>
      <p>
        这里列出当前发布目录的整理文档与官方出处专题。它们用于一般知识学习，不能替代诊疗；Source:
        CDC，原文可在 CDC.gov 免费查阅，引用不代表 CDC、HHS
        或美国政府认可本产品。
      </p>
      {error ? (
        <p role="alert" className="mt-3">
          来源清单暂时无法加载，请稍后重新打开。回答中的资料仍可单独查看。
        </p>
      ) : !data ? (
        <p role="status">正在读取来源清单…</p>
      ) : (
        <>
          <p className="mt-3 font-semibold">
            共 {data.sources.length} 条资料来源记录
          </p>
          {data.limitations.map((text) => (
            <p key={text} className="text-xs leading-6 text-[var(--ink-soft)]">
              {text}
            </p>
          ))}
          <div className="mt-4 space-y-3">
            {data.sources.map((source) => (
              <details
                key={source.id}
                className="rounded-lg border border-[var(--line)] p-3"
              >
                <summary>{source.title} · 尚无专业复核记录</summary>
                <dl className="mt-2 space-y-1 text-xs leading-6">
                  <div>
                    <dt className="inline">发布机构 · </dt>
                    <dd className="inline">{source.institution || "未提供"}</dd>
                  </div>
                  <div>
                    <dt className="inline">原始版本 / 日期 · </dt>
                    <dd className="inline">
                      {source.version || "版本未提供"} /{" "}
                      {source.published_at || "日期未提供"}
                    </dd>
                  </div>
                  <div>
                    <dt className="inline">本地整理日期 · </dt>
                    <dd className="inline">
                      {source.curated_updated_at || "未提供"}
                      （不代表原文发布日期）
                    </dd>
                  </div>
                  <div>
                    <dt className="inline">使用条件声明 · </dt>
                    <dd className="inline">
                      {source.usage_conditions || "未提供"}，尚待复核
                    </dd>
                  </div>
                  <div>
                    <dt className="inline">适用范围 · </dt>
                    <dd className="inline">{source.applicability}</dd>
                  </div>
                </dl>
                {sourceLink(source.url) ? (
                  <a
                    className="inline-flex min-h-11 items-center text-[var(--primary)] underline"
                    href={sourceLink(source.url)!}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    原始链接（可用性未确认）
                  </a>
                ) : (
                  <p className="text-xs">原始链接未提供或格式无效。</p>
                )}
              </details>
            ))}
          </div>
        </>
      )}
    </Modal>
  );
}
