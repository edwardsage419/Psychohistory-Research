"""Verify route data survives the existing snapshot codec without bypassing native admission."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from test_decision_records import snapshot


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory))
        state = call(hub, "start", question="工作日必须离车站步行十五分钟以内。周末必须离车站步行十分钟以内。")
        for frame in state["semantic"]["turns"][-1]["frames"]:
            state = call(hub, "confirm_destination_bound", state, candidate_id=frame["id"], confirmed=True)
        epoch = hub.records.grant()["epoch"]
        try:
            call(hub, "save", state, epoch=epoch, save_confirmed=True)
        except ValueError as exc:
            assert "完成当前分析" in str(exc)
        else:
            raise AssertionError("A route-only session unexpectedly passed full-analysis save")
        assert not hub.records.list(epoch)

        # Use a standalone codec fixture; do not construct a native analysis from route facts.
        fixture, analysis = snapshot()
        initial_claims = state["claims"]
        analysis["conversation"] = {"confirmed_sources": initial_claims}
        first = hub.records.save(epoch, fixture, analysis)
        decision_id = first["decision_id"]
        [restored] = hub.records.get(epoch, decision_id)["snapshots"]
        assert restored["analysis"]["conversation"]["confirmed_sources"] == initial_claims
        state = call(hub, "turn", state, text="周末车站的步行上限改为十二分钟。")
        [change] = state["semantic"]["turns"][-1]["destination_edit_candidates"]
        state = call(hub, "confirm_destination_bound", state, confirmed=True,
                     candidate_id=change["destination"]["id"], prior_claim_id=state["claims"][1]["id"])
        state = call(hub, "withdraw_evidence", state, confirmed=True, claim_ids=[state["claims"][-1]["id"]])
        fixture, analysis = snapshot(decision_id, 2)
        analysis["conversation"] = {"confirmed_sources": [claim for claim in state["claims"]
                                                         if claim["status"] == "USER_CONFIRMED"],
                                    "evidence_history": state["claims"]}
        hub.records.save(epoch, fixture, analysis)
        latest = hub.records.get(epoch, decision_id)["snapshots"][-1]["analysis"]["conversation"]
        assert latest["evidence_history"] == state["claims"]
        assert [item["value"] for item in latest["confirmed_sources"]] == ["15"]
        print(json.dumps({"native_save_blocked": True, "codec_preserved_route_identities": True,
                          "confirmed_minutes_after_withdrawal": ["15"],
                          "codec_history_statuses": [item["status"] for item in latest["evidence_history"]]},
                         indent=2))


if __name__ == "__main__":
    main()
