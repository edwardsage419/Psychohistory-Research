"""Compare quantity boundaries without interpreting unstated decimal places."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_relation_fusion import ARMS, DIAGNOSTIC, labels, numeral
from diagnose_cr04_fusion import new, old
from psychohistory.decision_parser_registry import _ground
from psychohistory.decision_sequence_language import _quantity_span
from psychohistory.decision_structured_language import HARD
from train_v15_sequence import annotated, composed_metrics, corpus, evaluate, structure_metrics


BASELINE = ARMS["open_unit_measurement"]
CASES = (
    ("implicit_scale", "阁楼过道宽度不低于一米二。", "一米二", "none"),
    ("implicit_scale", "滤网开孔宽度必须大于一厘米二。", "一厘米二", "none"),
    ("implicit_scale", "长梯高度不得超过三米七。", "三米七", "none"),
    ("implicit_scale", "铜棒重量最多一公斤六。", "一公斤六", "none"),
    ("suffixed_reference", "预算最多三百元二者平摊。", "三百元", "upper_inclusive"),
    ("suffixed_reference", "维修费最多八百元三方分摊。", "八百元", "upper_inclusive"),
    ("suffixed_reference", "耗时最多五分钟两项单看。", "五分钟", "upper_inclusive"),
    ("suffixed_reference", "月费不超过五十元二期另议。", "五十元", "upper_inclusive"),
    ("explicit_compound", "通道宽度不低于一米二十厘米。", "一米二十厘米", "lower_inclusive"),
    ("explicit_compound", "导轨长度最多三米七十厘米。", "三米七十厘米", "upper_inclusive"),
    ("explicit_compound", "排队时长超过一小时二十分钟才不考虑。", "一小时二十分钟", "upper_inclusive"),
    ("explicit_compound", "包装总重量最多一公斤六百克。", "一公斤六百克", "upper_inclusive"),
    ("explicit_decimal", "电缆长度最多九点八米。", "九点八米", "upper_inclusive"),
    ("explicit_decimal", "孔径不得小于二点四厘米。", "二点四厘米", "lower_inclusive"),
    ("explicit_decimal", "巡检费用最多十点二元。", "十点二元", "upper_inclusive"),
    ("explicit_decimal", "运行时长不得低于一点五小时。", "一点五小时", "lower_inclusive"),
)


def with_tail(text, *, at_clause_end):
    rows = BASELINE(text)
    anchors = {_quantity_span(row) for row in rows}
    output = []
    for row in rows:
        lo, hi = _quantity_span(row)
        end = hi
        while end < row["end"] and numeral(text[end]):
            end += 1
        if (row["kind"] in HARD and end != hi
                and (not at_clause_end or not text[end:row["end"]].strip())
                and not any(anchor != (lo, hi) and lo < anchor[1] and anchor[0] < end for anchor in anchors)):
            role = {"source": text[lo:end], "start": lo, "end": end}
            reading = "unknown" if row["reading"] == "direct" else row["reading"]
            row = {**row, "kind": "none", "reading": reading, "parts": {**row["parts"], "quantity": role}}
        output.append(row)
    _ground(text, output)
    return output


def controls(predict):
    families = {}
    for family, text, value, relation in CASES:
        actual = [(item["parts"]["quantity"]["source"], item["kind"]) for item in predict(text)]
        row = {"text": text, "expected": [value, relation], "actual": actual,
               "exact": actual == [(value, relation)],
               "false_hard": sum(kind in HARD and (source, kind) != (value, relation) for source, kind in actual),
               "missing_hard": relation in HARD and (value, relation) not in actual}
        families.setdefault(family, []).append(row)
    return {family: {"counts": Counter(exact=sum(row["exact"] for row in rows),
                                        false_hard=sum(row["false_hard"] for row in rows),
                                        missing_hard=sum(row["missing_hard"] for row in rows)),
                     "rows": rows} for family, rows in families.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    examples = corpus()["dev"]
    measures = {}
    for name, predict in (("fusion", BASELINE), ("adjacent", lambda text: with_tail(text, at_clause_end=False)),
                          ("clause_end", lambda text: with_tail(text, at_clause_end=True))):
        fixed = evaluate(lambda text, _: labels(predict(text)), examples)
        complex_scores = structure_metrics(lambda text: {_quantity_span(item): (
            [item["kind"]], item["reading"], item["parts"]) for item in predict(text)}, old)
        composed = composed_metrics(new, predict)
        family = composed_metrics(annotated(DIAGNOSTIC), predict)
        measures[name] = {
            "fixed": {key: fixed[key] for key in ("exact", "hard_relation_misses", "spurious_hard")},
            "complex": {key: complex_scores[key] for key in ("required_structure_exact", "hard_miss", "hard_false_proposal")},
            "composed": {key: composed[key] for key in ("required_frame_exact", "combined_scope_exact", "anchor_recall")},
            "prior_expression_diagnostic": {key: family[key] for key in (
                "required_frame_exact", "anchor_recall", "extra_anchors", "hard_false_proposal", "hard_miss")},
            "new_controls": controls(predict),
        }
    result = {"scope": "AUTHOR_DEVELOPMENT_DIAGNOSTIC_NO_FIT", "arms": measures}
    data = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    args.output.write_text(data)
    print(sha256(data.encode()).hexdigest())


if __name__ == "__main__":
    main()
