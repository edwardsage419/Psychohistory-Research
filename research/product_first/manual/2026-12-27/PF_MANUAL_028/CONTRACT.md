# PF28 interface and safety contract

Extends local PF27 UnifiedSession by subclass, inherited authorization, version/owner-bound review, revision, TTL, cancel and private challenge handling. CoordinationHistory reads authorized Journal plus inherited host. No persisted coordination packets, no new database schema. The goal menu returns only own saved goal IDs, labels and version hashes. No inference engine or external runtime.

## New actions (exact payload keys)

| Route | Action | Payload |
|---|---|---|
| resource | resource_prefill | {} |
| resource | resource_prefill_confirm | packet_hash, patches, action PREFILL_ACTION, preferences |
| goal | goal_menu | {} |
| goal | joint_draft | records (2 or 3 distinct saved record IDs) |
| goal | joint_compare | packet_hash, patches, shared, action joint28.ACTION |
| goal | joint_stage | group (one nonempty feasible record subset) |
| goal | joint_stage_trial | stage_hash, mapping {canonical task ID:{account,release,deadline}}, action joint28.STAGE_ACTION |
| goal | outcome_prefill | goal (selected goal ID in attached saved record) |
| goal | outcome_prefill_review | packet_hash, obs_id, observed_at, value, completed_tasks, effort_record_ids |

Each returned packet carries a hash and relevant source hash/version/record generation. Changes invalidate packets; the gateway independently rebuilds current data before comparison, stage or report review. Outcome approval remains inherited separate confirm with exact review action + review_hash. All other added paths read only. Rejected source/candidate confirmation invalidates prior form or stage when applicable. Session raw content remains ephemeral. API action list lists potential operations; actual preconditions fail closed; compact display offers context-specific actions. A user sees one question at most per response; detailed evidence and raw scoped receipts available on demand. Existing reviews invalidated on newly admitted actions; no automatic commit or stage from comparison. No claim of OS isolation, encryption, physical erase, multi-process/session scaling or native device experience.

### Quantity patches

Resource form proposal contains exact original evidence (literal, turn, offsets, amount, currency) with role tied to successful bounded interpretation, form, missing fields. Patches list exact {field,value}; allowed resource paths are ['capacity',dim], ['mandatory',dim], ['items',id,dim], ['pending_cash_minor'], ['currency'] (cannot relabel explicit source currency; unused numeric fields remain null). dim cash_minor or minutes within present source scope; no added item/relabel or period replacement via patch; use full explicit scope form instead. Quantities integer >=0 or null. Unknown mandatory not zero. No reuse of last_valid_state after a failed input turn. Confirmation express read-only scope intent. Dates and account IDs still mandatory for native trial.

### Cross-plan data

Joint draft binds all current chosen plan versions, active report heads, owner's journal generation, as-of, currency, timezone, exact aligned dates and original turn hash. Record ID COMMON reserved for internal common pool. Per-period capacity/mandatory proposals only when all saved declarations match and are nonnull; matching values do not prove they refer to same money/time. Joint patch fields [period_index,'capacity'|'mandatory','cash_minor'|'minutes']; duplicate fields rejected, missing left null. Shared list is groups (2 or 3 references, each {record,task}), no record repeated within shared group, refs from selected paths. Label, cost, work time, effective earliest/latest and mapped predecessor equality required. No identity inference. All plan task IDs scoped separately. Common envelope may differ from per-plan ceilings, but solver must satisfy both within one assignment. All current stage mapping identified as new, uncommitted tasks by explicit action; no automatic identity matching to arbitrary native preexisting commitments. Native solver retains existing obligations and verifies current fresh basis; current group stage only under declared common/individual assumptions. No cross-currency conversion, real carryover, period alignment guess, cancelled/withdrawn task deduction, probability, preference weighting, actual future funds or automatic path change. A currently attached risk failure or unknown can block trial; other separate risk profiles are not globally composed. Stale revision or report forces draft regeneration, active completed-task report makes relevant group unknown until explicit plan reconciliation.

### Calculation witness and bounded failure

For each subset, active canonical tasks must be placed in legal period intersection including selected path deadline and mapped predecessor order. For common pool and each record r, for every period i and dimension d, mandatory(r,i,d) plus sum of relevant task costs <= cap(r,i,d). One shared task common cost counted once, same cost checked separately against each involved record's local limit. Unknown nonnegative amounts permit lower-bound checking only. Mandatory or forced-window/whole-horizon deficit proves infeasible even if unrelated inputs unknown. A search cutoff or missing quantity with relaxed witness returns UNKNOWN with no certified witness. Disjoint plans returned as inclusion-maximal feasible subsets, no automatic selection or ranking. No commitment, reserve, settlement, release or payment operation. Stage only if group has fully declared joint coarse witness; date/account/time witness from inherited current snapshot distinct. Budget/payment verification under real data still required.

### Independent validation needs

Private frozen 20 tasks each in three product scenes, matched useful coverage and hard constraints, actual user/OS runtime. Include shared obligations with conflicting reports, temporal revision, task completion/reconciliation, existing native commitment identity, multi-session concurrency, and unknown currency/risk scopes. A full workflow that takes more user actions to prefill than manual entry may still fail user value even if numerical correctness passes. Record newly entered numeric/identity fields and total operations, necessary question judgments separately, compare matched baseline including all failures and time. No independent or real user sample claimed; all actual probes synthetic.
