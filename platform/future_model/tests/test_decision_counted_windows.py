import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_counted_windows import counted_window_candidates


KEY = "counted_window_candidates"
DISPOSITION = "weekly_limit_disposition"
CONFIRMED_REVIEW = "weekly_limit_withdrawal_review"
HOURS = "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。"


def start(hub, text):
    return invoke(hub, "start", {"question": text}, release=True)


def turn(hub, view, text):
    identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
    return invoke(hub, "turn", {**identity, "text": text}, release=True)


def semantic(view):
    return view["semantic"]["turns"][-1]


def test_counted_window_uses_exact_original_amount_and_period_anchors():
    text = "我想学会操作。四周最多十小时，想学得越多越好。"
    view = start(ConversationHub(), text)
    [candidate] = semantic(view)[KEY]
    assert counted_window_candidates(text, semantic(view)) == [candidate]
    assert (candidate["period"], candidate["unit"], candidate["value"], candidate["operator"]) == ("4weeks", "hour", "10", "<=")
    assert candidate["calendar_anchor"] is None and candidate["authority"] == "NONE"
    assert candidate["reading"] == "UNANCHORED_WINDOW"
    for key in ("period_anchor", "value_anchor", "unit_anchor", "operator_anchor"):
        anchor = candidate[key]
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    [value] = [item for item in semantic(view)["candidates"] if item["kind"] == "quantity" and item["value"] == "10"]
    assert value["period"] == "4weeks" and view["analysis"] is None
    assert value["period_scope"] == {
        "kind": "UNANCHORED_WINDOW", "cycle": "week", "count": 4, "direction": None,
        "anchor": candidate["period_anchor"], "reading": "UNANCHORED_WINDOW", "calendar_anchor": None,
        "authority": "NONE",
    }
    [frame] = [item for item in semantic(view)["frames"] if item["id"] == candidate["anchor"]["id"]]
    amount = frame["quantity_expression"]
    assert (amount["lower"], amount["unit"], amount["period"], amount["authority"]) == ("600", "minute", "4weeks", "NONE")
    assert amount["period_scope"] == value["period_scope"]
    assert [item["source"] for item in frame["quantities"] if item.get("scope_component")] == ["四"]


def test_rejected_prior_count_stays_distinct_from_the_new_prohibition():
    hub = ConversationHub()
    first = start(hub, "A夜班更多，B白班更多。只要夜班我就不去。")
    text = "A一年最多一次也不行，我说的是一次都不能有。"
    reviewed = turn(hub, first, text)
    [candidate] = semantic(reviewed)[KEY]
    assert (candidate["reading"], candidate["subject"], candidate["value"], candidate["period"]) == (
        "REJECTED_BOUND", "A", "1", "year",
    )
    assert candidate["authority"] == "NONE" and reviewed["analysis"] is None
    quantities = [item for item in semantic(reviewed)["candidates"]
                  if item["kind"] == "quantity" and item["unit"] == "count"]
    rejected, current = quantities
    assert rejected["span"] == candidate["value_anchor"]["span"]
    assert rejected["period"] == "year" and rejected["period_scope"]["reading"] == "REJECTED_BOUND"
    assert current["period"] is None and "period_scope" not in current
    assert not any(item["value"] == "1" and item["field"] == "night_shift" for item in reviewed["claims"])


@pytest.mark.parametrize("text", [
    "四周最多十小时？", "四周最多十小时\u3000\t？", "同事说，四周最多十小时。", "如果工作忙，四周最多十小时。",
    "‘四周最多十小时’。", "四周最多十小时。这个只是举例。", "四周最多十小时或者两周最多五小时。",
    "四周最多一万。", "四周最多一点五次。", "未来四周最多十小时。", "四周最多十小时，按团队口径。",
    "举个例子。四周最多十小时。", "同事刚说了一个上限。四周最多十小时。", "四周最多十小时。这个只用于草案。",
    "12月最多十小时。", "四月最多十小时。", "三日最多十小时。", "从十二月一日起。四周最多十小时。",
    "四周最多十小时。这四周从十二月一日开始。", "这是同事的口径。四周最多十小时。",
    "四周最多十小时。这个限制是同事说的。", "这只是一个假设。四周最多十小时。", "下面只是举个例子。四周最多十小时。",
    "如果顺利的话。四周最多十小时。", "四周最多十小时。或两周最多五小时。",
])
def test_explicit_and_qualified_readings_do_not_add_a_bare_window_candidate(text):
    assert KEY not in semantic(start(ConversationHub(), text))


