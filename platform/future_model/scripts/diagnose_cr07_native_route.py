"""Verify confirmed route evidence through native decision analysis and saving."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root


def audit_restore(hub, epoch, decision_id, earlier_backup, latest_backup, verify_withdrawal):
    """Simulate content loss in the temporary store while retaining the consent ledger."""
    records = hub.records
    assert records.restore(epoch, earlier_backup)["eligible"] is False
    assert records.restore(epoch, latest_backup)["eligible"] is True
    content = records.root / "records.sqlite3"
    content.unlink()
    assert records.restore(epoch, latest_backup)["eligible"] is True
    assert not content.exists()
    assert records.restore(epoch, latest_backup, confirm=True)["decision_count"] == 1
    snapshots = records.get(epoch, decision_id)["snapshots"]
    assert all(item["analysis"] is None and item["analysis_status"] == "RECOMPUTE_REQUIRED"
               for item in snapshots)
    [route] = [item for item in snapshots[-1]["state"]["constraints"] if item["id"].startswith("talk-route-")]
    assert route["threshold"] == "10"
    verify_withdrawal()
    records.delete(epoch, decision_id)
    assert records.restore(epoch, latest_backup)["eligible"] is False
    return {"older_revision_preview": "REFUSED", "current_revision_preview_after_withdrawal": "ELIGIBLE",
            "recovery_analysis": "RECOMPUTE_REQUIRED", "saved_route_constraint_retained": True,
            "preview_after_record_deletion": "REFUSED"}


def audit_cross_session(hub, epoch, decision_id, saved_bound, earlier_backup, latest_backup):
    """Replay the existing record and live-session boundaries with a fresh session."""
    snapshot = hub.records.get(epoch, decision_id)["snapshots"][-1]
    historical = snapshot["analysis"]["conversation"]["confirmed_sources"]
    assert saved_bound in {item["id"] for item in historical}
    second = call(hub, "start", question=(
        "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗2天。我每周最多到岗2天。"
    ))
    second = call(hub, "confirm", second, claim_ids=[item["id"] for item in second["claims"]],
                  option_ids=[item["id"] for item in second["options"]], accept_context=True)
    second = call(hub, "turn", second, text="周末任何一套都必须离车站步行十分钟以内。")
    second = call(hub, "confirm", second, accept_context=True)
    assert second["analysis"] is None

    recalled = call(hub, "recall_open_quantity", second, epoch=epoch, decision_id=decision_id,
                    text="查前次记录的车站的步行上限。", confirmed=True)
    assert recalled["status"] == "NO_CONFIRMED_MATCH" and recalled["authority"] == "NONE"
    option = second["options"][0]["id"]
    checked = call(hub, "evaluate_destination_bound", second, bound_claim_id=saved_bound, option_id=option,
                   observation={"destination": "车站", "time_scope": "周末", "all_options": True,
                                "interval": {"lower": "8", "upper": "9", "unit": "minute",
                                             "kind": "fact", "source": "虚构实测"}},
                   confirmed=True)
    assert checked["status"] == "UNKNOWN" and checked["reason"] == "ROUTE_SCOPE_REQUIRED"
    try:
        hub.records.grant_resource_reuse(epoch, decision_id, confirmed=True)
    except ValueError as exc:
        assert "No confirmed resource snapshot" in str(exc)
    else:
        raise AssertionError("A route-only record unexpectedly acquired resource reuse permission")
    try:
        call(hub, "save", second, epoch=epoch, save_confirmed=True)
    except ValueError as exc:
        assert "完成当前分析" in str(exc)
    else:
        raise AssertionError("A historical route claim unexpectedly cleared the new session's save gate")
    route_args = {"epoch": epoch, "decision_id": decision_id, "claim_id": saved_bound, "confirmed": True}
    result = call(hub, "recall_saved_route", second, **route_args)
    assert result["status"] == "HISTORICAL_READBACK" and result["authority"] == "NONE"
    assert result["claim"]["value"] == "10"
    language_args = {key: route_args[key] for key in ("epoch", "decision_id", "confirmed")}

    def query_route(text, **overrides):
        return call(hub, "recall_saved_route_language", second, text=text, **{**language_args, **overrides})

    expected_text = "查前次记录的周末到车站的步行上限。"
    assert query_route(expected_text)["claim"]["id"] == saved_bound
    assert query_route("查看上次记录的周末所有方案去车站的步行上限？")["claim"]["id"] == saved_bound
    for text, status in (
        ("查前次记录的工作日到车站的步行上限。", "NO_CONFIRMED_MATCH"),
        ("查前次记录的周末到学校的步行上限。", "NO_CONFIRMED_MATCH"),
        ("查前次记录的到车站的步行上限。", "NEEDS_TIME_SCOPE"),
        ("查前次记录的周末到车站的步行上限。改为三秒。", "UNSUPPORTED_QUERY"),
    ):
        result = query_route(text)
        assert result["status"] == status and result["authority"] == "NONE" and "claim" not in result
    try:
        query_route(expected_text, confirmed=False)
    except PermissionError:
        pass
    else:
        raise AssertionError("An unconfirmed route query exposed a saved claim")
    [other_route] = [item for item in historical
                     if item["kind"] == "route_observation" and ":工作日:" in item["field"]]
    for confirmed in (False, True):
        try:
            call(hub, "withdraw_saved_route", second, **{**route_args, "confirmed": confirmed,
                                                        "claim_id": saved_bound if not confirmed else "0" * 32})
        except (PermissionError, ValueError):
            pass
        else:
            raise AssertionError("Unconfirmed or unknown saved route was withdrawn")
    assert call(hub, "recall_saved_route", second, **route_args)["status"] == "HISTORICAL_READBACK"
    for _ in range(2):
        assert call(hub, "withdraw_saved_route", second, **route_args)["status"] == "WITHDRAWN"
    assert call(hub, "recall_saved_route", second, **{**route_args, "claim_id": other_route["id"]})[
        "status"] == "HISTORICAL_READBACK"

    def verify_withdrawal():
        assert call(hub, "recall_saved_route", second, **route_args) == {
            "status": "WITHDRAWN", "authority": "NONE", "record_id": decision_id,
            "record_revision": 3, "session_instance": second["session_instance"], "revision": second["revision"],
        }

    verify_withdrawal()
    assert query_route(expected_text)["status"] == "WITHDRAWN"

    def verify_after_restore():
        verify_withdrawal()
        result = query_route(expected_text)
        assert result["status"] == "WITHDRAWN" and "claim" not in result
        remaining = call(hub, "recall_saved_route", second, **{**route_args, "claim_id": other_route["id"]})
        assert remaining["status"] == "HISTORICAL_READBACK" and remaining["authority"] == "NONE"

    recovery = audit_restore(hub, epoch, decision_id, earlier_backup, latest_backup, verify_after_restore)
    try:
        call(hub, "recall_saved_route", second, **route_args)
    except KeyError:
        pass
    else:
        raise AssertionError("Deleted record still permitted route readback")
    hub.records.revoke(epoch)
    try:
        query_route(expected_text)
    except PermissionError:
        pass
    else:
        raise AssertionError("The revoked record epoch still permitted historical readback")
    return {"snapshot_readback": "HISTORICAL_ONLY", "new_session_route": checked["status"],
            "open_quantity_recall": recalled["status"], "save": "REFUSED",
            "old_epoch_readback": "REFUSED", "durable_route_withdrawal": "WITHDRAWN", "restore": recovery,
            "language_query_after_restore": "WITHDRAWN", "active_observation_after_restore": "HISTORICAL_READBACK"}


def run(root, *, candidate_model=None, candidate_sha256=None):
    hub = create_conversation_root(root, candidate_model=candidate_model, candidate_sha256=candidate_sha256)
    state = call(hub, "start", question=(
        "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗2天。我每周最多到岗2天。"
    ))
    state = call(hub, "confirm", state, claim_ids=[item["id"] for item in state["claims"]],
                 option_ids=[item["id"] for item in state["options"]], accept_context=True)
    assert state["analysis"] is not None
    state = call(hub, "turn", state, text="周末任何一套都必须离车站步行十分钟以内。")
    [frame] = state["semantic"]["turns"][-1]["frames"]
    state = call(hub, "confirm_destination_bound", state, candidate_id=frame["id"], confirmed=True)
    state = call(hub, "confirm", state, accept_context=True)
    [bound] = [item for item in state["claims"] if item["kind"] == "route_bound"]
    option_a, option_b = [item["id"] for item in state["options"]]
    epoch = hub.records.grant()["epoch"]

    def observation(lo, hi):
        return {"destination": "车站", "time_scope": "周末", "all_options": True,
                "interval": {"lower": lo, "upper": hi, "unit": "minute", "kind": "fact", "source": "虚构实测"}}

    def record(view, option, observed, prior=None):
        return call(hub, "record_destination_observation", view, option_id=option,
                    observation=observed, confirmed=True, prior_claim_id=prior)

    def summary(view, linked):
        statuses = []
        for option, observed, claim in linked:
            result = call(hub, "evaluate_destination_bound", view, option_id=option, bound_claim_id=bound["id"],
                          observation=observed, observation_claim_id=claim, confirmed=True)
            assert result["authority"] == "NONE"
            statuses.append(result["status"])
        assert view["analysis"] is None
        try:
            call(hub, "save", view, epoch=epoch, save_confirmed=True)
        except ValueError as exc:
            assert "完成当前分析" in str(exc)
        else:
            raise AssertionError("Incomplete route evidence unexpectedly cleared the save gate")
        return {"route_statuses": statuses, "full_analysis": False, "save": "REFUSED",
                "blockers": [item["reason"] for item in view["semantic"]["blocking_obligations"]]}

    pending = summary(state, [])
    a, b = observation("8", "9"), observation("11", "12")
    state = record(state, option_a, a)
    claim_a = state["claims"][-1]["id"]
    wrong_scope = record(state, option_b, {**b, "time_scope": "工作日"})
    summary(wrong_scope, [])
    state = record(wrong_scope, option_b, b)
    claim_b = state["claims"][-1]["id"]
    assert [item["status"] for item in state["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    references = [(option_a, a, claim_a), (option_b, b, claim_b)]
    full_coverage = [item["status"] for item in state["analysis"]["feasibility"]]
    call(hub, "save", state, epoch=epoch, save_confirmed=True)
    assert len(hub.records.list(epoch)) == 1
    earlier_backup = hub.records.export(epoch)
    replacement = observation("9", "11")
    state = record(state, option_a, replacement, claim_a)
    replacement_id = state["claims"][-1]["id"]
    stale = summary(state, references)
    assert stale["route_statuses"] == ["UNKNOWN", "CERTAIN_FAIL"]
    current = [(option_a, replacement, replacement_id), references[1]]
    corrected = summary(state, current)
    assert corrected["route_statuses"] == ["POSSIBLE", "CERTAIN_FAIL"]
    state = call(hub, "withdraw_evidence", state, confirmed=True, claim_ids=[replacement_id])
    withdrawn = summary(state, current)
    assert withdrawn["route_statuses"] == ["UNKNOWN", "CERTAIN_FAIL"]
    restored = record(state, option_a, observation("7", "10"))
    assert restored["analysis"] is not None
    def revise(view, prior, minutes):
        changed = call(hub, "turn", view, text=f"周末车站的步行上限改为{minutes}分钟。")
        [edit] = changed["semantic"]["turns"][-1]["destination_edit_candidates"]
        changed = call(hub, "confirm", changed, accept_context=True)
        summary(changed, [])
        return call(hub, "confirm_destination_bound", changed, candidate_id=edit["destination"]["id"],
                    prior_claim_id=prior, confirmed=True)

    revised = revise(restored, bound["id"], "十二")
    assert [item["status"] for item in revised["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
    revised_id = revised["claims"][-1]["id"]
    try:
        call(hub, "save", restored, epoch=epoch, save_confirmed=True)
    except ValueError as exc:
        assert "此会话已更新" in str(exc)
    else:
        raise AssertionError("A stale native route result was saved")
    saved = call(hub, "save", revised, epoch=epoch, save_confirmed=True)
    original_snapshot, revised_snapshot = hub.records.get(epoch, saved["decision_id"])["snapshots"]
    original_sources = original_snapshot["analysis"]["conversation"]["confirmed_sources"]
    revised_sources = revised_snapshot["analysis"]["conversation"]["confirmed_sources"]
    assert bound["id"] in {claim["id"] for claim in original_sources}
    assert {claim["id"] for claim in revised_sources if claim["field"] == bound["field"]} == {revised_id}
    revised = revise(revised, revised_id, "十")
    assert [item["status"] for item in revised["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    revised_id = revised["claims"][-1]["id"]
    latest = call(hub, "save", revised, epoch=epoch, save_confirmed=True)
    latest_backup = hub.records.export(epoch)
    unrelated = call(hub, "turn", revised, text="必须拿到单位盖章。周末任何一套都必须离车站步行十分钟以内。")
    unrelated = call(hub, "confirm", unrelated, accept_context=True)
    summary(unrelated, [])
    assert {item["source"] for item in unrelated["semantic"]["blocking_obligations"]} == {
        "必须拿到单位盖章", "周末任何一套都必须离车站步行十分钟以内",
    }
    withdrawn_bound = call(hub, "withdraw_evidence", unrelated, confirmed=True, claim_ids=[revised_id])
    summary(withdrawn_bound, [])
    assert sum("车站" in item["source"] for item in withdrawn_bound["semantic"]["blocking_obligations"]) == 4
    assert len(hub.records.list(epoch)) == 1
    cross_session = audit_cross_session(hub, epoch, latest["decision_id"], revised_id, earlier_backup, latest_backup)
    return {"cross_session": cross_session, "pending": pending, "wrong_scope": "REFUSED", "covered": full_coverage, "save_with_coverage": "SAVED",
            "unrelated_obligation": "REFUSED", "revised_bound": ["ACCEPT", "ACCEPT"], "revised_snapshot_saved": True, "withdrawn_bound": "REFUSED", "superseded_reference": stale,
            "corrected": corrected, "withdrawn": withdrawn}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-model", type=Path)
    parser.add_argument("--candidate-sha256")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory), candidate_model=args.candidate_model, candidate_sha256=args.candidate_sha256), indent=2))
