# Unified session research contract

Facade: UnifiedSession(g: KnowledgeRiskHistory). start(owner, token, ordinary_text); step(owner, token, session, revision, action, payload). No implicit write. Owner token issued by the existing authorized local Journal. No external calls, no model weights. Input length 1..2000, up to 16 turns; TTL 900s default (bounded 1..3600), capacity 32 default (bounded 1..64). Session cleanup is lazy on subsequent calls, not an active scheduler. Gateway challenge TTL separate. Expired session/pending token cannot authorize writes; no guarantee of physical memory zeroing. Revision matches exactly. View is read-only; cancel releases session challenge and in-memory state. Every call checks owner grant; no network API exposed. Thread mutex is per-process; journal handles generation consistency. No distributed runtime claims.

Response: status, route, session, revision, question (one or null), question_count, actions (API candidates, precondition checked independently), detail (audit and numeric evidence), display (localized title/body/one question, primary max 3 and expandable relevant secondary actions), record_write, resource_ledger_write=false, execution=false, commitment=false, training=false. UI renders only display.question; lower-level detail may contain same engine question for audit. Error before session acceptance has status UNKNOWN and reason; no session context disclosure across owners. Action error after accepted revision updates revision and invalidates earlier outstanding review. Interface not actual native user interface.

| Route | User operation | Required payload |
|---|---|---|
| All | text | text |
| All | choose_route | route: resource, goal, feedback |
| All | view/cancel | {} |
| Resource | resource_draft | {} |
| Resource | resource_confirm | form (PF24 exact scope contract and source hash), action (FORM_ACTION), preferences (null or explicit scale) |
| Resource | date_context | {} (requires confirmed form) |
| Resource | date_trial | action DATED_ACTION, mapping {task:{account,release,deadline}}, dependencies, options; packet and basis reused |
| Goal | goal_compare | scenario (PF25 schema), action (goal25.ACTION) |
| Goal | goal_review | record, prior revision, chosen path IDs; stored compared scenario reused |
| Goal | goal_progress | record |
| Goal | goal_risk | profile (PF26 provenance-bound field declarations), action RISK_ACTION, model (POINT/BOX) |
| Goal | goal_stage | {} (saved record and fresh basis required) |
| Goal | goal_stage_trial | action DATED_ACTION, mapping, options; form and dependencies carried from prior stage |
| Goal | outcome_review | revision, kind add/correct/withdraw, obs_id, prior, report |
| Goal | goal_export | action EXPORT_GOAL |
| Goal | goal_delete_review | plan_digest, report_head |
| Feedback | retro_review | record; explicit authorization in current input required |
| Feedback | retro_records/retro_summary | {} |
| Feedback | retro_life_review | record, prior digest, kind correct/withdraw/delete, change |
| Feedback | retro_export | action EXPORT_ACTION |
| All | confirm | exact review action, current review_hash (binds session, next revision, public review card) |

Only the inherited accept paths mapped by the router are writable, each requiring review, exact action, fresh generation and authenticated owner: plan, outcome report, retro save, retro lifecycle, goal logical deletion (five method families; retro lifecycle has three choices). The facade never exposes these raw methods or authorizes training/ledger changes. Resource totals fallback includes only user-confirmed scope. Conditions, uncertain quantities and future assumptions remain conditional. Source change invalidates prior forms/scenarios; comparison and save path selection are independent. A rejected new risk declaration prevents fallback to unqualified stage. Changes to saved record/plan invalidate stage; leaves prior history unless explicitly reviewed. Different owner or old revision returns UNKNOWN; record writes are committed by underlying generation-checked transaction only.

Native packaging later must authenticate at OS boundary and use an exclusive session/threading ownership interface, bound payload sizes including structured nested inputs, render exact display + review fields, display source evidence on demand, and verify real device runtime, data export, retention and backup/physical delete policy. No library/production migration here.
