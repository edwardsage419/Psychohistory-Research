import json

import pytest

from psychohistory.decision_conversation_api import create_conversation_root, invoke


def test_open_subject_is_recalled_from_latest_authorized_local_snapshot(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **data):
        if view:
            data.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, data, release=True)

    start = call("start", question="我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。")
    view = call("turn", start, text="记录青榆棚的保温层厚度为2米。")
    view = call("confirm", view, claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                option_ids=[item["id"] for item in view["options"]], accept_context=True)
    epoch = hub.records.grant()["epoch"]
    snapshot = call("save", view, epoch=epoch, save_confirmed=True)
    second = call("start", question="我想再看看青榆棚的维护。")
    fields = {"epoch": epoch, "decision_id": snapshot["decision_id"], "text": "查前次记录的青榆棚的保温层厚度。"}
    with pytest.raises(PermissionError):
        call("recall_open_quantity", second, **fields)
    recalled = call("recall_open_quantity", second, confirmed=True, **fields)
    assert recalled["status"] == "HISTORICAL_READBACK"
    assert (recalled["values"][0]["value"], recalled["values"][0]["unit"]) == ("2", "meter")
    assert recalled["authority"] == "NONE"
    updated = call("turn", second, text="把青榆棚的保温层厚度改为3米。")
    assert not any(item["kind"] == "revision" for item in updated["claims"])
    hub.records.revoke(epoch)
    with pytest.raises(PermissionError):
        call("recall_open_quantity", updated, confirmed=True, **fields)


def test_unmodeled_route_obligation_does_not_pass_save_gate(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **data):
        if view:
            data.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, data, release=True)

    view = call("start", question="我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。")
    view = call("confirm", view, claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                option_ids=[item["id"] for item in view["options"]], accept_context=True)
    view = call("turn", view, text="工作日必须离车站步行十五分钟以内。周末必须离车站步行十分钟以内。")
    weekday, weekend = view["semantic"]["turns"][-1]["frames"]
    for frame in (weekday, weekend):
        view = call("confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)

    epoch = hub.records.grant()["epoch"]
    assert view["analysis"] is None
    with pytest.raises(ValueError, match="完成当前分析"):
        call("save", view, epoch=epoch, save_confirmed=True)
    assert hub.records.list(epoch) == []


def test_restore_preserves_only_live_open_source_readback(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **data):
        if view:
            data.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, data, release=True)

    owner = call("start", question="我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。")
    first, second = "11月12日09:30的设备交接", "11月12日15：30的设备交接"
    for subject, value in ((first, 15), (second, 21)):
        owner = call("turn", owner, text=f"记录「{subject}」的「实测耗时」为{value}分钟。")
    owner = call("confirm", owner, claim_ids=[item["id"] for item in owner["claims"]],
                 option_ids=[item["id"] for item in owner["options"]], accept_context=True)
    epoch = hub.records.grant()["epoch"]
    decision_id = call("save", owner, epoch=epoch, save_confirmed=True)["decision_id"]
    old_backup = hub.records.export(epoch)
    [withdrawn] = [item["id"] for item in owner["claims"] if item["subject"] == first]
    owner = call("withdraw_evidence", owner, claim_ids=[withdrawn], confirmed=True)
    call("save", owner, epoch=epoch, save_confirmed=True)
    backup = hub.records.export(epoch)
    assert backup["backup_version"] == "1.4.0"
    assert not hub.records.restore(epoch, old_backup)["eligible"]

    database = hub.records.root / "records.sqlite3"
    database.rename(tmp_path / "original.sqlite3")
    hub = create_conversation_root(tmp_path)
    preview = hub.records.restore(epoch, backup)
    assert preview["eligible"] and preview["isolated"] and not database.exists()
    assert hub.records.restore(epoch, backup, confirm=True)["decision_count"] == 1
    latest = hub.records.get(epoch, decision_id)["snapshots"][-1]
    assert latest["analysis"] is None and latest["analysis_status"] == "RECOMPUTE_REQUIRED"
    assert "open_quantity_sources" not in latest

    reader = call("start", question="我想核对交接。")

    def recall(subject, *, confirmed=True):
        return call("recall_open_quantity", reader, epoch=epoch, decision_id=decision_id,
                    confirmed=confirmed, text=f"查前次记录的「{subject}」的「实测耗时」。")

    with pytest.raises(PermissionError):
        recall(second, confirmed=False)
    assert recall(first)["status"] == "NO_CONFIRMED_MATCH"
    assert recall("15：30的设备交接")["status"] == "NO_CONFIRMED_MATCH"
    surviving = recall(second)
    assert surviving["record_revision"] == 2
    assert surviving["status"] == "HISTORICAL_READBACK" and surviving["authority"] == "NONE"
    assert [item["value"] for item in surviving["values"]] == ["21"]

    second_backup = hub.records.export(epoch)
    payload = json.loads(second_backup["payload"])
    [decision] = payload["decisions"]
    assert payload["coverage"]["open_quantity_sources"] and not payload["coverage"]["analysis"]
    assert [item["subject"] for item in decision["snapshots"][-1]["open_quantity_sources"]] == [second]
    tampered = {**second_backup, "payload": second_backup["payload"].replace(second, first)}
    assert tampered["payload"] != second_backup["payload"]
    assert not hub.records.restore(epoch, tampered)["eligible"]
    database.rename(tmp_path / "first-restore.sqlite3")
    hub = create_conversation_root(tmp_path)
    assert hub.records.restore(epoch, second_backup, confirm=True)["decision_count"] == 1
    reader = call("start", question="我想核对交接。")
    assert recall(second) == surviving
    assert recall(first)["status"] == "NO_CONFIRMED_MATCH"
    hub.records.revoke(epoch)
    with pytest.raises(PermissionError):
        recall(second)
