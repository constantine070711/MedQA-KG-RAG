import { validVerification } from "./claim-display.ts";
import type { HealthCheckResult } from "./types.ts";

// Literal splitting is a draft only; users must confirm boundaries and conditions.
export function splitStatements(text: string): string[] {
  return text
    .split(/(?<=[。！？!?；;])|\r?\n/u)
    .map((s) => s.trim())
    .filter(Boolean);
}

export const HEALTH_LABELS: Record<string, string> = {
  supported: "机器判断原文支持",
  contradicted: "机器提示存在冲突",
  insufficient: "当前原文不足以支持",
  unverified: "尚未核验",
  no_material: "当前专题无匹配资料",
  outside_scope: "需要专业人员确认",
};

export function checkedHealthResult(
  value: HealthCheckResult,
): HealthCheckResult {
  return {
    ...value,
    items: value.items.map((item) => {
      const comparisons = item.comparisons.map((comparison) => ({
        ...comparison,
        verification: {
          ...comparison.verification,
          status: validVerification(comparison.verification, comparison.source),
        },
      }));
      const states = comparisons.map(
        (comparison) => comparison.verification.status,
      );
      const status = ["no_material", "outside_scope"].includes(item.status)
        ? item.status
        : states.includes("contradicted")
          ? "contradicted"
          : states.length && !states.includes("unverified")
            ? states.includes("supported")
              ? "supported"
              : "insufficient"
            : "unverified";
      return { ...item, comparisons, status };
    }),
  };
}
