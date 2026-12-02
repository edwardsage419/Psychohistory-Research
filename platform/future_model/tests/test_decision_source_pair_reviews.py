from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


ROUTE = "confirm_route_scope_revision"
OUTLET = "confirm_outlet_revision"
SOURCE_PAIRS = [
    (ROUTE, "看中东边和西边两套房。任何一套都必须离车站步行十五分钟以内。",
     "步行上限改为十二分钟，其他条件保留。", "source_proof", "15", "12"),
    (OUTLET, "我们两个人都得能用厨房。想买电饭煲或者买小烤箱，家里只有一个空插座。",
     "插座数量刚核实是两个，之前那个数字不准。", "observation_source", "1", "2"),
]


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def selection(view, operation):
    key = "pending_route_confirmations" if operation == ROUTE else "pending_outlet_confirmations"
    [review] = view["semantic"][key]
    prior = {key: review["prior_source"][key] for key in ("candidate_id", "source_revision")}
    current = review if operation == ROUTE else review["source"]
    source = {key: current[key] for key in ("candidate_id", "source_revision")}
    if operation == ROUTE:
        return {**source, "prior_source": prior, "confirmed": True}
    return {"source": source, "prior_source": prior, "confirmed": True,
            "location": review["location"], "availability": review["availability"]}


@pytest.mark.parametrize(("operation", "original", "correction", "proof", "old_value", "new_value"), SOURCE_PAIRS)
def test_scoped_evidence_replacement_keeps_the_same_ledger_proposals_through_confirmation(
    operation, original, correction, proof, old_value, new_value,
):
    hub = ConversationHub()
    before = request(hub, "start", question=original)
    after = request(hub, "turn", before, text=correction)
    old, new = [entry for entry in after["claims"] if entry["status"] == "REVIEW_REQUIRED"]
    assert (old["value"], new["value"]) == (old_value, new_value)
    assert new["prior_ids"] == [old["id"]] and old["prior_ids"] == []
    assert all(row["confirmed_at"] is None and row["supersedes"] is None for row in (old, new))
    assert after["analysis"] is None and not after["state"]["constraints"]
    for row, source, revision in zip((old, new), (original, correction), (before["revision"], after["revision"]), strict=True):
        evidence = row["metadata"][proof]
        assert evidence["revision"] == row["source_revision"] == revision
        assert evidence["raw_sha256"] == sha256(source.encode()).hexdigest()
        span = evidence["anchor"]["span"]
        assert source[span["start"]:span["end"]] == row["source"] == evidence["anchor"]["source"]
    for ids in ([old["id"]], [new["id"]], [old["id"], new["id"]]):
        with pytest.raises(ValueError):
            request(hub, "confirm", after, accept_context=True, claim_ids=ids)
    with pytest.raises(ValueError):
        request(hub, "confirm", after, corrections=[
            {"claim_id": new["id"], "supersedes": old["id"], "replace_provisional": True},
        ])
    reviewed = request(hub, "confirm", after, accept_context=True)
    assert not any(entry["confirmed_at"] for entry in reviewed["claims"])
    assert reviewed["analysis"] is None and not reviewed["state"]["constraints"]
    checked = request(hub, operation, reviewed, **selection(after, operation))
    changed = {entry["id"]: entry for entry in checked["claims"]}
    assert changed[old["id"]]["status"] == "OBSOLETE" and changed[old["id"]]["confirmed_at"] is None
    assert changed[new["id"]]["replaces_proposal"] == old["id"]
    assert changed[new["id"]]["status"] == "USER_CONFIRMED" and changed[new["id"]]["supersedes"] is None


