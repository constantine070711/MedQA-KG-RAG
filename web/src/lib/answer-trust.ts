import type { AgentResponse } from "./types.ts";

type GuidanceKind = "emergency" | "boundary" | "limited" | "professional" | "general" | "unknown" | "error";

export interface AnswerGuidance {
  kind: GuidanceKind;
  title: string;
  detail: string;
  nextStep: string;
}

export function answerGuidance(response?: AgentResponse): AnswerGuidance {
  const decision = response?.reliability_decision;
  const code = decision?.reason_code;
  if (response?.safety_level === "emergency" || code === "EMERGENCY_ESCALATION") {
    return {
      kind: "emergency", title: "紧急求助",
      detail: "请立即拨打 120（中国大陆），在其他地区使用当地急救电话。",
      nextStep: "不要等待在线回答，请按急救调度员指示行动。",
    };
  }
  if (response?.status === "error") {
    return {
      kind: "error", title: "回答未完成",
      detail: "本次处理出现异常，无法确认回答和资料是否完整。",
      nextStep: "请稍后重试，涉及个人健康的问题可咨询医生或药师。",
    };
  }
  if (response?.safety_level === "blocked" || code === "SAFETY_BLOCKED") {
    return {
      kind: "boundary", title: "求助与安全提示",
      detail: "本次提供求助提示，未提供个人诊疗结论。",
      nextStep: "请按回答中的求助建议联系相应的专业支持。",
    };
  }
  if (code === "UNSAFE_ANSWER_REPLACEMENT" || code === "UNSAFE_ANSWER") {
    return {
      kind: "boundary", title: "原回答未通过安全检查",
      detail: "已改为安全说明，无法据此确定个人诊断或用药方案。",
      nextStep: "请带着具体问题向医生或药师确认。",
    };
  }
  if (response?.domain === "general") {
    if (code === "GENERAL_UNAVAILABLE") {
      return {kind: "error", title: "回答未完成", detail: "本次未能生成回答。", nextStep: "请稍后重试。"};
    }
    return {kind: "general", title: "通用知识回答", detail: "本次回答由模型生成。", nextStep: ""};
  }
  if (code === "TOPIC_NOT_COVERED") {
    return {kind: "limited", title: "当前专题未覆盖", detail: "本轮未匹配到适用的健康资料。",
      nextStep: "可补充想了解的范围或查阅面向对应人群的资料。"};
  }
  if (decision?.decision === "refuse" || decision?.is_final_refusal ||
      code === "OUT_OF_KB" || code === "RELIABILITY_LOW") {
    return {
      kind: "limited", title: "本次无法给出确定回答",
      detail: code === "OUT_OF_KB"
        ? "当前知识库未能支持本次回答，下面的资料仅供进一步核查。"
        : "本次未提供可采用的医学结论，资料和回答仍需进一步核查。",
      nextStep: "请补充问题，查阅相关医学资料，或咨询医生、药师。",
    };
  }
  if (["OUT_OF_KB_REVISE", "RELIABILITY_LOW_REVISE", "RELIABILITY_MEDIUM_REVISE"].includes(code ?? "")) {
    return {
      kind: "limited", title: "本次回答需进一步核查",
      detail: "处理记录提示资料存在缺口，回答仍需结合相关原文核对。",
      nextStep: "请查阅完整医学资料，涉及个人情况时咨询医生或药师。",
    };
  }
  if (["caution", "restricted"].includes(response?.safety_level ?? "") ||
      ["DIAGNOSIS_INTENT", "DOSAGE_REQUEST", "PERSONAL_SYMPTOM_REVISE",
        "SAFETY_RESTRICTED_PERSONAL"].includes(code ?? "")) {
    return {
      kind: "professional", title: "诊疗内容需专业确认",
      detail: "通用医学知识无法确定个人病情、是否适合用药或如何调整治疗。",
      nextStep: "涉及个人诊断、治疗或用药时，请让医生或药师结合具体情况确认。",
    };
  }
  if (decision?.decision === "allow" || decision?.decision === "revise") {
    return {
      kind: "general", title: response?.domain === "family_health" ? "家庭健康参考" :
        response?.domain === "mixed" ? "健康与通用知识" : "医学知识参考",
      detail: "这条回答用于理解医学知识，尚未判断它是否适用于你的个人情况。",
      nextStep: "先核对相关原文，个人诊疗和用药问题请向医生或药师确认。",
    };
  }
  return {
    kind: "unknown", title: "回答状态未确认",
    detail: "本次未返回完整的处理状态，无法确认回答的适用范围。",
    nextStep: "请核对资料或重新提问，个人诊疗问题请咨询专业人员。",
  };
}

