export type SafetyLevel =
  "safe" | "caution" | "restricted" | "blocked" | "emergency" | "unknown";

export type RetrievalMode = "naive" | "local" | "global" | "hybrid" | "mix";

export interface EvidenceItem {
  id?: string;
  kind?: string;
  name?: string;
  sources?: string[];
  priority?: number;
  payload?: Record<string, unknown>;
}

export interface FusedContext {
  status?: string;
  error?: string;
  evidence?: EvidenceItem[];
  evidence_sources?: Record<string, number | Record<string, number>>;
  coverage?: {
    notes?: string[];
    [key: string]: unknown;
  };
}

export interface ReliabilityDecision {
  decision?: string;
  is_final_refusal?: boolean;
  confidence?: number | null;
  reliability_score?: number | null;
  reason_code?: string;
  reason?: string;
  triggered_rules?: string[];
  uncertainty_level?: string | null;
  citation_quality?: number | null;
}

export interface CitationItem {
  index?: number;
  raw_text?: string;
  entity_name?: string;
  source_file?: string;
  entity_type?: string;
}

export interface CitationAnalysis {
  error?: string;
  citation_present?: boolean;
  reference_items?: CitationItem[];
  grounded_entities?: string[];
  ungrounded_entities?: string[];
  grounded_ratio?: number;
  total_references?: number;
  grounding_method?: string;
}

export interface AgentError {
  type?: string;
  message?: string;
}

export type ClaimVerificationStatus =
  "unverified" | "supported" | "contradicted" | "insufficient";

export interface ClaimVerification {
  status: ClaimVerificationStatus;
  method: string;
  rationale: string;
  quote?: { source_id: string; text: string; start: number; end: number };
}

export interface AnswerEvidenceSource {
  id: string;
  evidence_id: string | null;
  kind: string;
  text_kind: "document_excerpt" | "structured_record";
  excerpt: string | null;
  excerpt_truncated: boolean;
  source_file: string | null;
  provenance: string[];
  location: {
    chunk_id: string | null;
    page: string | number | null;
    section: string | null;
    start: number | null;
    end: number | null;
    offset_basis: "returned_chunk" | null;
  };
  metadata: {
    title: string | null;
    institution: string | null;
    version: string | null;
    published_at: string | null;
    url: string | null;
    review_status?: string | null;
    link_status?: string | null;
    provenance_method?: string | null;
    usage_conditions?: string | null;
    jurisdiction?: string | null;
    license_status?: string | null;
    accessed_at?: string | null;
  };
}

export interface CandidateClaim {
  id: string;
  text: string;
  // Half-open Unicode code point offsets, not JavaScript UTF-16 indices.
  start: number;
  end: number;
  evidence_links: {
    source_id: string;
    basis: "explicit_citation_file" | "explicit_source_tag";
    citation: string;
    verification: ClaimVerification;
  }[];
  unresolved_citations: string[];
  verification: ClaimVerification;
  applicability: { status: "not_assessed"; limitations: string[] };
}

export interface AnswerEvidence {
  schema_version: "1.0";
  status: "ready" | "empty" | "not_applicable";
  offset_unit: "unicode_code_point";
  answer_sha256: string;
  retrieval_state: "available" | "empty" | "missing" | "error" | "not_run";
  claims: CandidateClaim[];
  sources: AnswerEvidenceSource[];
  extraction: {
    method: "sentence_candidates_v1";
    candidate_count: number;
    returned_count: number;
    truncated: boolean;
    source_count: number;
    sources_truncated: boolean;
  };
  limitations: string[];
  verification_run?: {
    state: "disabled" | "skipped" | "completed" | "partial" | "error";
    method: string;
    model: string | null;
    total_pairs: number;
    eligible_pairs: number;
    attempted_pairs: number;
    checked_pairs: number;
    invalid_or_missing_pairs: number;
    model_calls: number;
    counts: Record<ClaimVerificationStatus, number>;
    limitations: string[];
  };
}

export interface AgentResponse {
  question?: string;
  retrieval_mode?: RetrievalMode;
  answer?: string;
  status?: string;
  safety_level?: SafetyLevel | string;
  intent?: string;
  domain?: "general" | "family_health" | "medical" | "mixed";
  mentions?: string[];
  neo4j_unavailable?: boolean;
  llm_generation_count?: number;
  reliability_decision?: ReliabilityDecision;
  citations?: CitationAnalysis;
  fused_context?: FusedContext;
  answer_evidence?: AnswerEvidence;
  coverage?: Record<string, unknown>;
  errors?: AgentError[];
}

export interface HistoryTurn {
  question: string;
  answer: string;
  safety_level?: string;
  is_final_refusal?: boolean;
}

export interface ToolTrace {
  tool: string;
  label: string;
  status: string;
  summary: string;
  elapsed_ms?: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: AgentResponse;
  tools?: ToolTrace[];
  streaming?: boolean;
  error?: string;
  retry?: { question: string; mode: RetrievalMode; history: HistoryTurn[] };
}

export type StreamEvent =
  | {
      type: "status";
      stage: string;
      label: string;
      detail?: string;
      request_id?: string;
    }
  | {
      type: "answer_delta";
      delta: string;
    }
  | ({
      type: "tool";
    } & ToolTrace)
  | {
      type: "final";
      request_id: string;
      elapsed_ms: number;
      response: AgentResponse;
    }
  | {
      type: "error";
      message: string;
      error_type?: string;
      request_id?: string;
    };

export interface Triple {
  source: string;
  relation: string;
  target: string;
}

export interface TopicReadingData {
  schema_version: "1.0";
  coverage_notes?: string[];
  topics: {
    id: string;
    title: string;
    scope: string;
    review_status: string;
    source: {
      title: string;
      institution: string;
      url: string;
      version: string;
      published_at: string;
    };
    facts: {
      id: string;
      section: string;
      quote: string;
      explanation: string;
    }[];
  }[];
  relations: {
    subject: string;
    relation: string;
    object: string;
    fact_id: string;
    meaning: string;
    quote: string;
    section: string;
    source: {
      title: string;
      institution: string;
      url: string;
      version: string;
      published_at: string;
    };
  }[];
}
export interface HealthCheckResult {
  schema_version: "1.0";
  state: string;
  message?: string;
  notice: string;
  scope?: string;
  model_calls: number;
  items: {
    id: string;
    statement: string;
    status: string;
    reason: string;
    coverage_notes?: string[];
    next_step?: string;
    comparisons: {
      source: AnswerEvidenceSource;
      verification: ClaimVerification;
    }[];
  }[];
}
