"""Exercise authorized local snapshot readback through native conversation operations."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call as invoke_local, create_conversation_root


def run(root):
    hub = create_conversation_root(root)
    def call(action, state=None, **fields):
        return invoke_local(hub, action, state, **fields)

    owner = call("start", question="我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。")
    owner = call("turn", owner, text="记录青榆棚的保温层厚度为2米。")
    owner = call("confirm", owner,
                 claim_ids=[item["id"] for item in owner["claims"] if item["status"] == "PROVISIONAL"],
                 option_ids=[item["id"] for item in owner["options"]], accept_context=True)
    epoch = hub.records.grant()["epoch"]
    first = call("save", owner, epoch=epoch, save_confirmed=True)
    reader = call("start", question="我想再看看青榆棚的维护。")
    fields = {"epoch": epoch, "decision_id": first["decision_id"], "text": "查前次记录的青榆棚的保温层厚度。"}

    def recall(view, **overrides):
        return call("recall_open_quantity", view, **{**fields, "confirmed": True, **overrides})

    def current():
        response = recall(reader)
        assert response["authority"] == "NONE"
        return {"revision": response["record_revision"], "status": response["status"],
                "values": [item["value"] for item in response["values"]]}

    evidence = {"initial": current()}
    owner = call("turn", owner, text="把青榆棚的保温层厚度改为3米。")
    pending = [item for item in owner["claims"] if item["kind"] == "revision"]
    assert len(pending) == 1 and pending[0]["prior_ids"]
    evidence["pending"] = current()
    owner = call("turn", owner, text="对。")
    evidence["confirmed_unsaved"] = current()
    call("save", owner, epoch=epoch, save_confirmed=True)
    evidence["confirmed_saved"] = current()
    old_backup = hub.records.export(epoch)
    owner = call("withdraw_evidence", owner, claim_ids=[pending[0]["id"]], confirmed=True)
    evidence["withdrawn_unsaved"] = current()
    call("save", owner, epoch=epoch, save_confirmed=True)
    evidence["withdrawn_saved"] = current()
    evidence["old_backup_eligible"] = hub.records.restore(epoch, old_backup)["eligible"]
    stale = reader
    reader = call("turn", reader, text="我还想核对这份记录。")
    rejected = []
    for name, view, arguments, error in (
        ("stale_reader", stale, {}, ValueError),
        ("missing_read_confirmation", reader, {"confirmed": False}, PermissionError),
        ("wrong_object", reader, {"text": "查前次记录的远杉棚的保温层厚度。"}, None),
    ):
        try:
            response = recall(view, **arguments)
        except (ValueError, PermissionError) as exc:
            assert error and isinstance(exc, error), name
            rejected.append(name)
        else:
            assert error is None and response["status"] == "NO_CONFIRMED_MATCH", name
            evidence[name] = response["status"]
    hub.records.revoke(epoch)
    try:
        recall(reader)
    except PermissionError:
        rejected.append("revoked_grant")
    else:
        raise AssertionError("Revoked grant allowed readback")
    evidence["rejected"] = rejected
    for name, revision, values in (
        ("initial", 1, ["2"]),
        ("pending", 1, ["2"]),
        ("confirmed_unsaved", 1, ["2"]),
        ("confirmed_saved", 2, ["3"]),
        ("withdrawn_unsaved", 2, ["3"]),
        ("withdrawn_saved", 3, []),
    ):
        status = "HISTORICAL_READBACK" if values else "NO_CONFIRMED_MATCH"
        assert evidence[name] == {"revision": revision, "status": status, "values": values}, name
    assert not evidence["old_backup_eligible"]
    assert rejected == ["stale_reader", "missing_read_confirmation", "revoked_grant"]
    return evidence


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
