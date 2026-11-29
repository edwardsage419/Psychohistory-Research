"""Trace budget disjunction attribution through the public conversation entry point."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root


BASE = "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。方案乙费用为七百元。"
ALTERNATIVE = "预算500元以内，或者提供接送"
CASES = (
    ("direct", ALTERNATIVE + "。"),
    ("first_person", "我要求" + ALTERNATIVE + "。"),
    ("known_report", "中介说" + ALTERNATIVE + "。"),
    ("open_role_report", "负责人说" + ALTERNATIVE + "。"),
    ("named_report", "小林说" + ALTERNATIVE + "。"),
    ("quoted_report", "负责人说：“" + ALTERNATIVE + "。”"),
    ("bare_quote", "“" + ALTERNATIVE + "”。"),
    ("quoted_example", "“" + ALTERNATIVE + "”只是举例。"),
    ("conditional", "如果场地远，" + ALTERNATIVE + "。"),
    ("reported_conditional", "负责人说如果场地远，" + ALTERNATIVE + "。"),
    ("first_person_reset", "负责人说" + ALTERNATIVE + "。但我要求预算600元以内。"),
    ("same_sentence_reset", "中介说" + ALTERNATIVE + "，但我要求预算600元以内。"),
    ("conjunction", "预算500元以内，而且必须提供接送。"),
    ("single_bound", "预算500元以内。"),
)
CONTINUATION_BASE = "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。方案乙费用为一千七百元。"
CONTINUATION_CASES = (
    ("grouped_bound", "我要求预算1,500元以内。"),
    ("grouped_alternative", "我要求预算1,500元以内，或者提供接送。"),
    ("fullwidth_grouped_alternative", "预算1，500元以内，或者提供接送。"),
    ("without_comma", "我要求预算500元以内或者提供接送。"),
    ("continuation", "我要求预算500元以内，或者提供接送，其他要求照旧。"),
    ("continuation_direct", "预算500元以内，或者提供接送，其他要求照旧。"),
    ("separate_continuation", "我要求预算500元以内，或者提供接送。其他要求照旧。"),
    ("reported_colon", "小林表示：预算500元以内，或者提供接送。"),
    ("guarded_personal", "如果场地远，我要求预算500元以内，或者提供接送。"),
    ("reported_guarded_personal", "小林说如果场地远，我要求预算500元以内，或者提供接送。"),
    ("grouped_conjunction", "我要求预算1,500元以内，而且必须提供接送。"),
    ("unrelated_or", "我要求预算500元以内，方案甲可自驾或者乘地铁。"),
    ("ordinary_bound", "我要求预算500元以内。"),
    ("epistemic_continuation", "预算500元以内，或许可以坐地铁。"),
    ("tentative_consideration", "预算500元以内，或许有接送才考虑。"),
)


def trace(hub, text, *, base=BASE, include_spans=False, include_context=False):
    before = call(hub, "start", question=base)
    state = call(hub, "turn", before, text=text)
    previous = {item["id"] for item in before["claims"]}
    observed = [item for item in state["claims"] if item["id"] not in previous]
    options = {item["id"] for item in before["options"]}
    confirmed = call(hub, "confirm", state,
                     claim_ids=[item["id"] for item in state["claims"] if item["status"] == "PROVISIONAL"
                                and item["field"] in {"cost", "cost_max"}],
                     option_ids=[item["id"] for item in state["options"] if item["id"] in options],
                     accept_context=True)
    turn = state["semantic"]["turns"][-1]
    result = {
        "text": text,
        "added_options": [item["label"] for item in state["options"] if item["id"] not in options],
        "frame_labels": [[item["source"], item["epistemic"], bool(item["guard"])] for item in turn["frames"]],
        "obligations": [[item["source"], item["reason"]] for item in turn["obligations"]],
        "added_claims": [[item["field"], item["value"], item["status"]] for item in observed],
        "confirmed_added": [[item["field"], item["value"]] for item in confirmed["claims"]
                            if item["id"] not in previous and item["status"] == "USER_CONFIRMED"],
        "analysis_status": (confirmed["analysis"] or {}).get("status"),
        "feasibility": (confirmed["analysis"] or {}).get("feasibility"),
    }
    if include_spans:
        result["obligation_spans"] = [item["span"] for item in turn["obligations"]]
    if include_context:
        result["obligation_context"] = [[item["source"], item["reason"], item["condition"], item["reference"]]
                                        for item in turn["obligations"]]
        result["relations"] = turn["relations"]
    call(hub, "end", confirmed)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continuations", action="store_true", help="Replay punctuation and continuation variants")
    args = parser.parse_args()
    cases, base = (CONTINUATION_CASES, CONTINUATION_BASE) if args.continuations else (CASES, BASE)
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {name: trace(hub, text, base=base) for name, text in cases}
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