@pytest.mark.parametrize("source", [
    "四周内最多十小时也不行", "四周内最多十小时", "一周最多十小时也不行", "两周内至少十小时也不合适",
    "本周内最多十小时", "一周最多十小时",
    "本自然周内最多十小时", "下个自然周内最多十小时", "每周最多十小时不行", "每周最多十小时都不行",
    "每周最多十小时也不能接受",
])
def test_finite_and_rejected_windows_cannot_enter_weekly_math(source):
    hub = ConversationHub()
    initial = start(hub, "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。")
    current = turn(hub, initial, source + "。另有500元预算。")
    assert not any(item["field"] in {"hours_min", "hours_max"} for item in current["claims"])
    assert any(item["field"] == "cost_max" and item["value"] == "500" for item in current["claims"])
    identity = {key: current[key] for key in ("session_id", "session_instance", "revision")}
    confirmed = invoke(hub, "confirm", {**identity, "claim_ids": [item["id"] for item in current["claims"]],
        "option_ids": [item["id"] for item in current["options"]], "accept_context": True}, release=True)
    assert confirmed["analysis"] is None
    assert any(item["source"] == source and item["reason"] in {"VERIFY_PERIOD", "VERIFY_EXPRESSION"}
               for item in confirmed["semantic"]["blocking_obligations"])


def test_explicit_weekly_constraint_remains_available():
    hub = ConversationHub()
    initial = start(hub, "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。")
    view = turn(hub, initial, "每周最多十小时。")
    assert KEY not in semantic(view)
    identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
    checked = invoke(hub, "confirm", {**identity, "claim_ids": [item["id"] for item in view["claims"]],
        "option_ids": [item["id"] for item in view["options"]], "accept_context": True}, release=True)
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "REJECT"}


@pytest.mark.parametrize("qualifier", ["，这也不行。", "。这也不行。", "，这只是个例子。", "，这项仅供参考。"])
def test_adjacent_qualification_blocks_confirmation_of_the_unqualified_hours_bound(qualifier):
    view = start(ConversationHub(), "每周最多十小时" + qualifier + "另有500元预算。")
    assert not any(item["field"] == "hours_max" for item in view["claims"])
    assert any(item["field"] == "cost_max" for item in view["claims"])
    assert any(item["source"] == "每周最多十小时" and item["reason"] == "VERIFY_EXPRESSION"
               for item in view["semantic"]["blocking_obligations"])


@pytest.mark.parametrize("period", ["第一周", "前一周", "最近一周", "仅一周", "上周内", "这一周", "那一周", "就一周", "接下来这一周"])
def test_single_period_observation_is_not_a_recurring_option_measurement(period):
    hub = ConversationHub()
    view = start(hub, f"我想在「A」和「B」之间选一个。A{period}工作12小时。B每周工作8小时。每周最多十小时。")
    assert not any(item["field"] == "hours" and item["subject"] == "A" for item in view["claims"])
    identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
    checked = invoke(hub, "confirm", {**identity, "claim_ids": [item["id"] for item in view["claims"]],
        "option_ids": [item["id"] for item in view["options"]], "accept_context": True}, release=True)
    assert not checked["analysis"] or all(item["status"] != "REJECT" for item in checked["analysis"]["feasibility"])


@pytest.mark.parametrize("text, kind", [("这只是个例子。", "EXAMPLE"), ("这也不行。", "REJECTED"),
                                        ("这个上限不能接受。", "REJECTED")])
