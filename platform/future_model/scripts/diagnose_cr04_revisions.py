"""Trace public revision stages without changing the public scorer or its outcomes."""
import argparse
from itertools import groupby
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from psychohistory.decision_conversation_api import create_conversation_root, invoke

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5"


def call(hub, action, state=None, **body):
    if state:
        body.update({key: state[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, action, body, release=True)


def replay(hub, episode):
    state = None
    for turn in episode:
        prior = {claim["id"]: claim for claim in state["claims"]} if state else {}
        state = (call(hub, "turn", state, text=turn["text"]) if state else
                 call(hub, "start", question=turn["text"]))
        annotations = [ann for ann in turn["annotations"] if ann["revision_operation"]]
        if not annotations:
            continue
        latest = state["semantic"]["turns"][-1]
        claims = [claim for claim in state["claims"] if claim["id"] not in prior]
        yield {
            "turn": turn["id"],
            "scorer_marker": [ann["source_candidates"]["edit_marker_anchor"] for ann in annotations],
            "scorer_link": [ann["revision_link_present"] for ann in annotations],
            "prior_claims": [[item["kind"], item["field"], item["status"]] for item in prior.values()],
            "edits": [{key: edit[key] for key in ("operation", "status", "needs_target", "needs_value", "requires")
                       if key in edit} for edit in latest["edits"]],
            "new_revisions": [[claim["field"], claim["status"], bool(claim["prior_ids"]), bool(claim["supersedes"])]
                              for claim in claims if claim["kind"] == "revision"],
            "analysis": bool(state["analysis"]),
        }
    if state:
        call(hub, "end", state)


def confirmed_control(hub):
    state = call(hub, "start", question="步行最多二十分钟。")
    [original] = state["claims"]
    state = call(hub, "confirm", state, claim_ids=[original["id"]])
    state = call(hub, "turn", state, text="步行上限改为十二分钟，其他条件保留。")
    [proposed] = [claim for claim in state["claims"] if claim["kind"] == "revision"]
    before = {"linked": proposed["prior_ids"] == [original["id"]],
              "status": proposed["status"], "value": proposed["value"]}
    state = call(hub, "turn", state, text="对。")
    accepted = next(claim for claim in state["claims"] if claim["id"] == proposed["id"])
    result = {"before": before, "after": {"status": accepted["status"],
              "supersedes": accepted["supersedes"] == original["id"], "analysis": bool(state["analysis"])}}
    call(hub, "end", state)
    return result


def antecedent_controls(hub):
    phrases = (
        "步行最多十五分钟。",
        "离车站步行十五分钟以内。",
        "必须离车站步行十五分钟以内。",
        "任何一套都必须离车站步行十五分钟以内。",
        "看中东边和西边两套房。任何一套都必须离车站步行十五分钟以内。",
        "看中东边和西边两套房。步行最多十五分钟。",
    )
    cases = []
    for text in phrases:
        state = call(hub, "start", question=text)
        latest = state["semantic"]["turns"][-1]
        cases.append({
            "text": text,
            "claims": [{key: claim[key] for key in ("kind", "field", "value")} for claim in state["claims"]],
            "obligations": [{key: item[key] for key in ("field", "source")} for item in latest["obligations"]],
        })
        call(hub, "end", state)
    return cases


def confirmed_scope_probe(hub, turns):
    """Check whether confirming S13's real antecedent repairs scope narrowing."""
    initial, change = [turn for turn in turns if turn["id"].split(".")[0] == "S13"]
    state = call(hub, "start", question=initial["text"])
    [original] = [claim for claim in state["claims"] if claim["field"] == "accuracy_min"]
    state = call(hub, "confirm", state, claim_ids=[original["id"]])
    state = call(hub, "turn", state, text=change["text"])
    latest = state["semantic"]["turns"][-1]
    [current] = [claim for claim in state["claims"] if claim["id"] == original["id"]]
    result = {"turn": change["id"], "original_status": current["status"],
              "edits": [edit["operation"] for edit in latest["edits"]],
              "scope_candidates": [{key: item[key]["source"] for key in ("metric", "included", "excluded")}
                                   for item in latest.get("scope_narrowing_candidates", ())],
              "obligations": [item["reason"] for item in latest["obligations"]],
              "analysis": bool(state["analysis"])}
    call(hub, "end", state)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_receipt", type=Path)
    parser.add_argument("--confirmed-scope-probe", action="store_true")
    args = parser.parse_args()
    turns = json.loads(args.public_receipt.read_text())["turns"]
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        traces = [trace for _, episode in groupby(turns, key=lambda turn: turn["id"].split(".")[0])
                  for trace in replay(hub, episode)]
        control = confirmed_control(hub)
        antecedents = antecedent_controls(hub)
        payload = {"public": traces, "confirmed_control": control, "antecedents": antecedents}
        if args.confirmed_scope_probe:
            payload["confirmed_scope_probe"] = confirmed_scope_probe(hub, turns)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