@pytest.mark.parametrize(("operation", "original", "correction"), [row[:3] for row in SOURCE_PAIRS])
def test_source_pair_expires_on_a_later_natural_turn(operation, original, correction):
    hub = ConversationHub()
    before = request(hub, "start", question=original)
    after = request(hub, "turn", before, text=correction)
    old, new = [entry for entry in after["claims"] if entry["status"] == "REVIEW_REQUIRED"]
    later = request(hub, "turn", after, text="对。")
    expired = {entry["id"]: entry for entry in later["claims"]}
    for item in (old, new):
        assert expired[item["id"]]["status"] == "OBSOLETE"
        assert expired[item["id"]]["confirmed_at"] is None and expired[item["id"]]["prior_ids"] == []
    with pytest.raises(ValueError):
        request(hub, operation, later, **selection(after, operation))
    with pytest.raises(ValueError):
        request(hub, "confirm", later, claim_ids=[old["id"], new["id"]])

    restated = request(hub, "turn", later, text=original)
    reissued = request(hub, "turn", restated, text=correction)
    fresh = [entry for entry in reissued["claims"] if entry["status"] == "REVIEW_REQUIRED"]
    assert len(fresh) == 2 and not {entry["id"] for entry in fresh}.intersection(expired)
    with pytest.raises(ValueError):
        request(hub, operation, reissued, **selection(after, operation))
    confirmed = request(hub, operation, reissued, **selection(reissued, operation))
    assert {entry["id"] for entry in confirmed["claims"] if entry["confirmed_at"]} == {fresh[1]["id"]}


def test_an_overlong_route_candidate_does_not_prevent_the_user_turn():
    hub = ConversationHub()
    original = request(hub, "start", question=SOURCE_PAIRS[0][1])
    correction = "步行上限改为" + " " * 410 + "十二分钟，其他条件保留。"
    changed = request(hub, "turn", original, text=correction)
    assert changed["analysis"] is None and not changed["claims"]
    assert not changed["semantic"].get("pending_route_confirmations")


def test_expires_pair_readback_without_consuming_regular_evidence_capacity():
    hub = ConversationHub()
    budgets = ["预算不能超过" + str(value) + "元。" for value in range(1, 95)]
    first = request(hub, "start", question="".join(budgets[:48]))
    second = request(hub, "turn", first, text="".join(budgets[48:]) + SOURCE_PAIRS[0][1])
    assert len(second["claims"]) == 94
    changed = request(hub, "turn", second, text=SOURCE_PAIRS[0][2])
    pair = [claim for claim in changed["claims"] if claim["status"] == "REVIEW_REQUIRED"]
    assert len(pair) == 2
    later = request(hub, "turn", changed, text="预算不能超过1000元。")
    assert [row["status"] for row in later["claims"] if row["id"] in {item["id"] for item in pair}] == [
        "OBSOLETE", "OBSOLETE",
    ]
    [budget] = [row for row in later["claims"] if row["field"] == "cost_max" and row["value"] == "1000"]
    assert budget["status"] == "PROVISIONAL"


def test_new_formal_evidence_expires_unconfirmed_pair_at_the_same_raw_revision():
    hub = ConversationHub()
    question = ("我想在「方案甲」和「方案乙」之间选一个。"
                "任何一套都必须离车站步行十五分钟以内。")
    first = request(hub, "start", question=question)
    checked = request(hub, "confirm", first, accept_context=True, option_ids=[item["id"] for item in first["options"]])
    pending = request(hub, "turn", checked, text=SOURCE_PAIRS[0][2])
    choice = selection(pending, ROUTE)
    measured = request(hub, "record_destination_observation", pending, option_id=pending["options"][0]["id"],
                       confirmed=True, observation={"destination": "车站", "all_options": True, "interval": {
                           "lower": 11, "upper": 11, "unit": "minute", "kind": "fact", "source": "到车站的实测记录",
                       }})
    assert not measured["semantic"].get("pending_route_confirmations")
    assert [item["status"] for item in measured["claims"]] == ["USER_CONFIRMED", "OBSOLETE", "OBSOLETE"]
    assert measured["analysis"] is None
    with pytest.raises(ValueError):
        request(hub, ROUTE, measured, **choice)
