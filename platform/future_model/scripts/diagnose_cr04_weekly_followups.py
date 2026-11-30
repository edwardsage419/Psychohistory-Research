"""Check whether a following user qualification still permits an older weekly draft."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from psychohistory.decision_semantics import source_anchor


HOURS = "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。"
BOUND = "每周最多十小时。"
_QUALIFIER = re.compile(
    r"(?P<reference>这项每周工时上限|这项每周工时下限|这个上限|这个限制|这)\s*"
    r"(?:(?P<example>只是(?:个|一个)?(?:例子|示例))|(?P<rejection>(?:也)?(?:不行|不合适|不能接受)))[。！!]?"
)
_EXPLICIT = {"这项每周工时上限": "hours_max", "这项每周工时下限": "hours_min"}


def weekly_followup_candidate(text, raw, prior_text, prior_turn, claims):
    """Locate one preceding source eligible for a descriptive status distinction."""
    statement = _QUALIFIER.fullmatch(text.strip())
    if statement is None or sha256(text.encode()).hexdigest() != raw["raw_sha256"]:
        return None
    previous = prior_turn["raw_turn"]
    if (previous["session_instance"] != raw["session_instance"]
            or previous["authority_generation"] != raw["authority_generation"]
            or sha256(prior_text.encode()).hexdigest() != previous["raw_sha256"]):
        return None
    explicit = _EXPLICIT.get(statement["reference"])
    aligned = {(item["field"], item["source"]): item for item in claims
               if item["field"] in {"hours_max", "hours_min"} and item["unit"] == "hours/week"
               and item["kind"] in {"constraint", "strict_constraint"}
               and item["status"] in {"PROVISIONAL", "USER_CONFIRMED"}
               and item["source_revision"] == previous["revision"]}
    candidates = []
    for item in prior_turn["obligations"]:
        source = item["source"]
        span = item["span"]
        bound = aligned.get((item["field"], source))
        if (bound and item["hard"] and not item["condition"] and not item["reference"]
                and prior_text[span["start"]:span["end"]] == source
                and (item["field"] == explicit if explicit else prior_text.strip().rstrip("。！!").strip() == source)):
            candidates.append({**source_anchor(source, span["start"], previous["raw_sha256"]),
                               "revision": previous["revision"], "claim_id": bound["id"], "claim_status": bound["status"]})
    if len(candidates) != 1:
        return None
    [prior] = candidates
    offset = len(text) - len(text.lstrip())
    return {"prior": prior, "qualification": source_anchor(statement[0], offset, raw["raw_sha256"]),
            "kind": "EXAMPLE" if statement["example"] else "REJECTED", "authority": "NONE"}


def replay(hub, earlier, followup, *, prior_confirmed=False):
    initial = call(hub, "start", question=HOURS)
    before = call(hub, "turn", initial, text=earlier)
    if prior_confirmed:
        before = call(hub, "confirm", before, accept_context=True,
                      claim_ids=[item["id"] for item in before["claims"]], option_ids=[item["id"] for item in before["options"]])
    after = call(hub, "turn", before, text=followup)
    turns = after["semantic"]["turns"]
    link = weekly_followup_candidate(followup, turns[-1]["raw_turn"], earlier, turns[-2], before["claims"])
    accepted = call(hub, "confirm", after, accept_context=True,
                    claim_ids=[item["id"] for item in after["claims"] if item["status"] == "PROVISIONAL"],
                    option_ids=[item["id"] for item in after["options"]])
    screening = {item["label"]: item["status"] for item in (accepted["analysis"] or {}).get("feasibility", ())}
    claims = [[item["field"], item["status"]] for item in after["claims"] if item["field"] in {"hours_min", "hours_max", "cost_max"}]
    call(hub, "end", accepted)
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
    for name in ("example", "rejected", "confirmed_example"):
        assert rows[name]["native_screening_after_generic_confirmation"] == {"A": "ACCEPT", "B": "REJECT"}, name
    print(json.dumps({"model_sha256": DIGEST, "fixtures": rows}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
