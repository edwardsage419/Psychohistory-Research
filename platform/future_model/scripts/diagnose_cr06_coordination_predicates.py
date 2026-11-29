"""Compare frozen syntax evidence for right-hand coordination branches."""
from hashlib import sha256
import json
import re

from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import load_character_model, parse
from psychohistory.decision_syntax_zh import parse_syntax

PREFIX = "如果改期，如果仓库关门，我就先打电话，以及"
CASES = (
    ("direct", "同事通知家人", "通知"),
    ("negated", "我不再去仓库", "去"),
    ("omitted_subject", "登记剩余物资", "登记"),
    ("possessive_subject", "我的同事通知家人", "通知"),
    ("adjectival", "仓库保持开放", "保持"),
    ("estimate_action", "我重新估计木料用量", "估计"),
    ("plain_noun", "身份证", None),
    ("possessive", "我的身份证", None),
    ("possessive_action_noun", "同事的维修记录", None),
    ("action_nominal", "未经登记的物资", None),
    ("embedded_predicate", "等待换乘的乘客", None),
    ("coordinated_nouns", "车票和身份证", None),
)


def predicates(nodes, text, offset):
    assert "".join(item["source"] for item in nodes) == text
    result = []
    for item in nodes:
        start, end = item["start"], item["end"]
        assert text[start:end] == item["source"]
        if item["upos"] == "VERB" and start >= offset:
            result.append({"source": item["source"], "span": [start - offset, end - offset],
                           "root": item["head"] == 0})
    return result


def run():
    char = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_bytes = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_bytes).hexdigest() == LATTICE_HASH
    lattice = json.loads(lattice_bytes)
    models = {"char": lambda text: parse(text, char), "lattice": lambda text: parse_syntax(text, lattice)}
    rows = {}
    for name, right, expected in CASES:
        full = PREFIX + right + "。"
        evidence = {}
        for family, parser in models.items():
            evidence[family + "_full"] = predicates(parser(full), full, len(PREFIX))
            evidence[family + "_branch"] = predicates(parser(right), right, 0)
        start = right.index(expected) if expected else None
        rows[name] = {"right": right, "expected": [start, start + len(expected)] if expected else None,
                      "prefix": bool(re.match(r"我|同事|家人|站方", right)), "evidence": evidence}
    positive = [item for item in rows.values() if item["expected"] is not None]
    negatives = [item for item in rows.values() if item["expected"] is None]
    schemes = {variant: (lambda row, variant=variant: row["evidence"][variant])
               for variant in next(iter(rows.values()))["evidence"]}
    for variant in ("char_branch", "lattice_branch"):
        schemes[variant + "_root"] = lambda row, variant=variant: [
            item for item in row["evidence"][variant] if item["root"]
        ]
    def any_full(row):
        evidence = row["evidence"]
        return evidence["char_full"] + evidence["lattice_full"]

    def both_full(row):
        lattice_spans = {tuple(item["span"]) for item in row["evidence"]["lattice_full"]}
        return [item for item in row["evidence"]["char_full"] if tuple(item["span"]) in lattice_spans]

    schemes.update(any_full=any_full, both_full=both_full)
    scores = {variant: {"exact_predicate": sum(any(item["span"] == row["expected"] for item in pick(row))
                                             for row in positive),
                        "false_proposals": sum(bool(pick(row)) for row in negatives)}
              for variant, pick in schemes.items()}
    scores["prefix"] = {"recall": sum(row["prefix"] for row in positive),
                        "false_proposals": sum(row["prefix"] for row in negatives)}
    return {"model_hashes": [CHAR_HASH, LATTICE_HASH], "cases": rows, "positives": len(positive),
            "negatives": len(negatives), "scores": scores}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
