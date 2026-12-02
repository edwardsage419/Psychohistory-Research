import pytest

from psychohistory.decision_conversation import ConversationHub


def test_open_quantity_can_be_corrected_and_withdrawn_without_math_authority():
    hub = ConversationHub()
    view = hub.start("记录「苗圃」的「育苗盒」为12个。", release=True)
    [draft] = [c for c in view["claims"] if c["field"] == "open_quantity:育苗盒"]
    assert draft["status"] == "PROVISIONAL"
    assert [draft["subject"], draft["value"], draft["unit"]] == ["苗圃", "12", "item"]

    def turn(view, text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[draft["id"]],
                       session_instance=view["session_instance"])
    update = turn(view, "把「苗圃」的「育苗盒」改为15个。")
    [replacement] = [c for c in update["claims"] if c["kind"] == "revision"]
    assert replacement["prior_ids"] == [draft["id"]]
    assert update["summary"]["focus"] == "confirm_correction:" + replacement["id"]
    accepted = turn(update, "对")
    assert next(c for c in accepted["claims"] if c["id"] == replacement["id"])["supersedes"] == draft["id"]
    withdrawal = turn(accepted, "撤回「苗圃」的「育苗盒」。")
    assert withdrawal["summary"]["focus"] == "confirm_withdrawal:" + replacement["id"]
    withdrawn = turn(withdrawal, "对")
    assert next(c for c in withdrawn["claims"] if c["id"] == replacement["id"])["status"] == "WITHDRAWN"
    assert withdrawn["analysis"] is None


def test_unrelated_attribution_or_incompatible_dimension_cannot_replace_open_quantity():
    hub = ConversationHub()
    view = hub.start("记录「苗圃」的「育苗盒」为12个。", release=True)
    [draft] = [c for c in view["claims"] if c["field"].startswith("open_quantity:")]
    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[draft["id"]],
                       session_instance=view["session_instance"])
    view = hub.turn(view["session_id"], view["revision"], "把「苗圃」的「育苗盒」改为15公里。",
                    session_instance=view["session_instance"])
    assert not any(c["kind"] == "revision" for c in view["claims"])
    assert view["semantic"]["turns"][-1]["edits"][-1]["needs_value"]
    assert next(c for c in view["claims"] if c["id"] == draft["id"])["status"] == "UNKNOWN"


def test_exact_edit_invalidates_a_pending_open_quantity():
    hub = ConversationHub()
    old = hub.start("记录「苗圃」的「育苗盒」为12个。", release=True)
    [claim] = [c for c in old["claims"] if c["kind"] == "open_quantity"]
    view = hub.turn(old["session_id"], old["revision"], "把「苗圃」的「育苗盒」改为15个。",
                    session_instance=old["session_instance"])
    assert next(c for c in view["claims"] if c["id"] == claim["id"])["status"] == "OBSOLETE"
    with pytest.raises(ValueError):
        hub.confirm(view["session_id"], view["revision"], claim_ids=[claim["id"]],
                    session_instance=view["session_instance"])