def test_qualified_provisional_weekly_limit_cannot_be_confirmed_in_bulk(text, kind):
    hub = ConversationHub()
    initial = start(hub, HOURS)
    before = turn(hub, initial, "每周最多十小时。")
    [prior] = [item for item in before["claims"] if item["field"] == "hours_max"]
    after = turn(hub, before, text)
    receipt = semantic(after)[DISPOSITION]
    assert receipt["prior"]["claim_id"] == prior["id"] and receipt["kind"] == kind
    assert receipt["prior"]["revision"] == before["revision"] and receipt["authority"] == "NONE"
    assert next(item for item in after["claims"] if item["id"] == prior["id"])["status"] == "DISMISSED"
    assert not after["semantic"]["blocking_obligations"] and after["analysis"] is None
    identity = {key: after[key] for key in ("session_id", "session_instance", "revision")}
    with pytest.raises(ValueError, match="待核对"):
        invoke(hub, "confirm", {**identity, "claim_ids": [prior["id"]]}, release=True)
    checked = invoke(hub, "confirm", {**identity, "accept_context": True,
        "claim_ids": [item["id"] for item in after["claims"] if item["status"] == "PROVISIONAL"],
        "option_ids": [item["id"] for item in after["options"]]}, release=True)
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "ACCEPT"}
    restated = turn(hub, checked, "每周最多十小时。")
    assert restated["analysis"] is None and restated["semantic"]["blocking_obligations"]
    assert any(item["id"] != prior["id"] and item["field"] == "hours_max" and item["status"] == "PROVISIONAL"
               for item in restated["claims"])


def test_qualified_weekly_draft_can_be_named_without_discarding_an_independent_budget():
    hub = ConversationHub()
    initial = start(hub, HOURS)
    before = turn(hub, initial, "每周最多十小时。另有500元预算。")
    ambiguous = turn(hub, before, "这只是个例子。")
    assert DISPOSITION not in semantic(ambiguous)
    original = start(hub, HOURS)
    before = turn(hub, original, "每周最多十小时。另有500元预算。")
    after = turn(hub, before, "这项每周工时上限只是个例子。")
    assert semantic(after)[DISPOSITION]["prior"]["source"] == "每周最多十小时"
    assert [(item["field"], item["status"]) for item in after["claims"] if item["field"].endswith("_max")] == [
        ("hours_max", "DISMISSED"), ("cost_max", "PROVISIONAL"),
    ]
    assert [item["source"] for item in after["semantic"]["blocking_obligations"]] == ["另有500元预算"]


def test_example_does_not_spontaneously_withdraw_an_already_confirmed_bound():
    hub = ConversationHub()
    initial = start(hub, HOURS)
    before = turn(hub, initial, "每周最多十小时。")
    identity = {key: before[key] for key in ("session_id", "session_instance", "revision")}
    confirmed = invoke(hub, "confirm", {**identity, "accept_context": True,
        "claim_ids": [item["id"] for item in before["claims"]], "option_ids": [item["id"] for item in before["options"]]}, release=True)
    after = turn(hub, confirmed, "这只是个例子。")
    assert DISPOSITION not in semantic(after)
    assert [item["status"] for item in after["claims"] if item["field"] == "hours_max"] == ["USER_CONFIRMED"]


def test_question_about_maximum_leaves_a_prior_minimum_alone():
    hub = ConversationHub()
    initial = start(hub, HOURS)
    before = turn(hub, initial, "每周至少十小时。")
    after = turn(hub, before, "这个上限不能接受。")
    assert DISPOSITION not in semantic(after)
    assert [item["status"] for item in after["claims"] if item["field"] == "hours_min"] == ["PROVISIONAL"]