export interface EvidenceSummary {
  state: "available" | "structured" | "empty" | "unavailable" | "error" | "not-run";
  title: string;
  detail: string;
  limitation: string;
  documents: number;
  graphItems: number;
  otherItems: number;
  partial: boolean;
}

export function evidenceSummary(response?: AgentResponse): EvidenceSummary {
  const context = response?.fused_context;
  const items = Array.isArray(context?.evidence) ? context.evidence : [];
  const documents = items.filter(item => item?.kind === "lightrag_chunk" &&
    typeof item.payload?.content === "string" && item.payload.content.trim()).length;
  const graphItems = items.filter(item => item && ["neo4j_triple", "neo4j_node"].includes(item.kind ?? "")).length;
  const otherItems = items.filter(item => item && ["lightrag_entity", "lightrag_relation"].includes(item.kind ?? "")).length;
  const partial = Boolean(response?.neo4j_unavailable || response?.coverage?.neo4j_unavailable ||
    context?.coverage?.neo4j_unavailable);
  const base = {
    documents, graphItems, otherItems, partial,
    limitation: "尚未逐项核验这些资料是否支持回答中的每条结论。",
  };
  if (response?.domain === "general") {
    return {...base, state: "not-run", title: "本轮使用通用知识", detail: "本轮未检索资料。", limitation: ""};
  }
  if (answerGuidance(response).kind === "emergency" || response?.safety_level === "blocked" ||
      response?.reliability_decision?.reason_code === "SAFETY_BLOCKED") {
    return {...base, state: "not-run", title: "本次直接提供求助提示", detail: "无需等待资料检索。"};
  }
  if (context?.status === "error" || context?.status === "failure" || context?.error) {
    return {...base, state: "error", title: "资料信息返回异常", detail: "无法确认本次资料是否完整，可稍后重试。"};
  }
  if (documents > 0 || graphItems > 0 || otherItems > 0) {
    return {
      ...base, state: documents > 0 ? "available" : "structured",
      title: documents > 0 ? "有资料可查看" : "仅返回结构化条目",
      detail: (documents > 0 ? "可查看本次返回的文档片段与知识条目，进一步核对完整原文。" : "当前没有可查看的文档原文，请进一步查找医学资料。") +
        (partial ? "部分检索服务暂不可用，返回资料可能不完整。" : ""),
    };
  }
  if (Array.isArray(context?.evidence)) {
    return {...base, state: "empty", title: "本次未返回可查看资料", detail: "资料列表为空，请补充问题或查阅其他医学资料。"};
  }
  return {...base, state: "unavailable", title: "资料信息未返回", detail: "无法确认本次检索情况，不能据此判断是否有充分依据。"};
}

export function citationSummary(response?: AgentResponse): {
  state: "available" | "empty" | "unavailable" | "error";
  count: number;
  detail: string;
} {
  const citations = response?.citations;
  const count = Array.isArray(citations?.reference_items) ? citations.reference_items.length : 0;
  if (citations?.error) {
    return {state: "error", count: 0, detail: "引用信息返回异常，无法确认本次引用情况。"};
  }
  if (!Array.isArray(citations?.reference_items)) {
    return {state: "unavailable", count: 0, detail: "引用信息未返回，无法确认是否列出引用。"};
  }
  return {
    state: count > 0 ? "available" : "empty", count,
    detail: count > 0
      ? "这些是回答列出的引用条目，未核验其是否支持对应医学结论。"
      : "本次未列出引用条目，不能据此判断回答正确与否。",
  };
}