def test_described_open_edit_uses_the_old_amount_property_dimension_and_subject():
    hub = ConversationHub()
    view = hub.start("我想核对几条实测记录。", release=True)

    def turn(text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    records = {}
    for subject, field, value in [
        ("青枫批", "静置时间", "六十分钟"), ("云榕批", "静置时间", "八十分钟"),
        ("白松批", "烘干时长", "六十分钟"), ("黑梧批", "静置时间", "六十个"),
    ]:
        view = turn(f"记录{subject}的{field}为{value}。")
        [claim] = [item for item in view["claims"] if item["subject"] == subject]
        records[subject] = claim
        view = hub.confirm(view["session_id"], view["revision"], claim_ids=[claim["id"]],
                           session_instance=view["session_instance"])

    for unqualified in [
        "如果复核通过，把一小时的那批的静置时间改成九小时。",
        "据同事说，把一小时的那批的静置时间改成九小时。",
        "把七十分钟的那批的静置时间改成六十分钟。",
        "把一小时的那云榕批的静置时间改成九小时。",
    ]:
        view = turn(unqualified)
        assert all(item["status"] == "USER_CONFIRMED" for item in view["claims"])
        assert not any(item["kind"] == "revision" for item in view["claims"])

    source = "把一小时的那批的静置时间改成九小时。"
    view = turn(source)
    [draft] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert draft["prior_ids"] == [records["青枫批"]["id"]]
    assert draft["subject"] == "青枫批" and draft["value"] == "540"
    assert view["analysis"] is None
    [edit] = view["semantic"]["turns"][-1]["edits"]
    description = edit["open_quantity_description"]
    assert edit["prior_source_revision"] == records["青枫批"]["source_revision"]
    for anchor in (description["earlier_amount"]["anchor"], description["entity"], description["property"]):
        assert source[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    view = turn("对。")
    by_id = {claim["id"]: claim for claim in view["claims"]}
    assert by_id[draft["id"]]["supersedes"] == records["青枫批"]["id"]
    assert by_id[records["云榕批"]["id"]]["status"] == "USER_CONFIRMED"

    view = turn("撤回九小时的那批的静置时间。")
    assert view["summary"]["focus"] == "confirm_withdrawal:" + draft["id"]
    view = turn("对。")
    assert next(claim for claim in view["claims"] if claim["id"] == draft["id"])["status"] == "WITHDRAWN"
    view = turn("把一小时的那青枫批的静置时间改成十小时。")
    assert not any(item["status"] == "PROVISIONAL" for item in view["claims"])
    view = turn("能不能把八十分钟的那云榕批的静置时间改成九小时？")
    assert not any(item["status"] == "PROVISIONAL" for item in view["claims"])
    assert next(claim for claim in view["claims"] if claim["id"] == records["云榕批"]["id"])["status"] == "USER_CONFIRMED"


@pytest.mark.parametrize("subjects", [("青枫批", "云榕批"), ("青枫批", "云榕批", "批")])
def test_described_open_edit_preserves_same_value_records_without_unique_evidence(subjects):
    hub = ConversationHub()
    view = hub.start("要核对静置时间。", release=True)
    for subject in subjects:
        view = hub.turn(view["session_id"], view["revision"], f"记录{subject}的静置时间为六十分钟。",
                        session_instance=view["session_instance"])
        [claim] = [item for item in view["claims"] if item["status"] == "PROVISIONAL"]
        view = hub.confirm(view["session_id"], view["revision"], claim_ids=[claim["id"]],
                           session_instance=view["session_instance"])
    view = hub.turn(view["session_id"], view["revision"], "撤回一小时的那批的静置时间。",
                    session_instance=view["session_instance"])
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "AMBIGUOUS_TARGET"
    assert set(edit["possible_claims"]) == {item["id"] for item in view["claims"]}
    view = hub.turn(view["session_id"], view["revision"], "对。", session_instance=view["session_instance"])
    assert all(item["status"] == "USER_CONFIRMED" for item in view["claims"])


def test_described_open_edit_does_not_override_existing_bare_address():
    hub = ConversationHub()
    view = hub.start("核对这三项记录。", release=True)

    def turn(text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    for subject, field, value in [
        ("一小时", "那批的静置时间", "四十分钟"),
        ("青枫批", "静置时间", "六十分钟"),
        ("云榕批", "静置时间", "八十分钟"),
    ]:
        view = turn(f"记录「{subject}」的「{field}」为{value}。")
        [claim] = [item for item in view["claims"] if item["status"] == "PROVISIONAL"]
        view = hub.confirm(view["session_id"], view["revision"], claim_ids=[claim["id"]],
                           session_instance=view["session_instance"])

    original = {item["subject"]: item["id"] for item in view["claims"]}
    view = turn("把一小时的那批的静置时间改成九小时。")
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "AMBIGUOUS_TARGET"
    assert set(edit["possible_claims"]) == {original["一小时"], original["青枫批"]}
    view = turn("对。")
    assert all(item["status"] == "USER_CONFIRMED" for item in view["claims"])
    view = turn("把「一小时」的「那批的静置时间」改成九小时。")
    [replacement] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert replacement["prior_ids"] == [original["一小时"]]


@pytest.mark.parametrize("separator", [":", "："])
def test_quoted_event_clock_preserves_exact_revision_identity(separator):
    hub = ConversationHub()
    subjects = [f"11月12日09{separator}30的设备交接", f"11月13日09{separator}30的设备交接"]
    view = hub.start("我想核对设备交接记录。", release=True)

    def turn(text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    original = []
    for subject in subjects:
        view = turn(f"记录「{subject}」的「实测耗时」为15分钟。")
        [draft] = [claim for claim in view["claims"] if claim["subject"] == subject]
        assert draft["status"] == "PROVISIONAL"
        original.append(draft["id"])
        view = hub.confirm(view["session_id"], view["revision"], claim_ids=[draft["id"]],
                           session_instance=view["session_instance"])

    view = turn(f"把「09{separator}30的设备交接」的「实测耗时」改为12分钟。")
    assert {claim["id"] for claim in view["claims"]} == set(original)
    assert all(claim["status"] == "USER_CONFIRMED" for claim in view["claims"])
    view = turn(f"把「{subjects[0]}」的「实测耗时」改为12分钟。")
    [replacement] = [claim for claim in view["claims"] if claim["kind"] == "revision"]
    assert replacement["prior_ids"] == [original[0]]
    view = turn("对。")
    by_id = {claim["id"]: claim for claim in view["claims"]}
    assert by_id[replacement["id"]]["supersedes"] == original[0]
    assert by_id[original[1]]["status"] == "USER_CONFIRMED"


@pytest.mark.parametrize(("subject", "field"), [
    ("11月12日24:30的设备交接", "实测耗时"),
    ("11月12日09:60的设备交接", "实测耗时"),
    ("11月12日00:09:30的设备交接", "实测耗时"),
    ("设备：交接", "实测耗时"),
    ("设备；交接", "实测耗时"),
    ("11月12日09:30的设备交接", "时刻09:30"),
])
def test_invalid_open_quantity_clock_name_does_not_create_claim(subject, field):
    view = ConversationHub().start(f"记录「{subject}」的「{field}」为15分钟。", release=True)
    assert not any(claim["kind"] == "open_quantity" for claim in view["claims"])
