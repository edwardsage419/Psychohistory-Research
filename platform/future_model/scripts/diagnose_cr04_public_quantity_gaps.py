"""Partition frozen public misses and check a descriptive counted-window candidate."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import HARD, span
from psychohistory.decision_counted_windows import counted_window_candidates


def fixed_gaps(receipt):
    gaps = {"currency_without_identity": [], "counted_window": [], "implicit_zero": [], "hard_annotation": []}
    for turn in receipt["turns"]:
        for ann in turn["annotations"]:
            row = {"turn": turn["id"], "source": ann["source"], "field": ann["field"]}
            if ann["class"] in HARD and ann["matched_hard_count"] == 0:
                gaps["hard_annotation"].append({**row, "role": ann["class"], "revision": ann["revision_operation"]})
            for observation in ann["numeric"].values():
                if not observation["lexical_value_match"]:
                    assert observation["expected"] == 0
                    gaps["implicit_zero"].append(row)
                if observation["lexical_typed_match"] is False:
                    expected = ann["annotation_unit"]
                    if expected.startswith("CNY"):
                        assert any(item["unit"] is None for item in observation["lexical_values"])
                        group = "currency_without_identity"
                    else:
                        assert expected in {"count/year", "hour/4weeks"}
                        group = "counted_window"
                    gaps[group].append({**row, "value": observation["expected"], "unit": expected})
    assert {group: len(rows) for group, rows in gaps.items()} == {
        "currency_without_identity": 11, "counted_window": 2, "implicit_zero": 3, "hard_annotation": 8,
    }
    return gaps


def readback(view, text):
    turn = view["semantic"]["turns"][-1]
    assert all(span(item, text) is not None for item in turn["candidates"] if item["kind"] == "quantity")
    candidates = counted_window_candidates(text, turn)
    assert turn.get("counted_window_candidates", []) == candidates
    return {"author": candidates,
            "native": [{key: item.get(key) for key in ("source", "value", "unit", "period", "period_scope")}
                       for item in turn["candidates"] if item["kind"] == "quantity"],
            "analysis": view["analysis"] is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text())
    gaps = fixed_gaps(receipt)
    case_ids = {row["turn"] for row in gaps["counted_window"]}
    cases = {row["id"]: row["text"] for row in receipt["turns"] if row["id"] in case_ids}
    checks = {
        "relative_unanchored": ("四周内最多十个小时。", "4weeks"),
        "subject_bound": ("B五个月至少两次。", "5months"),
        "count_window": ("两天内最多五次。", "2days"),
        "explicit_future": ("未来四周最多十小时。", None),
        "explicit_rolling": ("任意连续四周最多十小时。", None),
        "explicit_repeat": ("每四周最多十小时。", None),
        "explicit_current": ("这个月最多十小时。", None),
        "ask": ("四周最多十小时？", None),
        "other_actor": ("同事说，四周最多十小时。", None),
        "conditional": ("如果工作忙，四周最多十小时。", None),
        "quoted": ("‘四周最多十小时’。", None),
        "afterthought": ("四周最多十小时。这个只是举例。", None),
        "prior_example_prefix": ("举个例子。四周最多十小时。", None),
        "prior_report_prefix": ("同事刚说了一个上限。四周最多十小时。", None),
        "later_narrowing": ("四周最多十小时。这个只用于草案。", None),
        "reversed_order": ("最多十小时，在四周以内用完。", None),
        "alternative": ("四周最多十小时或者两周最多五小时。", None),
        "same_sentence_addendum": ("四周最多十小时，按团队口径。", None),
        "no_counted_window": ("每年最多十次。", None),
        "ambiguous_decimal_count": ("四周最多一点五次。", None),
        "implicit_money": ("四周最多一万。", None),
    }
    with TemporaryDirectory(prefix="ph-cr04-window-coverage-") as workspace:
        hub = create_conversation_root(Path(workspace), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)

        def replay(text, before=None):
            view = call(hub, "start", question=before or text)
            if before:
                view = call(hub, "turn", view, text=text)
            result = readback(view, text)
            call(hub, "end", view)
            return result

        previous = next(row["text"] for row in receipt["turns"] if row["id"] == "L02.1")
        public = {key: replay(text, previous if key == "L02.2" else None) for key, text in cases.items()}
        assert public["L02.2"]["author"][0]["reading"] == "REJECTED_BOUND"
        assert public["L15.1"]["author"][0]["period"] == "4weeks"
        controls = {name: replay(text) for name, (text, _) in checks.items()}
    for name, (_, period) in checks.items():
        actual = [item["period"] for item in controls[name]["author"]]
        assert actual == ([] if period is None else [period]), (name, actual)
    assert all(not row["analysis"] for row in (*public.values(), *controls.values()))
    print(json.dumps({"model_sha256": DIGEST, "corpora": receipt["corpora"], "gaps": gaps,
                      "public": public, "controls": controls}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
