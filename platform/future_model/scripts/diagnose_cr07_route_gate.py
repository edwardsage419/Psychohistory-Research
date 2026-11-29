"""Compare option-specific route evidence with the existing full-decision gate."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root


def run(root):
    hub = create_conversation_root(root)
    state = call(hub, "start", question=(
        "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。"
    ))
    state = call(hub, "confirm", state, claim_ids=[item["id"] for item in state["claims"]],
                 option_ids=[item["id"] for item in state["options"]], accept_context=True)
    assert state["analysis"] is not None
    state = call(hub, "turn", state, text="周末任何一套都必须离车站步行十分钟以内。")
    [frame] = state["semantic"]["turns"][-1]["frames"]
    state = call(hub, "confirm_destination_bound", state, candidate_id=frame["id"], confirmed=True)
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
            raise AssertionError("Descriptive route data unexpectedly cleared the save gate")
        return {"route_statuses": statuses, "full_analysis": False, "save": "REFUSED",
                "blockers": [item["reason"] for item in view["semantic"]["blocking_obligations"]]}

    pending = summary(state, [])
    a, b = observation("8", "9"), observation("11", "12")
    state = record(state, option_a, a)
    claim_a = state["claims"][-1]["id"]
    state = record(state, option_b, b)
    claim_b = state["claims"][-1]["id"]
    references = [(option_a, a, claim_a), (option_b, b, claim_b)]
    full_coverage = summary(state, references)
    assert full_coverage["route_statuses"] == ["CERTAIN_PASS", "CERTAIN_FAIL"]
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
    assert not hub.records.list(epoch)
    return {"pending": pending, "covered": full_coverage, "superseded_reference": stale,
            "corrected": corrected, "withdrawn": withdrawn}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