@pytest.mark.parametrize("tail", ["并且不得搬家", "并且周末不能加班", "否则不去"])
def test_qualification_cannot_remove_a_compound_hard_clause(tail):
    hub = ConversationHub()
    initial = start(hub, HOURS)
    before = turn(hub, initial, f"每周最多十小时{tail}。")
    after = turn(hub, before, "这项每周工时上限只是个例子。")
    assert DISPOSITION not in semantic(after)
    assert any(tail in item["source"] for item in after["semantic"]["blocking_obligations"])
    assert not any(item["field"] == "hours_max" for item in after["claims"])


def test_contiguous_restatements_share_only_one_dismissed_claim():
    hub = ConversationHub()
    first = turn(hub, start(hub, HOURS), "每周最多十小时。")
    before = turn(hub, first, "每周最多十小时。")
    [claim] = [item for item in before["claims"] if item["field"] == "hours_max"]
    assert claim["source_revision"] == first["revision"]
    after = turn(hub, before, "这只是个例子。")
    receipt = semantic(after)[DISPOSITION]
    assert receipt["prior"]["repeated_revisions"] == [first["revision"]]
    assert receipt["prior"]["revision"] == before["revision"]
    assert [item["status"] for item in after["claims"] if item["field"] == "hours_max"] == ["DISMISSED"]
    assert not after["semantic"]["blocking_obligations"]


