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
