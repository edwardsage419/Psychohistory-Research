import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


KEY = "counted_window_candidates"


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
    assert (candidate["period"], candidate["unit"], candidate["value"], candidate["operator"]) == ("4weeks", "hour", "10", "<=")
    assert candidate["calendar_anchor"] is None and candidate["authority"] == "NONE"
    assert candidate["reading"] == "UNANCHORED_WINDOW"
    for key in ("period_anchor", "value_anchor", "unit_anchor", "operator_anchor"):
        anchor = candidate[key]
        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    [value] = [item for item in semantic(view)["candidates"] if item["kind"] == "quantity" and item["value"] == "10"]
    assert value["period"] is None and view["analysis"] is None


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
    assert not any(item["value"] == "1" and item["field"] == "night_shift" for item in reviewed["claims"])


@pytest.mark.parametrize("text", [
    "四周最多十小时？", "同事说，四周最多十小时。", "如果工作忙，四周最多十小时。",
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