@pytest.mark.parametrize("qualification", ["这只是个例子。", "这也不行。", "这个上限不能接受。"])
def test_disputed_confirmed_weekly_limit_needs_exact_explicit_withdrawal(qualification):
    hub = ConversationHub()
    initial = start(hub, HOURS)
    before = turn(hub, initial, "每周最多十小时。")

    def invoke_for(view, operation, **body):
        identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
        return invoke(hub, operation, {**identity, **body}, release=True)

    accepted = invoke_for(before, "confirm", accept_context=True, claim_ids=[item["id"] for item in before["claims"]],
                          option_ids=[item["id"] for item in before["options"]])
    assert {item["label"]: item["status"] for item in accepted["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "REJECT"}
    [claim] = [item for item in accepted["claims"] if item["field"] == "hours_max"]
    after = turn(hub, accepted, qualification)
    review = semantic(after)[CONFIRMED_REVIEW]
    assert review["prior"]["claim_id"] == claim["id"] and review["authority"] == "NONE"
    assert DISPOSITION not in semantic(after) and after["analysis"] is None
    assert next(item for item in after["claims"] if item["id"] == claim["id"])["status"] == "USER_CONFIRMED"
    pending = turn(hub, after, "对。")
    assert pending["analysis"] is None
    assert [item["reason"] for item in pending["semantic"]["blocking_obligations"]] == ["VERIFY_REVISION"]
    context = invoke_for(pending, "confirm", accept_context=True)
    assert context["analysis"] is None
    with pytest.raises(PermissionError):
        invoke_for(context, "withdraw_evidence", claim_ids=[claim["id"]])
    with pytest.raises(ValueError, match="会话已更新"):
        invoke_for(after, "withdraw_evidence", claim_ids=[claim["id"]], confirmed=True)
    withdrawn = invoke_for(context, "withdraw_evidence", claim_ids=[claim["id"]], confirmed=True)
    assert next(item for item in withdrawn["claims"] if item["id"] == claim["id"])["status"] == "WITHDRAWN"
    assert not withdrawn["semantic"]["blocking_obligations"]
    assert {item["label"]: item["status"] for item in withdrawn["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "ACCEPT"}
    newer = turn(hub, withdrawn, "每周最多十小时。")
    assert newer["analysis"] is None and newer["semantic"]["blocking_obligations"]
    [new] = [item for item in newer["claims"] if item["field"] == "hours_max" and item["status"] == "PROVISIONAL"]
    assert new["id"] != claim["id"]


@pytest.mark.parametrize("restate_before_correction", [False, True])
def test_exact_weekly_correction_resolves_only_the_disputed_repeat_family(restate_before_correction):
    hub = ConversationHub()
    before = turn(hub, start(hub, HOURS), "每周最多十小时。")

    def confirm(view, **body):
        identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
        return invoke(hub, "confirm", {**identity, **body}, release=True)

    old = confirm(before, accept_context=True, claim_ids=[item["id"] for item in before["claims"]],
                  option_ids=[item["id"] for item in before["options"]])
    [claim] = [item for item in old["claims"] if item["field"] == "hours_max"]
    repeated = turn(hub, old, "每周最多十小时。")
    qualified = turn(hub, repeated, "这也不行。")
    assert semantic(qualified)[CONFIRMED_REVIEW]["prior"]["repeated_revisions"] == [before["revision"]]
    if restate_before_correction:
        qualified = turn(hub, qualified, "每周最多十小时。")
    proposal = turn(hub, qualified, "每周工时上限改为八小时。")
    [candidate] = [item for item in proposal["claims"] if item["field"] == "hours_max" and item["status"] == "PROVISIONAL"]
    assert candidate["prior_ids"] == [claim["id"]]
    checked = confirm(proposal, accept_context=True, corrections=[{"claim_id": candidate["id"], "supersedes": claim["id"]}])
    assert not checked["semantic"]["blocking_obligations"]
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "REJECT"}
    latest = turn(hub, checked, "每周最多十小时。")
    assert latest["analysis"] is None
    assert any(item["source"] == "每周最多十小时" for item in latest["semantic"]["blocking_obligations"])


def test_confirmed_weekly_restatement_after_independent_text_still_requires_withdrawal_review():
    hub = ConversationHub()
    before = turn(hub, start(hub, HOURS), "每周最多十小时。")
    identity = {key: before[key] for key in ("session_id", "session_instance", "revision")}
    accepted = invoke(hub, "confirm", {**identity, "accept_context": True,
        "claim_ids": [item["id"] for item in before["claims"]], "option_ids": [item["id"] for item in before["options"]]}, release=True)
    independent = turn(hub, accepted, "我更在意节省费用。")
    repeated = turn(hub, independent, "每周最多十小时。")
    after = turn(hub, repeated, "这只是个例子。")
    review = semantic(after)[CONFIRMED_REVIEW]
    assert review["prior"]["repeated_revisions"] == [before["revision"]]
    assert [item["value"] for item in after["claims"] if item["field"] == "preference"] == ["节省费用"]
    identity = {key: after[key] for key in ("session_id", "session_instance", "revision")}
    checked = invoke(hub, "confirm", {**identity, "accept_context": True}, release=True)
    assert checked["analysis"] is None and checked["semantic"]["blocking_obligations"]


@pytest.mark.parametrize("later_old_statement", [False, True])
def test_same_turn_weekly_correction_only_covers_a_preceding_restatement(later_old_statement):
    hub = ConversationHub()
    old_text, replacement = "每周最多十小时。", "每周工时上限改为八小时。"
    before = turn(hub, start(hub, HOURS), old_text)

    def confirm(view, **body):
        identity = {key: view[key] for key in ("session_id", "session_instance", "revision")}
        return invoke(hub, "confirm", {**identity, **body}, release=True)

    accepted = confirm(before, accept_context=True, claim_ids=[item["id"] for item in before["claims"]],
                       option_ids=[item["id"] for item in before["options"]])
    [prior] = [item for item in accepted["claims"] if item["field"] == "hours_max"]
    disputed = turn(hub, accepted, "这也不行。")
    proposal = turn(hub, disputed, replacement + old_text if later_old_statement else old_text + replacement)
    [candidate] = [item for item in proposal["claims"] if item["field"] == "hours_max" and item["kind"] == "revision"]
    checked = confirm(proposal, accept_context=True, corrections=[{"claim_id": candidate["id"], "supersedes": prior["id"]}])
    if later_old_statement:
        assert checked["analysis"] is None
        assert [item["source"] for item in checked["semantic"]["blocking_obligations"]] == [old_text.rstrip("。")]
    else:
        assert not checked["semantic"]["blocking_obligations"] and checked["analysis"] is not None
