"""Author development scenarios for natural-language shared time planning."""
from collections import Counter
from datetime import date
from itertools import product

from psychohistory.decision_evidence import EvidenceLedger, confirm_claim, draft_claims, withdraw_claims
from psychohistory.decision_resource_language import draft_resource_claims, evaluate_resource_language


TODAY = date(2026, 11, 29)
METADATA = {"channel": "user_self_report", "source_identity": "current_user", "version": "0.11.0"}


def view(ledger):
    trace = ledger.trace()
    groups = {key: group["status"] for group in trace["groups"] for key in group["active_claim_ids"]}
    return [
        {"id": entry["claim_id"], **entry["claim"], "source_revision": entry.get("source_revision"),
         "status": groups.get(entry["claim_id"]) if entry["status"] == "USER_CONFIRMED" and groups.get(entry["claim_id"]) != "CONFIRMED" else entry["status"]}
        for entry in trace["entries"]
    ]


def ingest(ledger, text, revision, *, approve=True):
    previous = len(ledger.entries)
    drafts = draft_resource_claims(text, metadata=METADATA, prior_claims=view(ledger))
    ledger = draft_claims(ledger, drafts, source_revision=revision)
    if approve:
        for entry in ledger.entries[previous:]:
            ledger = confirm_claim(ledger, entry.claim_id)
    return ledger


def test_longitudinal_family_study_and_commute_capacity():
    ledger = EvidenceLedger()
    for rev, turn in enumerate((
        "我每周有12小时可支配时间。",
        "岗甲通勤每周占用6小时。",
        "每周给家人留4小时。",
        "学习计划每周需要3小时。",
        "岗甲通勤、家人和学习计划一起安排。",
    ), 1):
        ledger = ingest(ledger, turn, rev)
    review = evaluate_resource_language(view(ledger), as_of=TODAY)
    [result] = review["results"]
    assert (result["status"], result["margin_minutes"]) == ("INFEASIBLE", ["-60", "-60"])
    assert {item["source_revision"] for item in result["dependencies"]} == {1, 2, 3, 4, 5}
    assert result["calculation"]["method"] == "c028_interval_feasibility@1.0.0"

    pending = ingest(ledger, "学习计划的占用改为2小时。", 6, approve=False)
    assert evaluate_resource_language(view(pending), as_of=TODAY)["results"][0]["status"] == "UNKNOWN"
    ledger = confirm_claim(pending, pending.entries[-1].claim_id, mode="correct", supersedes=ledger.entries[3].claim_id)
    [recomputed] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert (recomputed["status"], recomputed["margin_minutes"]) == ("FITS_TIME_BUDGET", ["0", "0"])
    assert {item["source_revision"] for item in recomputed["dependencies"]} == {1, 2, 3, 5, 6}

    withdrawn = withdraw_claims(ledger, [ledger.entries[2].claim_id], revision=7)
    [unresolved] = evaluate_resource_language(view(withdrawn), as_of=TODAY)["results"]
    assert unresolved["status"] == "UNKNOWN"
    assert unresolved["missing_plans"] == ["家人"]


def test_exact_dated_capacity_uses_native_schedule_and_unknown_divisibility():
    ledger = ingest(EvidenceLedger(), "2026-12-05可用3小时；展览布置在2026-12-05占用2小时可分段；课程在2026-12-05需要70分钟。", 1)
    ledger = ingest(ledger, "展览布置和课程一起做。", 2)
    [result] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert result["status"] == "INFEASIBLE"
    assert result["calculation"]["native"]["time"]["reason"] == "SHARED_CAPACITY_SHORTFALL"

    ledger = ingest(EvidenceLedger(), "2026-12-05可用4小时；展览布置在2026-12-05占用2小时可分段；课程在2026-12-05需要70分钟。", 1)
    ledger = ingest(ledger, "展览布置和课程一起做。", 2)
    [result] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert result["status"] == "UNKNOWN"
    assert result["calculation"]["native"]["time"]["reason"] == "TASK_DIVISIBILITY_UNSUPPORTED"


