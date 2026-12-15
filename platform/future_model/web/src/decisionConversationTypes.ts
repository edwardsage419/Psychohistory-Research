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
  scope_confirmation_available?: boolean;
  scope_rebind_claim_id?: string;
  metadata?: {
    revision_binding?: { prior_claim_id: string; income_basis: string | null };
    scope_narrowing?: { candidate_id: string; prior_claim_id: string; excluded: string; origin_status?: 'PROVISIONAL' | 'USER_CONFIRMED' };
  };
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
type KnowledgeCard = { title: string; path: string; version: string; applicability_boundary: string | null };
type ObservationSource = { candidate_id: string; source_revision: number; value: string; source: string };
type TardinessConfirmation = {
  candidate_id: string;
  source_revision: number;
  month: string;
  mode: 'BICYCLE' | 'BUS' | 'SUBWAY' | 'WALK' | 'CAR';
  value: string;
  source: string;
  prior: { id: string; value: string; source: string } | null;
  prior_source?: ObservationSource;
};
type OutletConfirmation = {
  location: string;
  availability: 'FREE' | 'TOTAL';
  prior_source: ObservationSource;
  source: ObservationSource;
};
type RouteConfirmation = {
  operation: 'confirm_destination_bound' | 'confirm_route_scope_revision';
  candidate_id: string;
  source_revision: number;
  destination: string;
  time_scope: string;
  scope: string;
  value: string;
  source: string;
  prior: { id: string; value: string; source: string } | null;
  prior_source?: ObservationSource;
};
type OptionReplacementReview = {
  prior_id: string;
  prior_status?: 'PROVISIONAL';
  candidate_id?: string;
  source_revision: number;
  authority: 'NONE';
  old: { source: string };
  new: { id: string; source: string };
};
type ObligationSofteningReview = {
  source_revision: number;
  authority: 'NONE';
  prior: { revision: number; id: string; source: string };
  target: { id: string; source: string };
};
export type ConditionalCancellationReview = {
  authority: 'NONE';
  source_revision: number;
  prior: { revision: number; anchor: { id: string; source: string } };
  predicate: { anchor: { id: string; source: string }; status: 'UNKNOWN' };
  consequence: { anchor: { id: string; source: string } };
};
export type DatedCancellationResult = {
  authority: 'NONE';
  authority_generation: number;
  session_id: string;
  session_instance: string;
  revision: number;
  source: ConditionalCancellationReview;
  occurrence_date: string;
  as_of: string;
  calendar_basis: 'UTC';
  status: 'UNKNOWN' | 'APPLIES' | 'DOES_NOT_APPLY';
  reason: 'VERIFY_WEEKDAY' | 'OCCURRENCE_EXPIRED' | 'VERIFY_CURRENT_OVERTIME' | 'CONFLICTING_OVERTIME' | 'DATED_OVERTIME';
};
type CountedWindowCandidate = {
  anchor: { id: string; source: string };
  reading: 'UNANCHORED_WINDOW' | 'REJECTED_BOUND';
  authority: 'NONE';
};
type WeeklyLimitDisposition = {
  prior: { source: string };
  kind: 'EXAMPLE' | 'REJECTED';
  authority: 'NONE';
};
type WeeklyLimitWithdrawal = {
  prior: { claim_id: string; source: string };
  authority: 'NONE';
};
type JointCurrencyReview = {
  prior: { id: string; revision: number; anchor: { source: string } };
  source_revision: number;
  currency_anchor: { id: string; source: string };
  authority: 'NONE';
};
export type RouteMeasurementTarget = {
  bound_claim_id: string;
  destination: string;
  time_scope: '' | '工作日' | '周末';
  value: string;
  options: { id: string; label: string; record: { id: string; lower: string; upper: string; source: string } | null }[];
};
export type ConversationView = SessionRevision & {
  tracked_schedule?: { status: string };
  cancel_nonce?: string;
  temporary_analysis_withdrawn?: true;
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
    methods: {
      method: string; title?: string; source_status?: string;
      discovery?: { goal: { source: string } };
      requirements?: { id: string; description: string }[];
      reference_cards?: KnowledgeCard[];
    }[];
    search: { hits: { card: KnowledgeCard; snippet: string }[] };
  } | null;
  resources: {
    state: unknown;
    result: {
      cash: { status: string; balance?: string; currency?: string };
      options: Record<string, { status: string; cash: { margin?: string }; time: { reason?: string } }>;
    };
    reused: boolean;
  } | null;
  semantic: {
    trial?: { answer: string | number; fields: (string | number)[][]; proof?: { gap?: number[]; unit?: string }; reason?: string };
    decision_query?: {
      semantic_ir?: { frame?: { currency: string; money_scale?: number; period?: string } };
      local?: Record<string, string>;
      totals?: number[]; limits?: number[]; deficit?: number[];
      derivations?: { atom?: string[] }[];
      explanations?: string[];
      scenario?: { depth: number; ancestor_joint?: string[] };
      preferences?: { option: string }[];
      candidates?: { checks: { '@joint'?: { total: string[] | null; required_increase?: string; metric: string; unit: string }[] } }[];
      status: 'UNKNOWN' | 'NEEDS_CONFIRMATION' | 'INVARIANT' | 'PARTIAL' | 'WITHDRAWN';
      period?: string;
      binding_sha256?: string;
      outcomes?: Record<string, string>;
      schedule?: {
        reason: 'FEASIBLE' | 'CASH_SHORTFALL' | 'TIME_OR_DEPENDENCY';
        minimum_budget_minor: number | null;
        witness: { task: string; mode: string; first_day: number; last_day: number }[] | null;
      };
      readback?: {
        query: string;
        candidate_count: number;
        limits: string[];
        conditions?: string[];
        candidates: { lineage: string[]; inputs: {
          option: string; metric: string; source: string; value?: { lower: string; upper: string; unit: string };
        }[] }[];
      };
    };
    turns?: {
      option_replacement_review?: OptionReplacementReview;
      option_replacement_review_expired?: boolean;
      option_replacement?: { prior_option_id: string; replacement_option_id: string };
      obligation_softening_review?: ObligationSofteningReview;
      softened_obligation?: { preference_claim_id: string };
      conditional_cancellation_review?: ConditionalCancellationReview;
      counted_window_candidates?: CountedWindowCandidate[];
      weekly_limit_disposition?: WeeklyLimitDisposition;
      weekly_limit_withdrawal_review?: WeeklyLimitWithdrawal;
      scope_deactivation_review?: { authority: 'NONE'; prior: { id: string; source: string; revision: number } };
      joint_currency_review?: JointCurrencyReview;
      joint_currency_confirmation?: { claim_id: string; confirmed_revision: number };
      alternative_parses?: {
        key: string;
        candidates: {
          source: string; span: { start: number }; kind: string;
          reading?: string; parts?: Record<string, { source: string }>;
          scopes?: { kind: string; source: string; span: { start: number } }[];
        }[];
      }[];
    }[];
    pending_route_confirmations?: RouteConfirmation[];
    route_measurement_targets?: RouteMeasurementTarget[];
    pending_tardiness_confirmations?: TardinessConfirmation[];
    pending_outlet_confirmations?: OutletConfirmation[];
    pending_proposal_replacements?: { replacement_claim_id: string; prior_claim_id: string; available: boolean }[];
    competing_revisions?: { claim_id: string; possible_claim_ids: string[] }[];
    pending_budget_scope_candidates?: { id: string; source: string; source_revision: number }[];
    blocking_obligations: { id: string; source: string }[];
    condition_evaluations?: {
      guard_id: string; target_id: string; source_revision: number;
      guard_source: string; target_source: string; guard_status: string; status: string;
    }[];
    shared_time?: {
      results: { plans: string[]; window: string | null; status: string;
        margin_minutes?: [string, string]; question?: string | null }[];
    } | null;
  };
  selected_option_id: string | null;
  selected_plan: { option_id: string; trigger: string } | null;
  changes: string[];
};
export type ConversationStatus = {
  local_model: { status: string; enabled: boolean };
  purpose_consent: Record<string, { available: boolean; authorized: boolean }>;
};
