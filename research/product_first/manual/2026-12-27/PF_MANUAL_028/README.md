# PF_MANUAL_028 | Multi-plan coordination and evidence-bound input reuse

Date 2026-12-27. Public synthetic research candidate. NOT_ADMITTED. New cost 0. No production code edit, training, deployments or changes to other research trajectories.

## Product problem and achieved scope

PF27 connected three product scenes but did not coordinate distinct saved goals against one resource pool, and typed structured inputs often repeated facts. PF28 adds three connected capabilities in the same local session: current resource prefill derived from the current exact-language state, joint coordination of two or three explicitly selected saved goal records, and outcome prefill of the saved goal identity/metric/unit/revision while leaving actual values unknown. The user explicitly confirms proposed fields and scope; inherited journal permissions remain. Existing selected plans remain immutable until separate approved revision; comparison never selects a plan, reserves or releases resources.

### Cross-plan resource algorithm

Each selected saved record contributes the chosen path(s), task requirements, individual declared period caps and mandatory obligations, dates, dependencies, plan/version hash and report head. One explicitly confirmed common cash/time pool is shared across records. Equal declarations are only prefill candidates, never automatically a common pool; differing/missing declarations remain null. The solver searches for a **single joint assignment** meeting both the common pool and each record's own ceiling; checking each plan separately plus checking the merged pool independently would not prove this. Existing per-plan mandatory amounts are not added into the common pool; the common scope must explicitly represent all common obligations. No assumed period carryover.

By default, same-named tasks remain distinct. The caller can explicitly identify a shared task group; labels, numeric requirements, effective period windows and canonical predecessor sets must match. This conservative design may reject legitimate sharing with different requirements until reconciled. Each confirmed shared task consumes common resources once while its cost is still checked against each participating owner's ceiling. Two or three records, all nonempty subsets (3 or 7), up to 9 joint tasks, 8 aligned period buckets, at most 50,000 assignment nodes per comparison row. Unresolved limits are evaluated via nonnegative lower bounds; a known infeasible bound remains infeasible; relaxed feasible results with missing values and bounded-search cutoff remain UNKNOWN. Certificates include forced-period and whole-horizon known minimum gaps, without adding shared or overlapping deficits.

Concrete saved fixture: A and B independently fit. In the second period the joint common pool requires at least CNY 100 more and 60 more minutes than declared. Increasing cash alone still does not establish feasibility. Confirmation of a changed common cash and time envelope produces a joint conditional witness. The current bucket then goes through the existing native dated resource solver and fresh account/calendar basis; two current tasks (remaining tasks outside the current bucket excluded) can be scheduled without mutating the ledger. An explicit new-uncommitted-task action is required. A and C share two tasks only after explicit identity confirmation; common costs count once. With all three records, seven group rows are evaluated. Active completed-task reports require plan reconciliation before certifying a new joint path. Current study does not deduce completed tasks from effort or subtract previously completed tasks automatically.

Risk boundary: point comparison uses saved declared period assumptions, not composed independent interval risk profiles. A known attached record risk of infeasibility, unresolved risk or invalid risk declaration in the same session cannot be bypassed by using the joint stage route. A separate session/other record with unsaved risk analysis is outside this guard; joint result never promises whole-path feasibility under risk or actual calendar.

### Evidence-bound input reuse

For successful current PF23 plan states, construct PF24 form candidates from exact source spans. Missing mandatory/item/capacity values stay null instead of assumed zero. Pending cash is only a candidate field and never counted; one explicit amount can be carried forward only within the same currency scope. Failed or ambiguous later turn does not reuse an old state as current. Source-bound hash and explicit confirmation + quantity patches prevent silent stale or changed input. Corrections require current packet; unknown values can yield partial results. Goal outcome prefill uses actual saved record identity and metric/unit/revision, leaves actual result null, checks generation/plan/report head before review, and requires explicit review acceptance. No forecast or achievement inferred.

## Actual tests

| Evidence class | Observed |
|---|---|
| Prior 60 public cases source-bound prefill availability/deferral contract | 60/60 (25 resource candidates, other 35 unavailable, including feedback and ambiguous cases) |
| Added source/ownership/resource/dependency/permission/risk/lifecycle checks | 39/39 |
| Scripted complete/segment journeys | 7/7 |
| Finite author-created exhaustive group checks | 1,458/1,458, 486 input configurations, 3,159 enumerated assignments |
| Expected group statuses | 344 feasible under declared caps, 382 infeasible, 732 unknown; 0 mismatches |
| PF27 regression original facade | 60/60 direct, 12/12 structured, 4/4 journeys, 34/34 checks |
| Same PF27 regression with PF28 subclasses | same 110/110 checks, not independent evidence |
| Prior remote artifacts | 18/18 exact bytes |

The finite oracle independently enumerates all placements for each small group fixture and checks the actual reported feasible witness by forced placement. Same author designed fixtures and implementation; it is **separate arithmetic** rather than external or private holdout validation.

### User interaction observations

| Scripted path or segment | Operations | Questions displayed | Fresh numeric/observation fields | Reused numeric/identity fields |
|---|---:|---:|---:|---:|
| Cash prefill | 3 | 2 | 0 | 5 |
| Cash/time prefill | 3 | 1 | 2 | 4 |
| Resource prefill to native schedule | 5 | 1 | 0 | 6 |
| Joint conflict from initial goal entry | 5 | 3 | 0 | 8 |
| Revised joint current stage segment | 3 | 0 | 2 | 8 |
| Confirm shared tasks | 4 | 3 | 0 | 8 |
| Goal outcome report | 7 | 3 | 3 | 3 |

Nominal successful path/action segment counts exclude deliberately injected errors, boundary tests and fixture initialization; some traces are segments (joint compare to date stage, explicit identity case). Fresh numeric/observation fields count only quantities or reported observations, not mapping, selected records/tasks, action, date-window entries and identifier fields; reused values are visible candidates/identity fields, not automatically authoritative facts. For example, cash prefill reuses available, mandatory, two costs and pending-refund candidate; native schedule still needs explicit mapping and dates. Outcome report explicitly enters observed-at, value and completed tasks; metric, unit and revision/identity carried from record. Common period cap/mandatory proposals include eight fields that require confirmation of shared scope, so not eight newly measured data facts. No matched real-user burden/time comparison; optional prefill adds actions compared with simple direct read-only response. Existing PF27 direct availability remains 34/60, no claim of improved autonomous language coverage. Large initial long-term scenario construction still requires structured input. No independent evaluation, actual device performance or longitudinal user effect.

## Reproduction

As in prior manuals, restore sibling PF14 through PF27 and original host baseline. From parent source pf28/env.sh, python pf28/probe28.py, python pf28/oracle28.py. Existing host runs actual temporary authorized synthetic SQLite journal; no external dependencies or tools added. Full results gzip/base64 through unpack_results.py. prior27_run.txt and inherited_facade_run.txt show fresh regression. Only new research branch directory. No write to main, V or other trajectory. Repo receipt checked current main/CG11/latest PR/five tracks/E/archival prior sources. No new track head other than manual progression.

## Next directions, bounded

Prioritize a cross-period personal resource reconciliation loop for task completion, changed commitments and forecast vs report; currently completed tasks block rather than update the plan. Explore provenance-backed initial goal scenario draft from plain language and existing records, then author-independent evaluation of real end-to-end workload/competition. Assess candidate engineering task only when data supports complete product path and the owner expressly authorizes it. Keep widening across product, semantic/decision math/knowledge and independent assessment rather than perfecting one solver corner. Existing scientific admission NOT_ADMITTED and CG11 remains PARTIAL, no new Codex authorization.