def test_intervals_and_explicit_conjunction_never_assume_feasibility():
    ledger = ingest(EvidenceLedger(), "我每周可用6小时；运动每周需要一到三小时；备考每周占用4小时。", 1)
    assert evaluate_resource_language(view(ledger), as_of=TODAY)["results"] == []
    ledger = ingest(ledger, "运动和备考同时做。", 2)
    [result] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert (result["status"], result["margin_minutes"]) == ("POSSIBLE", ["-60", "60"])


def test_mixed_scopes_and_reported_fragments_are_ineligible():
    for text in (
        "同事说，我每周可用8小时。",
        "我每周可用8小时，但这取决于排班。",
        "如果下周有空，我每周可用8小时。",
        "2026-02-30可用8小时。",
        "我每周可用8小时？",
        "我每周可用一小时零一分钟，但只在假期。",
        "课程或训练一起做。",
    ):
        assert draft_resource_claims(text, metadata=METADATA) == [], text

    ledger = ingest(EvidenceLedger(), "我每周可用6小时；运动每周需要2小时；备考在2026-12-03占用4小时。", 1)
    ledger = ingest(ledger, "运动和备考同时做。", 2)
    [result] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert result["status"] == "UNKNOWN"
    assert not result.get("margin_minutes")


def test_release_conversation_carries_salary_change_and_shared_time_in_the_same_session():
    from psychohistory.decision_conversation import ConversationHub
    from psychohistory.decision_conversation_api import Correction

    hub = ConversationHub()

    def follow(view, text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    def review(view):
        pending = [claim for claim in view["claims"] if claim["status"] == "PROVISIONAL"]
        return hub.confirm(
            view["session_id"], view["revision"], session_instance=view["session_instance"],
            claim_ids=[claim["id"] for claim in pending], option_ids=[option["id"] for option in view["options"]],
            corrections=[Correction(claim_id=claim["id"], supersedes=claim["prior_ids"][0])
                         for claim in pending if claim["kind"] == "revision" and claim["prior_ids"]],
            accept_context=True,
        )

    def career_gate(view):
        return {option["label"]: option["status"] for option in view["analysis"]["feasibility"]}

    state = review(hub.start(
        "我在比较岗位甲和岗位乙。税后月收入最少10000元。岗位甲：税后每月工资12000元。岗位乙：税后每月工资9000元。",
        release=True,
    ))
    assert career_gate(state) == {"岗位甲": "ACCEPT", "岗位乙": "REJECT"}
    state = review(follow(state, "岗位甲的税后月薪改为9500元。"))
    assert career_gate(state) == {"岗位甲": "REJECT", "岗位乙": "REJECT"}
    for turn in (
        "我每周有12小时可支配时间。",
        "岗位甲通勤每周占用6小时。",
        "每周给家人留4小时。",
        "学习计划每周需要3小时。",
        "岗位甲通勤、家人和学习计划一起安排。",
    ):
        state = review(follow(state, turn))
    assert career_gate(state) == {"岗位甲": "REJECT", "岗位乙": "REJECT"}
    assert not any(claim["field"] in {"hours_max", "hours_min", "hours"} for claim in state["claims"])
    [resource] = state["semantic"]["shared_time"]["results"]
    assert (resource["status"], resource["margin_minutes"]) == ("INFEASIBLE", ["-60", "-60"])

    disputed = follow(state, "学习计划的占用改为2小时。")
    assert not disputed["analysis"]
    [pending] = disputed["semantic"]["shared_time"]["results"]
    assert pending["status"] == "UNKNOWN"
    state = review(disputed)
    [resource] = state["semantic"]["shared_time"]["results"]
    assert (resource["status"], resource["margin_minutes"]) == ("FITS_TIME_BUDGET", ["0", "0"])
    assert career_gate(state) == {"岗位甲": "REJECT", "岗位乙": "REJECT"}


def test_resolved_week_keeps_its_identity_after_dated_evidence_appears():
    ledger = ingest(EvidenceLedger(), "我每周可用6小时；急救课每周需要2小时；志愿服务每周占用3小时。", 1)
    ledger = ingest(ledger, "急救课与志愿服务同时安排。", 2)
    ledgers = withdraw_claims(ledger, [ledger.entries[0].claim_id], revision=3)
    ledgers = ingest(ledgers, "2026-12-07可用6小时；急救课在2026-12-07需要2小时；志愿服务在2026-12-07需要3小时。", 4)
    [result] = evaluate_resource_language(view(ledgers), as_of=TODAY)["results"]
    assert result["status"] == "UNKNOWN"
    assert result["window"] == "week"


def test_later_explicit_scope_resolves_an_open_coexecution_question():
    ledger = ingest(EvidenceLedger(), "油画课与游泳一起安排。", 1)
    [unbound] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert unbound["window"] is None
    ledger = ingest(ledger, "每周可用5小时；油画课每周需要2小时；游泳每周占用1小时。", 2)
    ledger = ingest(ledger, "每周油画课与游泳一起安排。", 3)
    [result] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert result["window"] == "week"
    assert result["margin_minutes"] == ["120", "120"]


def test_capacity_ceiling_bounds_possible_available_time():
    ledger = ingest(EvidenceLedger(), "我每周最多能腾出5小时。甲每周需要3小时。乙每周需要1小时。甲和乙一起安排。", 1)
    [result] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert (result["status"], result["margin_minutes"]) == ("POSSIBLE", ["-240", "60"])


def test_past_date_creates_no_current_schedule_and_zero_load_is_valid():
    ledger = ingest(EvidenceLedger(), "2026-11-20可用1小时；甲在2026-11-20需要2小时；乙在2026-11-20需要1小时。甲和乙一起安排。", 1)
    [past] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert past["status"] == "UNKNOWN"
    assert past["reason"] == "PAST_WINDOW"
    assert "calculation" not in past
    ledger = ingest(EvidenceLedger(), "2026-12-10可用0分钟；运动在2026-12-10需要0小时；学习在2026-12-10需要0分钟。运动和学习一起安排。", 1)
    [zero] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
    assert (zero["status"], zero["margin_minutes"]) == ("FEASIBLE", ["0", "0"])
    assert zero["calculation"]["native"]["time"]["schedule"] == []


def compare_shared_time_baselines():
    """Small author grid across expression families, use scopes and demand combinations."""
    families = (
        ("我每周可用{}小时", "备考每周需要{}小时", "运动每周占用{}小时", "备考与运动同时做", False),
        ("每星期时间上限为{}小时", "施工每星期用{}小时", "备料每星期占{}小时", "施工和备料一起安排", True),
        ("本人每周能拿出{}小时", "每周为家人预留{}小时", "器乐每周要用{}小时", "一起安排家人和器乐", False),
    )
    demands = ((1, 1, 1), (2, 1, 3), (4, 0, 2), (2, 3, 5))
    expectations = {frozenset({True}): "FITS_TIME_BUDGET", frozenset({False}): "INFEASIBLE",
                    frozenset({False, True}): "POSSIBLE"}
    results = Counter()
    for (available, first, second, joint, ceiling), cap, (a, low, high) in product(families, (3, 4, 6, 7), demands):
        turns = (available.format(cap), first.format(a), second.format(low if low == high else f"{low}到{high}"), joint)
        ledger = EvidenceLedger()
        for revision, turn in enumerate(turns, 1):
            ledger = ingest(ledger, turn, revision)
        [screen] = evaluate_resource_language(view(ledger), as_of=TODAY)["results"]
        outcomes = {a + b <= c for b, c in product(range(low, high + 1), range(0 if ceiling else cap, cap + 1))}
        assert screen["status"] == expectations[frozenset(outcomes)], turns
        uncertain_or_failing = False in outcomes
        results[screen["status"]] += 1
        results["isolated_overclaims"] += uncertain_or_failing and a <= cap and high <= cap
        results["midpoint_overclaims"] += uncertain_or_failing and 2 * a + low + high <= 2 * cap
    return dict(results)


def test_shared_time_competitors_on_the_same_author_grid():
    assert compare_shared_time_baselines() == {
        "FITS_TIME_BUDGET": 18, "POSSIBLE": 21, "INFEASIBLE": 9,
        "isolated_overclaims": 21, "midpoint_overclaims": 15,
    }
