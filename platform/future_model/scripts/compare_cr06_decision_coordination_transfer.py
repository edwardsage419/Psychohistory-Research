"""Compare fixed nominal coordination gates on project-authored decision sentences."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from fit_cr03_coordination_rescue import estimate, examples, sentence_candidates
from psychohistory.decision_syntax_characters import load_character_model


# Positive anchors are connective, right conjunct head, and left conjunct head.
FAMILIES = {
    "timber_purchase": (
        ("把云杉与桦木列入采购清单。", ("与", "桦木", "云杉")),
        ("只能选云杉或桦木，押金最多三十元。", ("或", "桦木", "云杉")),
        ("我跟木匠核对押金。", None),
        ("店主说云杉和桦木都缺货。", ("和", "桦木", "云杉")),
    ),
    "venue_booking": (
        ("比较展厅和剧场的费用。", ("和", "剧场", "展厅")),
        ("周末可以租展厅或剧场。", ("或", "剧场", "展厅")),
        ("我和馆员确认预算。", None),
        ("展厅至剧场步行不到五分钟。", None),
    ),
    "equipment_rental": (
        ("准备租投影仪与音箱。", ("与", "音箱", "投影仪")),
        ("备用的是灯架以及幕布。", ("以及", "幕布", "灯架")),
        ("技术员跟我讨论音箱的位置。", None),
        ("记下投影仪和音箱的报价，暂未决定。", ("和", "音箱", "投影仪")),
    ),
    "overnight_travel": (
        ("备选是客栈和民宿。", ("和", "民宿", "客栈")),
        ("可以选择客栈或者旅馆。", ("或者", "旅馆", "客栈")),
        ("我跟司机确认路线。", None),
        ("民宿距车站与地图上标的不一样。", None),
    ),
}
NOMINAL_THRESHOLD = 0.20


def span(text, anchor):
    if text.count(anchor) != 1:
        raise ValueError(f"Anchor is not unique: {anchor}")
    start = text.index(anchor)
    return start, start + len(anchor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    options = parser.parse_args()
    data = (options.source / "zh_gsd-ud-train.conllu").read_bytes()
    if sha256(data).hexdigest() != HASHES["zh_gsd-ud-train.conllu"]:
        raise ValueError("Public training data digest mismatch")
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    fitting = [row for row in examples(data, model) if int(row[0][:4], 16) % 5 != 0]
    geometry, geometry_digest, _, _ = estimate(fitting, False)
    _, lexical_digest, counts, hits = estimate(fitting, True)
    totals = Counter()
    families = {}
    for family, cases in FAMILIES.items():
        results = []
        for text, anchors in cases:
            gold = ("nominal", *(span(text, item) for item in anchors)) if anchors else None
            tags, tree, candidates = sentence_candidates(text, model)
            tree = {item for item in tree if item[0] == "nominal"}
            additions = {item: (distance, ("nominal", False, distance, shape, lexical))
                         for item, distance, shape, lexical in candidates if item[0] == "nominal"}
            arms = {"tree": tree, "all": tree | additions.keys(),
                    "distance_3": tree | {item for item, (distance, _) in additions.items() if distance <= 3}}
            arms["geometry"] = tree | {item for item, (_, row) in additions.items()
                                       if geometry(row) >= NOMINAL_THRESHOLD}
            arms["shrink"] = tree | {item for item, (_, row) in additions.items()
                                     if (hits[row[3:]] + 10 * geometry(row)) / (counts[row[3:]] + 10)
                                     >= NOMINAL_THRESHOLD}
            visible = bool(gold and all(item in tags for item in gold[1:]))
            marker = bool(gold and tags.get(gold[1]) == "CCONJ")
            stats = {"gold": bool(gold), "all_spans_visible": visible, "marker_cconj": marker}
            for arm, predictions in arms.items():
                stats[f"{arm}_proposed"] = len(predictions)
                stats[f"{arm}_exact"] = gold in predictions
                stats[f"{arm}_false"] = len(predictions) - (gold in predictions)
            totals.update(stats)
            results.append({"source": text, "anchors": anchors, "stats": stats})
        families[family] = results
    print(json.dumps({"weights": [geometry_digest, lexical_digest], "totals": totals, "families": families},
                     ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
