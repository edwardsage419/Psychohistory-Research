from datetime import UTC, datetime

import pytest

from psychohistory.decision_conversation_api import create_conversation_root, invoke


def test_language_schedule_readback_and_cash_revision(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, body):
        return invoke(hub, operation, body, release=True)

    def binding(view):
        return {name: view[name] for name in ("session_id", "session_instance", "revision")}

    today = datetime.now(UTC).date().isoformat()
    before = call("start", {"question": "安排申请进度"})
    latest = call("update_resources", {**binding(before), "confirmed": True, "resources": {
        "as_of": today, "reserve": "20", "cash": {"currency": "CNY", "opening_balance": "80",
            "opening_date": today, "covered_through": today, "events": []}}})
    text = ("接下来六天可以排程。第二天已占用。准备资料可以在第一到第四天安排，耗时一天，花费20元。"
            "现场提交可以在第三到第六天安排，耗时一天，花费35元，需要先完成准备资料。"
            "必须完成现场提交。没有其他未入账承诺支出。")
    request = {**binding(latest), "text": text}
    proposal = call("ledger_schedule_language", request)["analysis"]
    assert proposal["status"] == "NEEDS_CONFIRMATION"
    assert proposal["request"]["tasks"][1]["predecessors"] == ["task_1"]
    checked = {**request, "confirmed": True, "proposal_sha256": proposal["proposal_sha256"]}
    result = call("ledger_schedule_language", checked)["analysis"]
    assert result["status"] == "FEASIBLE"
    assert result["witness"]["cost"] == 5500
    assert result["witness"]["placements"][1]["start"] == 2
    changed = call("record_cash_event", {**binding(latest), "confirmed": True, "event": {
        "id": "extra", "kind": "actual_expense", "amount": "10", "date": today, "source": "追加实付"}})
    with pytest.raises(ValueError):
        call("ledger_schedule_language", {**checked, **binding(changed)})
    next_request = {**binding(changed), "text": text}
    draft = call("ledger_schedule_language", next_request)["analysis"]
    revised = call("ledger_schedule_language", {**next_request, "confirmed": True,
                                               "proposal_sha256": draft["proposal_sha256"]})["analysis"]
    assert revised["status"] == "INFEASIBLE"
    assert revised["budget_adjustment_minor"] == 500


def test_schedule_questions_are_not_compiled_as_affirmed_commitments():
    from psychohistory.decision_schedule_language import compile_schedule

    with pytest.raises(ValueError):
        compile_schedule("接下来六天可以排程。培训可在第一到第四天安排，耗时一天，花费20元。"
                         "必须完成培训。没有其他未入账承诺支出？")


@pytest.mark.parametrize(("text", "epistemic", "reason"), [
    ("根据我的要求必须十点前开会。", "ASSERTED", "VERIFY_BOUND"),
    ("根据场地负责人要求必须十点前开会。", "REPORTED", "VERIFY_SUBJECT"),
    ("根据我的要求据说必须十点前开会。", "REPORTED", "VERIFY_SUBJECT"),
    ("根据我的要求“必须十点前开会”。", "REPORTED", "VERIFY_SUBJECT"),
])
def test_clock_bound_distinguishes_self_basis_from_report(tmp_path, text, epistemic, reason):
    hub = create_conversation_root(tmp_path)
    view = invoke(hub, "start", {"question": text}, release=True)
    turn = view["semantic"]["turns"][-1]
    [frame] = turn["frames"]
    assert frame["clock"]["local_time"] == "10:00"
    assert frame["clock"]["source"] == "十点前"
    assert frame["epistemic"] == epistemic
    assert [item["reason"] for item in turn["obligations"]] == [reason]
    assert view["claims"] == []


@pytest.mark.parametrize(("text", "time", "status", "reason"), [
    ("主持人说为我安排的话，必须十点前开会。", "10:00", "REPORTED", "VERIFY_SUBJECT"),
    ("主持人说场地开放的话，必须十点前开会。", "10:00", "REPORTED", "VERIFY_SUBJECT"),
    ("主持人说为我安排的话，但我要求必须十一点前开会。", "11:00", "ASSERTED", "VERIFY_BOUND"),
    ("主持人说为我安排的话。必须十点前开会。", "10:00", "ASSERTED", "VERIFY_BOUND"),
    ("主持人说会通知我，必须十点前开会。", "10:00", "ASSERTED", "VERIFY_BOUND"),
])
def test_reported_schedule_clock_respects_clause_scope(tmp_path, text, time, status, reason):
    hub = create_conversation_root(tmp_path)
    view = invoke(hub, "start", {"question": text}, release=True)
    turn = view["semantic"]["turns"][-1]
    [frame] = [item for item in turn["frames"] if item.get("clock")]
    assert frame["clock"]["local_time"] == time
    assert frame["epistemic"] == status
    assert [item["reason"] for item in turn["obligations"] if item["source"] == frame["source"]] == [reason]
    assert view["claims"] == []


@pytest.mark.parametrize(("text", "expected"), [
    ("🗓️ ０９：３０开始检修。", [("０９：３０", "09:30")]),
    ("配比9:05，9:05开始搅拌。", [("9:05", "09:05")]),
    ("维护窗口九点到10:30。", [("九点", "09:00"), ("10:30", "10:30")]),
    ("必须11:45前签到。", [("11:45前", "11:45")]),
    ("按9:05掺入后开始搅拌。", []),
    ("版本09:30已归档。", []),
    ("片段00:09:30开始播放。", []),
    ("09:60开始检修。", []),
])
def test_colon_clock_candidates_preserve_local_evidence(tmp_path, text, expected):
    hub = create_conversation_root(tmp_path)
    view = invoke(hub, "start", {"question": text}, release=True)
    turn = view["semantic"]["turns"][-1]
    clocks = [item for item in turn["candidates"] if item["kind"] == "clock"]
    assert [(item["source"], item["local_time"]) for item in clocks] == expected
    assert turn["span_encoding"] == "unicode_code_points"
    for item in clocks:
        span = item["span"]
        assert text[span["start"]:span["end"]] == item["source"]
        assert item["authority"] == "NONE"
    if text.startswith("配比"):
        assert clocks[0]["span"]["start"] == text.rindex("9:05")
    if text.startswith("必须"):
        assert clocks[0]["edge"] == "前"
    assert view["claims"] == []


@pytest.mark.parametrize(("prefix", "clock_source", "expected_subject"), [
    ("必须", "11:45前", ""),
    ("必须", "１１：４５前", ""),
    ("方案甲：必须", "11:45前", "方案甲"),
])
def test_colon_clock_deadline_preserves_subject_and_obligation(tmp_path, prefix, clock_source, expected_subject):
    text = prefix + clock_source + "签到。"
    hub = create_conversation_root(tmp_path)
    view = invoke(hub, "start", {"question": text}, release=True)
    turn = view["semantic"]["turns"][-1]
    [frame] = turn["frames"]
    assert frame["subject"] == expected_subject
    assert frame["operator"] == "<"
    assert frame["clock"]["local_time"] == "11:45"
    assert frame["clock"]["source"] == clock_source
    assert [item["reason"] for item in turn["obligations"]] == ([] if expected_subject else ["VERIFY_BOUND"])
    assert [item["label"] for item in view["options"]] == ([expected_subject] if expected_subject else [])
    assert view["claims"] == []
