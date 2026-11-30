"""Check whether a following user qualification still permits an older weekly draft."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from psychohistory.decision_counted_windows import weekly_followup_candidate


HOURS = "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。"
BOUND = "每周最多十小时。"


def replay(hub, earlier, followup, *, prior_confirmed=False):
    initial = call(hub, "start", question=HOURS)
    before = call(hub, "turn", initial, text=earlier)
    if prior_confirmed:
        before = call(hub, "confirm", before, accept_context=True,
                      claim_ids=[item["id"] for item in before["claims"]], option_ids=[item["id"] for item in before["options"]])
    after = call(hub, "turn", before, text=followup)
    turns = after["semantic"]["turns"]
    prior_texts = [item["text"] for item in before["dialogue"] if item["role"] == "user"]
    link = weekly_followup_candidate(followup, turns[-1]["raw_turn"], prior_texts, turns[:-1], before["claims"])
    accepted = call(hub, "confirm", after, accept_context=True,
                    claim_ids=[item["id"] for item in after["claims"] if item["status"] == "PROVISIONAL"],
                    option_ids=[item["id"] for item in after["options"]])
    screening = {item["label"]: item["status"] for item in (accepted["analysis"] or {}).get("feasibility", ())}
    claims = [[item["field"], item["status"]] for item in after["claims"] if item["field"] in {"hours_min", "hours_max", "cost_max"}]
    call(hub, "end", accepted)
    if (disposition := turns[-1].get("weekly_limit_disposition")):
        assert disposition == link
    if (withdrawal := turns[-1].get("weekly_limit_withdrawal_review")):
        assert withdrawal == link
    if link:
        link["prior"].pop("claim_id")
    return {"author_link": link, "prior_after_followup": claims, "native_screening_after_generic_confirmation": screening}


def main():
    fixtures = {
        "example": (BOUND, "这只是个例子。", False, "EXAMPLE"),
        "rejected": (BOUND, "这也不行。", False, "REJECTED"),
        "confirmed_example": (BOUND, "这只是一个例子。", True, "EXAMPLE"),
        "confirmed_rejected": (BOUND, "这个上限不能接受。", True, "REJECTED"),
        "explicit_with_budget": (BOUND + "另有500元预算。", "这项每周工时上限只是个例子。", False, "EXAMPLE"),
        "ambiguous_with_budget": (BOUND + "另有500元预算。", "这只是个例子。", False, None),
        "reported": (BOUND, "同事说这只是个例子。", False, None),
        "conditional": (BOUND, "如果下周出差，这也不行。", False, None),
        "question": (BOUND, "这个上限不行吗？", False, None),
        "two_hours_bounds": (BOUND + "每周至少五小时。", "这只是个例子。", False, None),
        "mixed_current": (BOUND, "这只是个例子。另有500元预算。", False, None),
        "ordinary_ack": (BOUND, "对。", False, None),
        "different_metric": ("预算最多500元。", "这只是个例子。", False, None),
    }
    with TemporaryDirectory(prefix="ph-cr04-weekly-followup-") as workspace:
        hub = create_conversation_root(Path(workspace), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {name: replay(hub, before, change, prior_confirmed=confirmed)
                for name, (before, change, confirmed, _) in fixtures.items()}
    for name, (_, _, _, expected) in fixtures.items():
        actual = (rows[name]["author_link"] or {}).get("kind")
        assert actual == expected, (name, actual)
    for name in ("example", "rejected"):
        assert rows[name]["native_screening_after_generic_confirmation"] == {"A": "ACCEPT", "B": "ACCEPT"}, name
    assert not rows["confirmed_example"]["native_screening_after_generic_confirmation"]
    print(json.dumps({"model_sha256": DIGEST, "fixtures": rows}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
