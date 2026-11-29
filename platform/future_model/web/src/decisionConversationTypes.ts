import type { Analysis, DecisionState } from './decisionTypes';
import type { PartialAnalysis, RevisionReceipt, SessionRevision } from './conversationProtocol';

export type Claim = {
  id: string;
  kind: string;
  evidence_kind: string;
  field: string;
  subject: string;
  value: string;
  unit: string;
  source: string;
  operator?: '<' | '<=' | '>' | '>=';
  confirmed_at?: string | null;
  status: string;
  prior_ids: string[];
  supersedes: string | null;
};

export type ConversationOption = { id: string; label: string; status: 'PROVISIONAL' | 'CONFIRMED' };
export type ConversationSummary = {
  conclusion: string;
  differences: string[];
  unknowns: string[];
  question: string | null;
  warning: string | null;
  focus: string | null;
};
export type HistoricalRule = {
  claim_id: string;
  status: string;
  applicability: string;
  keys: { option_id: string; period: string; metric: 'budget'; unit: 'CNY' }[];
  thresholds: [string, string];
};
export type ConversationView = SessionRevision & {
  cancel_nonce?: string;
  dialogue: { role: 'user' | 'assistant'; text: string }[];
  summary: ConversationSummary;
  claims: Claim[];
  historical_rules?: HistoricalRule[];
  options: ConversationOption[];
  analysis: Analysis | null;
  partial_analysis?: PartialAnalysis | null;
  state: DecisionState;
  phase: 'CLARIFY' | 'ANALYZED';
  local_model_status: string;
  result: RevisionReceipt & { cutoff: string; receipt_sha256: string };
  knowledge: {
    methods: { method: string; title?: string; requirements?: { id: string; description: string }[] }[];
    search: { hits: { card: { title: string; path: string; version: string; applicability_boundary: string | null }; snippet: string }[] };
  } | null;
  resources: {
    state: unknown;
    result: {
      cash: { status: string; balance?: string; currency?: string };
      options: Record<string, { status: string; cash: { margin?: string }; time: { reason?: string } }>;
    };
    reused: boolean;
  } | null;
  semantic: { blocking_obligations: { id: string; source: string }[] };
  selected_option_id: string | null;
  selected_plan: { option_id: string; trigger: string } | null;
  changes: string[];
};
export type ConversationStatus = {
  local_model: { status: string; enabled: boolean };
  purpose_consent: Record<string, { available: boolean; authorized: boolean }>;
};
