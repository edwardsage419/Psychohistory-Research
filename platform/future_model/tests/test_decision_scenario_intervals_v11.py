"""Author development replays for exact named score ranges on the decision path."""
import pytest

from psychohistory.decision_conversation import ConversationHub


QUESTION = (
    "我该选「方案甲」，还是「方案乙」？"
    "想看看各个情景里的效用上下界会怎样影响最坏后悔。"
    "情景平常：方案甲得8至10分，方案乙得5到6分。"
    "情景旺季：方案甲得3到4分，方案乙得9至11分。"
    "都比较未来30天，分差可比较，分数越高越好。"
)


def checked(hub, view):
    return hub.confirm(
        view["session_id"], view["revision"], session_instance=view["session_instance"], accept_context=True,
        claim_ids=[claim["id"] for claim in view["claims"] if claim["status"] == "PROVISIONAL"],
        option_ids=[option["id"] for option in view["options"]],
    )


@pytest.mark.parametrize(("season_score", "upper_worst_regret"), [("3到4分", "8"), ("4分", "7")])
def test_confirmed_named_scenario_ranges_run_native_conservative_regret(season_score, upper_worst_regret):
    hub = ConversationHub()
    question = QUESTION.replace("3到4分", season_score)
    offered = hub.start(question, release=True)
    assert offered["analysis"] is None and not offered["state"]["scenarios"]
    assert any(method["method"] == "C030@1.0.0" for method in offered["knowledge"]["methods"])
    candidates = [claim for claim in offered["claims"] if claim["field"].startswith("scenario-points:")]
    assert len(candidates) == 4 and all(claim["source"] in question and claim["evidence_kind"] == "assumption"
                                        for claim in candidates)

    view = checked(hub, offered)
    assert len(view["state"]["scenarios"]) == 2
    assert all(scenario["probability"] is None for scenario in view["state"]["scenarios"])
    options = {item["label"]: item["id"] for item in view["options"]}
    results = {item["model_id"]: item for item in view["analysis"]["methods"]}
    assert results["C029"]["status"] != "EXECUTED"
    assert results["C030"]["status"] == "EXECUTED"
    interval = results["C030"]["result"]
    assert interval["worst_regret_bounds"] == {
        options["方案甲"]: ["5", upper_worst_regret], options["方案乙"]: ["2", "5"],
    }
    assert interval["bound_type"] == "outer"
    assert interval["strict_leaders"] == []


@pytest.mark.parametrize("invalid_score", ["12到7分", "5至6元"])
def test_invalid_score_flags_unknown_and_invalidates_old_regret(invalid_score):
    hub = ConversationHub()
    reviewed = checked(hub, hub.start(QUESTION, release=True))
    turn = hub.turn(reviewed["session_id"], reviewed["revision"], f"情景平常：方案甲得{invalid_score}。",
                    session_instance=reviewed["session_instance"])
    unknown, = [claim for claim in turn["claims"] if claim["evidence_kind"] == "unknown"]
    assert unknown["subject"] == "方案甲"
    assert turn["analysis"] is None
    rechecked = checked(hub, turn)
    assert not rechecked["state"]["scenarios"]
    assert all(method["model_id"] != "C030" or method["status"] != "EXECUTED"
               for method in (rechecked["analysis"] or {}).get("methods", ()))
