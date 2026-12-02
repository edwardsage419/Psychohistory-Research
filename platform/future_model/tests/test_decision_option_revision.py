from datetime import UTC, datetime

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


FIRST = "想在两个岗位中选一个，留在维修部或者转去调度部。我更在意夜间休息，工资差多少还没问。"
MEASUREMENTS = "留在维修部每周到岗1天。转去调度部每周到岗4天。我每周最多到岗2天。"
REPLACE = "转去调度部这项先撤掉，改成申请培训岗。"
OPERATION = "confirm_option_replacement"


def call(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def prepared(hub):
    start = call(hub, "start", question=FIRST)
    view = call(hub, "turn", start, text=MEASUREMENTS)
    return call(hub, "confirm", view, accept_context=True,
                claim_ids=[item["id"] for item in view["claims"]], option_ids=[item["id"] for item in view["options"]])


def selected(view):
    review = view["semantic"]["turns"][-1]["option_replacement_review"]
    return {"source_revision": review["source_revision"], "prior_option_id": review["prior_id"],
            "candidate_id": review.get("candidate_id", review["new"]["id"])}


def statuses(view):
    return {item["label"]: item["status"] for item in view["analysis"]["feasibility"]}


def test_explicit_replacement_can_edit_a_grounded_provisional_option_without_confirming_options():
    hub = ConversationHub()
    first = call(hub, "start", question=FIRST)
    draft = call(hub, "turn", first, text=MEASUREMENTS)
    review = call(hub, "turn", draft, text=REPLACE)
    evidence = review["semantic"]["turns"][-1]["option_replacement_review"]
    assert evidence["prior_status"] == "PROVISIONAL"
    origin = evidence["prior_origin"]
    span = origin["anchor"]["span"]
    assert origin["source_revision"] == first["revision"]
    assert FIRST[span["start"]:span["end"]] == origin["anchor"]["source"] == "转去调度部"
    assert review["options"] == draft["options"] and review["analysis"] is None
    selection = selected(review)
    acknowledged = call(hub, "turn", review, text="对。")
    assert acknowledged["options"] == draft["options"]
    with pytest.raises(ValueError):
        call(hub, OPERATION, acknowledged, **selection, confirmed=True)

    review = call(hub, "turn", acknowledged, text=REPLACE)
    revised = call(hub, OPERATION, review, **selected(review), confirmed=True)
    assert {item["label"]: item["status"] for item in revised["options"]} == {
        "留在维修部": "PROVISIONAL", "申请培训岗": "PROVISIONAL",
    }
    assert revised["analysis"] is None
    [retired] = [item for item in revised["claims"] if item["subject"] == "转去调度部"]
    assert retired["status"] == "OBSOLETE" and retired["value"] == "4"
    assert not any(item["subject"] == "申请培训岗" for item in revised["claims"])
    second_source = "申请培训岗这项先撤掉，改成报名资质审核。"
    second = call(hub, "turn", revised, text=second_source)
    latest = second["semantic"]["turns"][-1]["option_replacement_review"]
    assert latest["prior_origin"]["anchor"]["source"] == "申请培训岗"
    assert latest["prior_origin"]["source_revision"] == review["revision"]
    repeated = call(hub, OPERATION, second, **selected(second), confirmed=True)
    assert [item["label"] for item in repeated["options"]] == ["留在维修部", "报名资质审核"]
    assert repeated["analysis"] is None


def test_unanchored_suggested_option_has_no_provisional_replacement_receipt():
    hub = ConversationHub()
    view = call(hub, "start", question="先核对学校、工作和休息。")
    assert any(item["label"] == "考虑新的岗位" and item["status"] == "PROVISIONAL" for item in view["options"])
    proposed = call(hub, "turn", view, text="考虑新的岗位这项先撤掉，改成申请培训岗。")
    assert "option_replacement_review" not in proposed["semantic"]["turns"][-1]
    assert proposed["options"] == view["options"]


@pytest.mark.parametrize("source", [
    "主持人说，比较留在维修部和转去调度部。",
    "只是假设：比较留在维修部和转去调度部。",
    "如果审批通过，比较留在维修部和转去调度部。",
    "“比较留在维修部和转去调度部”。",
    "不要比较留在维修部和转去调度部。",
    "比较留在维修部和转去调度部。这只是个例子。",
    "在两个假定的岗位中选一个，留在维修部或者转去调度部。",
    "在测试样例的两个岗位中选一个，留在维修部或者转去调度部。",
])
def test_candidate_options_from_a_nonassertive_source_do_not_gain_provisional_edit_authority(source):
    hub = ConversationHub()
    view = call(hub, "start", question=source)
    proposed = call(hub, "turn", view, text=REPLACE)
    assert "option_replacement_review" not in proposed["semantic"]["turns"][-1]


def test_provisional_replacement_owns_its_original_spans_and_current_session():
    hub = ConversationHub()
    left = call(hub, "start", question="我想在「研发」和「研发二组」之间选一个。")
    right = call(hub, "start", question="我想在「研发」和「培训」之间选一个。")
    edit = "研发这项先撤掉，改成新计划。"
    first = call(hub, "turn", left, text=edit)
    second = call(hub, "turn", right, text=edit)
    first_source = first["semantic"]["turns"][-1]["option_replacement_review"]["prior_origin"]["anchor"]
    assert first_source["source"] == "研发" and first_source["span"]["start"] == 4
    assert selected(first)["candidate_id"] != selected(second)["candidate_id"]
    with pytest.raises(ValueError):
        call(hub, OPERATION, second, **selected(first), confirmed=True)


@pytest.mark.parametrize("operation", ["confirm", "analyze"])
def test_option_confirmation_expires_a_provisional_edit_receipt(operation):
    hub = ConversationHub()
    initial = call(hub, "start", question=FIRST)
    preview = call(hub, "turn", initial, text=REPLACE)
    selection = selected(preview)
    if operation == "confirm":
        confirmed = call(hub, operation, preview, option_ids=[selection["prior_option_id"]])
    else:
        state = {**preview["state"], "options": [{"id": selection["prior_option_id"], "label": "转去调度部"}]}
        confirmed = call(hub, operation, preview, state=state, confirmed=True)
    latest = confirmed["semantic"]["turns"][-1]
    assert latest["option_replacement_review_expired"]
    with pytest.raises(ValueError):
        call(hub, OPERATION, confirmed, **selection, confirmed=True)


def test_confirmed_replacement_retires_old_option_and_its_evidence():
    hub = ConversationHub()
    before = prepared(hub)
    assert statuses(before) == {"留在维修部": "ACCEPT", "转去调度部": "REJECT"}
    review = call(hub, "turn", before, text=REPLACE)
    selection = selected(review)
    with pytest.raises(PermissionError):
        call(hub, OPERATION, review, **selection)
    with pytest.raises(ValueError, match="来源"):
        call(hub, OPERATION, review, **{**selection, "source_revision": before["revision"]}, confirmed=True)
    with pytest.raises(ValueError, match="原方案"):
        call(hub, OPERATION, review, **{**selection, "prior_option_id": before["options"][0]["id"]}, confirmed=True)
    with pytest.raises(ValueError, match="会话已更新"):
        call(hub, OPERATION, before, **selection, confirmed=True)

    revised = call(hub, OPERATION, review, **selection, confirmed=True)
    assert [item["label"] for item in revised["options"]] == ["留在维修部", "申请培训岗"]
    assert revised["analysis"] is None and not revised["selected_option_id"]
    assert revised["semantic"]["turns"][-1]["reference_pair"] is None
    original = next(item for item in before["claims"] if item["subject"] == "转去调度部")
    carried = next(item for item in revised["claims"] if item["id"] == original["id"])
    assert carried["status"] == "OBSOLETE" and carried["value"] == "4" and carried["source"] == original["source"]
    checked = call(hub, "confirm", revised, accept_context=True)
    assert statuses(checked) == {"留在维修部": "ACCEPT", "申请培训岗": "UNRESOLVED"}
    followup = call(hub, "turn", checked, text="转去调度部每周到岗三天。")
    assert [item["label"] for item in followup["options"]] == ["留在维修部", "申请培训岗"]
    assert followup["semantic"]["turns"][-1]["inherited_pair"] is None
    assert all(item["status"] == "OBSOLETE" for item in followup["claims"] if item["subject"] == "转去调度部")
    state = followup["state"]
    state["options"].append({"id": "new-alias-id", "label": "转去调度部"})
    with pytest.raises(ValueError, match="已换下"):
        call(hub, "analyze", followup, state=state, confirmed=True)
    shortened = call(hub, "turn", followup, text="调度部：每周到岗三天。")
    assert [item["label"] for item in shortened["options"]] == ["留在维修部", "申请培训岗"]
    assert all(item["status"] == "OBSOLETE" for item in shortened["claims"] if item["subject"] == "调度部")
    attempted = call(hub, "turn", shortened, text="留在维修部这项先撤掉，改成调度部。")
    assert "option_replacement_review" not in attempted["semantic"]["turns"][-1]
    variant = call(hub, "turn", attempted, text="留在维修部这项先撤掉，改成去调度部。")
    assert "option_replacement_review" not in variant["semantic"]["turns"][-1]
    unsupported = call(hub, "turn", variant, text="去调度部：每周到岗三天。")
    [claim] = [item for item in unsupported["claims"] if item["subject"] == "去调度部"]
    assert claim["status"] == "OBSOLETE"


@pytest.mark.parametrize("text", [
    "转去调度部这项先撤掉，改成申请培训岗. 我每周最多到岗1天。",
    "转去调度部这项先撤掉，改成申请培训岗.我每周最多到岗1天。",
    "转去调度部这项先撤掉，改成Training. 我每周最多到岗1天。",
    "转去调度部这项先撤掉，改成申请培训岗\n我每周最多到岗1天。",
])
def test_option_label_cannot_absorb_an_independent_hard_obligation(text):
    hub = ConversationHub()
    before = prepared(hub)
    view = call(hub, "turn", before, text=text)
    assert "option_replacement_review" not in view["semantic"]["turns"][-1]
    assert any(item["source"] == "我每周最多到岗1天" for item in
               (*view["claims"], *view["semantic"]["blocking_obligations"]))


def test_replacement_prunes_only_predecessor_resources():
    hub = ConversationHub()
    before = prepared(hub)
    unchanged, retired = [item["id"] for item in before["options"]]
    day = datetime.now(UTC).date().isoformat()
    before = call(hub, "update_resources", before, confirmed=True, resources={
        "as_of": day, "cash": {"currency": "CNY", "opening_balance": "100", "opening_date": day},
        "options": [{"option_id": unchanged, "future_cost": "8"}, {"option_id": retired, "future_cost": "21"}],
    })
    pending = call(hub, "turn", before, text=REPLACE)
    result = call(hub, OPERATION, pending, **selected(pending), confirmed=True)
    assert result["resources"]["state"]["cash"] == before["resources"]["state"]["cash"]
    assert [item["option_id"] for item in result["resources"]["state"]["options"]] == [unchanged]
    assert list(result["resources"]["result"]["options"]) == [unchanged]


def test_retiring_an_option_does_not_retire_its_namesake_destination():
    hub = ConversationHub()
    view = call(hub, "start", question="我该选「车站」，还是「广场」？周末任何一套都必须离车站步行十五分钟以内。")
    [route] = view["semantic"]["pending_route_confirmations"]
    checked = call(hub, "confirm_destination_bound", view, candidate_id=route["candidate_id"], confirmed=True)
    checked = call(hub, "confirm", checked, option_ids=[item["id"] for item in checked["options"]], accept_context=True)
    for option in checked["options"]:
        checked = call(hub, "record_destination_observation", checked, option_id=option["id"], confirmed=True,
                       observation={"destination": "车站", "time_scope": "周末", "all_options": True,
                                    "interval": {"lower": "8", "upper": "8", "kind": "fact", "unit": "minute",
                                                 "source": f"{option['label']}实测"}})
    pending = call(hub, "turn", checked, text="车站这项先撤掉，改成图书馆。")
    result = call(hub, OPERATION, pending, **selected(pending), confirmed=True)
    assert [item["status"] for item in result["claims"] if item["field"].startswith("route_walk_")] == [
        "USER_CONFIRMED", "OBSOLETE", "USER_CONFIRMED",
    ]
    [destination] = result["semantic"]["route_measurement_targets"]
    assert destination["destination"] == "车站"
    assert {item["label"]: bool(item["record"]) for item in destination["options"]} == {"图书馆": False, "广场": True}


def test_replacement_preserves_advanced_inputs_for_the_unchanged_option():
    hub = ConversationHub()
    before = prepared(hub)
    kept, retired = [item["id"] for item in before["options"]]
    state = before["state"]
    cutoff = {"cutoff": {"at": "3", "inclusive": True, "kind": "fact", "source": "虚构接受期限"}}
    state["timing"] = {"confirmed": True, "time_unit": "day", "time_origin": "当前时点", "actions": {kept: cutoff, retired: cutoff},
                       "status_quo_option_id": kept, "fallback_option_id": retired}
    state["information"] = {
        "signals": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
        "actions_by_signal": {"a": {"option_ids": [kept, retired], "kind": "fact", "source": "虚构信息"}},
        "fixed_policy": {"a": kept, "b": retired},
    }
    before = call(hub, "analyze", before, state=state, confirmed=True)
    pending = call(hub, "turn", before, text=REPLACE)
    result = call(hub, OPERATION, pending, **selected(pending), confirmed=True)["state"]
    assert list(result["timing"]["actions"]) == [kept]
    assert result["timing"]["fallback_option_id"] is None and result["timing"]["status_quo_option_id"] == kept
    assert result["information"]["actions_by_signal"]["a"]["option_ids"] == [kept]
    assert result["information"]["fixed_policy"] == {"a": kept}


def test_scoring_a_new_option_does_not_restore_retired_scenario_utilities():
    hub = ConversationHub()
    view = prepared(hub)
    view = call(hub, "turn", view, text="情景平常：留在维修部得10分，转去调度部得6分。都比较未来30天，分差可比较，分数越高越好。")
    view = call(hub, "confirm", view, accept_context=True,
                claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"])
    [scenario] = view["state"]["scenarios"]
    assert len(scenario["utilities"]) == 2
    first, old = [item["id"] for item in view["options"]]
    review = call(hub, "turn", view, text=REPLACE)
    revised = call(hub, OPERATION, review, **selected(review), confirmed=True)
    [scenario] = revised["state"]["scenarios"]
    assert list(scenario["utilities"]) == [first]
    new = revised["options"][-1]["id"]
    fresh = call(hub, "turn", revised, text="情景平常：申请培训岗得8分。")
    fresh = call(hub, "confirm", fresh, accept_context=True,
                 claim_ids=[item["id"] for item in fresh["claims"] if item["status"] == "PROVISIONAL"])
    [scenario] = fresh["state"]["scenarios"]
    assert {key: value["lower"] for key, value in scenario["utilities"].items()} == {first: "10", new: "8"}
    assert old not in scenario["utilities"]


def test_replacement_requires_a_fresh_pair_for_ordinal_budget_references():
    hub = ConversationHub()
    before = prepared(hub)
    pending = call(hub, "turn", before, text=REPLACE)
    result = call(hub, OPERATION, pending, **selected(pending), confirmed=True)
    ambiguous = call(hub, "turn", result, text="后者本月预算是3元。")
    assert all(item["field"] != "historical_budget" for item in ambiguous["claims"])
    named = call(hub, "turn", ambiguous, text="申请培训岗本月预算是3元。")
    regrouped = call(hub, "turn", named, text="我想在「留在维修部」和「申请培训岗」之间选一个。后者下月预算是4元。")
    budgets = [item for item in regrouped["claims"] if item["field"] == "historical_budget"]
    assert [(item["subject"], item["value"]) for item in budgets] == [("申请培训岗", "3"), ("申请培训岗", "4")]
