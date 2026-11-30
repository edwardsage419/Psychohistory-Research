"""Compare scoped currency-only clarification with a full monthly restatement."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_currency_clarification import joint_currency_candidate


CLARIFICATION = "房租加停车合计上限的币种是人民币。"


def readback(view):
    return {"claims": [[item["field"], item["value"], item["unit"], item["status"]] for item in view["claims"]],
            "blockers": [[item["source"], item["reason"]] for item in view["semantic"]["blocking_obligations"]],
            "analysis": view["analysis"] is not None}


def replay(hub, older, current, *, confirm_restatement=False):
    first, *continuations = older
    before = call(hub, "start", question=first)
    for text in continuations:
        before = call(hub, "turn", before, text=text)
    after = call(hub, "turn", before, text=current)
    latest = after["semantic"]["turns"][-1]
    previous = before["semantic"]
    texts = (item["text"] for item in before["dialogue"] if item["role"] == "user")
    proposal = joint_currency_candidate(current, latest["raw_turn"], texts, previous["turns"], previous["blocking_obligations"])
    assert latest.get("joint_currency_review") == proposal
    result = {"proposal": proposal, "native_turn": readback(after)}
    if confirm_restatement:
        [claim] = [item for item in after["claims"] if item["field"] == "rent_parking_max" and item["status"] == "PROVISIONAL"]
        after = call(hub, "confirm", after, claim_ids=[claim["id"]])
        result["native_confirmation"] = readback(after)
    call(hub, "end", after)
    return result


def main():
    [episode] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "L01"]
    first, parking = [row["text"] for row in episode["turns"]]
    controls = {
        "independent_parking_report": ((first, parking), CLARIFICATION, True),
        "independent_currency_budget": ((first + "另有500元短期预算。",), CLARIFICATION, True),
        "unqualified_currency": ((first,), "是人民币。", False),
        "rent_only": ((first,), "房租的币种是人民币。", False),
        "other_currency": ((first,), CLARIFICATION.replace("人民币", "美元"), False),
        "conditional_current": ((first,), "如果留下，" + CLARIFICATION, False),
        "reported_current": ((first,), "同事说，" + CLARIFICATION, False),
        "question_current": ((first,), CLARIFICATION.removesuffix("。") + "吗？", False),
        "two_original_bounds": ((first, "房租加停车每月最多五千。"), CLARIFICATION, False),
        "no_bound": (("房租三千六，车位待确定。",), CLARIFICATION, False),
        "no_period": (("房租加停车最多四千。",), CLARIFICATION, False),
        "other_period": (("房租加停车每年最多四千。",), CLARIFICATION, False),
        "reported_prior": (("房东说，房租加停车每月最多四千。",), CLARIFICATION, False),
        "conditional_prior": (("如果留下，房租加停车每月最多四千。",), CLARIFICATION, False),
        "other_actor_with_unfamiliar_wording": (("房主希望房租加停车每月最多四千。",), CLARIFICATION, False),
        "same_turn_example": (("房租加停车每月最多四千。这个上限只是一个例子。",), CLARIFICATION, False),
        "later_example": ((first, "这个上限只是个例子。"), CLARIFICATION, False),
        "scope_suffix": (("房租加停车每月最多四千，只到六月。",), CLARIFICATION, False),
        "prior_question": (("房租加停车每月最多四千？",), CLARIFICATION, False),
        "separated_report": (("房东说。房租加停车每月最多四千。",), CLARIFICATION, False),
        "separated_condition": (("如果继续租的话。房租加停车每月最多四千。",), CLARIFICATION, False),
        "reported_suffix": (("房租加停车每月最多四千，室友说的。",), CLARIFICATION, False),
        "new_typed_cap": ((first, "房租加停车每月最多五千元。"), CLARIFICATION, False),
        "new_cap_revision": ((first, "房租加停车总上限改为每月五千元。"), CLARIFICATION, False),
        "new_cap_paraphrase": ((first, "房租加停车合计每月上限是五千。"), CLARIFICATION, False),
        "earlier_cap_cancelled": ((first, "房租加停车每月的上限不要了。"), CLARIFICATION, False),
    }
    with TemporaryDirectory(prefix="ph-cr05-currency-followup-") as folder:
        hub = create_conversation_root(Path(folder), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        named = replay(hub, (first,), CLARIFICATION)
        assert named["proposal"]["prior"]["value"] == "4000"
        assert not named["native_turn"]["claims"] and len(named["native_turn"]["blockers"]) == 1
        full = replay(hub, (first,), "房租加停车每月最多四千元。", confirm_restatement=True)
        assert full["native_confirmation"]["claims"] == [["rent_parking_max", "4000", "yuan/month", "USER_CONFIRMED"]]
        assert full["native_confirmation"]["blockers"] == []
        probes = {name: replay(hub, past, current) for name, (past, current, _) in controls.items()}
    for name, (_, _, expected) in controls.items():
        assert bool(probes[name]["proposal"]) == expected, name
    assert not any(row["native_turn"]["analysis"] for row in [named, full, *probes.values()])
    print(json.dumps({"model_sha256": DIGEST, "named": named, "restated": full, "controls": probes},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
