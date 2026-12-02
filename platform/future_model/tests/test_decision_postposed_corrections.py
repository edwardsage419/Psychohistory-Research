from decimal import Decimal

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_records import DecisionRecords


DISTANCE = ("我想在「方案甲」和「方案乙」之间选一个。"
            "方案甲：运输距离1.1米。方案乙：运输距离1.3米。运输距离不能超过1米。")
WAIT = ("我想在「方案甲」「方案乙」和「方案丙」之间选一个。"
        "方案甲：等待时长1.15分钟。方案乙：等待时长一分十秒。方案丙：等待时长七十一秒。"
        "等待时长必须超过一分钟。")


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def confirm_all(hub, view):
    return request(hub, "confirm", view, accept_context=True, claim_ids=[c["id"] for c in view["claims"]],
                   option_ids=[option["id"] for option in view["options"]])


@pytest.mark.parametrize(("question", "raw", "field", "operator", "value", "unit", "verdicts"), [
    (DISTANCE, "一米二才是更正后的运输距离上限。", "transport_distance_max", "<=", "1.2", "meter", ["ACCEPT", "REJECT"]),
    (WAIT, "一分十秒才是修正后的等待时长下限。", "duration_wait_min", ">", "70", "second", ["REJECT", "REJECT", "ACCEPT"]),
])
def test_postposed_limit_recomputes_only_after_exact_source_confirmation(tmp_path, question, raw, field, operator, value, unit,
                                                                       verdicts):
    records = DecisionRecords(tmp_path / "postposed")
    hub = ConversationHub(records=records)
    settled = confirm_all(hub, request(hub, "start", question=question))
    [original] = [item for item in settled["claims"] if item["field"] == field]
    preview = request(hub, "turn", settled, text=raw)
    [replacement] = [item for item in preview["claims"] if item["kind"] == "revision"]
    assert replacement["prior_ids"] == [original["id"]] and preview["analysis"] is None
    assert (replacement["source"], replacement["operator"], replacement["value"], replacement["unit"]) == (
        raw[:-1], operator, value, unit,
    )
    with pytest.raises(ValueError):
        request(hub, "confirm", preview, claim_ids=[replacement["id"]])
    final = request(hub, "confirm", preview, accept_context=True,
                    corrections=[{"claim_id": replacement["id"], "supersedes": original["id"]}])
    assert [item["status"] for item in final["analysis"]["feasibility"]] == verdicts
    [bound] = [item for item in final["state"]["constraints"] if item["id"] == f"talk-{field}"]
    assert bound["operator"] == operator and Decimal(bound["threshold"]) == Decimal(value)
    epoch = records.grant()["epoch"]
    saved = request(hub, "save", final, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(records.root).get(epoch, saved["decision_id"])["snapshots"]
    audit = {row["id"]: row for row in snapshot["analysis"]["conversation"]["evidence_history"]}
    assert audit[original["id"]]["status"] == "SUPERSEDED"
    assert audit[replacement["id"]]["source"] == raw[:-1]


def test_postposed_limit_can_replace_an_original_draft_without_confirming_it():
    hub = ConversationHub()
    first = request(hub, "start", question=DISTANCE)
    [old] = [row for row in first["claims"] if row["field"] == "transport_distance_max"]
    before = request(hub, "turn", first, text="一米二才是更正后的运输距离上限。")
    [new] = [row for row in before["claims"] if row["kind"] == "revision"]
    assert old["status"] == new["status"] == "PROVISIONAL" and before["analysis"] is None
    final = request(hub, "confirm", before, accept_context=True,
                    claim_ids=[row["id"] for row in before["claims"] if row["kind"] == "measurement"],
                    option_ids=[row["id"] for row in before["options"]],
                    corrections=[{"claim_id": new["id"], "supersedes": old["id"], "replace_provisional": True}])
    old, new = [row for row in final["claims"] if row["field"] == "transport_distance_max"]
    assert (old["status"], old["confirmed_at"], new["replaces_proposal"]) == ("OBSOLETE", None, old["id"])
    assert [option["status"] for option in final["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]


def test_postposed_measurement_binds_only_the_stated_option():
    hub = ConversationHub()
    initial = WAIT.replace("必须超过一分钟", "必须超过六十八秒")
    settled = confirm_all(hub, request(hub, "start", question=initial))
    raw = "六十八秒是方案甲的更正后的等待时长。其他条件不变。"
    before = request(hub, "turn", settled, text=raw)
    [new] = [row for row in before["claims"] if row["kind"] == "revision"]
    by_owner = {row["subject"]: row for row in settled["claims"] if row["field"] == "duration_wait"}
    old = by_owner["方案甲"]
    assert new["prior_ids"] == [old["id"]] and new["source"] == raw.split("。")[0]
    assert (new["subject"], new.get("operator"), new["value"], new["unit"]) == ("方案甲", None, "68", "second")
    with pytest.raises(ValueError):
        request(hub, "confirm", before, accept_context=True,
                corrections=[{"claim_id": new["id"], "supersedes": by_owner["方案乙"]["id"]}])
    final = request(hub, "confirm", before, accept_context=True,
                    corrections=[{"claim_id": new["id"], "supersedes": old["id"]}])
    assert [row["status"] for row in settled["analysis"]["feasibility"]] == ["ACCEPT"] * 3
    assert [row["status"] for row in final["analysis"]["feasibility"]] == ["REJECT", "ACCEPT", "ACCEPT"]
    statuses = {row["id"]: row["status"] for row in final["claims"]}
    assert statuses[old["id"]] == "SUPERSEDED" and statuses[by_owner["方案乙"]["id"]] == "USER_CONFIRMED"


@pytest.mark.parametrize("raw", [
    "维修组说，一米二才是更正后的运输距离上限。", "一米二才是更正后的运输距离上限吗？",
    "如果雨天，一米二才是更正后的运输距离上限。", "一米二才是更正后的运输距离上限。这只是示例。",
    "一米二才是更正后的样本的运输距离上限。", "一米二才是更正后的运输距离。",
    "一公斤二才是更正后的运输距离上限。", "不是一米二才是更正后的运输距离上限。",
    "转述原话。“一米二才是更正后的运输距离上限。”", "一米二才是方案甲的更正后的运输距离上限。",
    "一米二才是他的更正后的运输距离。", "一米二才是方案丙的更正后的运输距离。",
    "一米二才是更正后的运输距离上限下限。", "一米二才是更正后的运输距离下限上限。",
])
def test_postposed_repair_does_not_assign_a_qualified_or_incompatible_value(raw):
    hub = ConversationHub()
    settled = confirm_all(hub, request(hub, "start", question=DISTANCE))
    changed = request(hub, "turn", settled, text=raw)
    assert not any(row["kind"] == "revision" for row in changed["claims"])


def test_postposed_option_budget_does_not_replace_the_actual_fee():
    hub = ConversationHub()
    settled = confirm_all(hub, request(hub, "start", question=(
        "我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用300元。预算不能超过250元。"
    )))
    changed = request(hub, "turn", settled, text="280元才是方案甲的修正后的预算。")
    assert not any(row["kind"] == "revision" for row in changed["claims"])


@pytest.mark.parametrize(("matching", "different"), [
    ("七十秒是方案甲的修正后的排队时间。", "七十秒是方案甲的修正后的候车时间。"),
    ("七十秒才是更正后的排队时间上限。", "七十秒才是更正后的候车时间上限。"),
])
def test_postposed_edit_keeps_the_original_activity_within_a_shared_metric(matching, different):
    initial = ("我想在「方案甲」和「方案乙」之间选一个。"
               "方案甲：排队时间80秒。方案乙：排队时间100秒。排队时间不能超过一分钟。")
    for raw, expected in ((different, 0), (matching, 1)):
        hub = ConversationHub()
        before = confirm_all(hub, request(hub, "start", question=initial))
        after = request(hub, "turn", before, text=raw)
        assert sum(row["kind"] == "revision" for row in after["claims"]) == expected
