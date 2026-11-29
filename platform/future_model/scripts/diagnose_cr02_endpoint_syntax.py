"""Replay frozen syntax models on temporal boundaries and modifier attachment."""
from hashlib import sha256
import json

from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import load_character_model, parse
from psychohistory.decision_syntax_zh import parse_syntax

CASES = (
    ("simultaneous", "站方同时核对名单", "同时", True),
    ("compound", "站方同时段值班表", "同时", False),
    ("later", "馆员随后清点资料", "随后", True),
    ("before", "临时管理员事先登记车票", "事先", True),
    ("inside_object", "同事再核对旧站的名单", "旧站", "名单"),
    ("relative_clause", "站方先登记名单的记录", "登记", "记录"),
    ("possessive", "同事的出入证明", "同事", "证明"),
)


def diagnose(words, text, source, expected):
    offset = text.index(source)
    word = next((word for word in words if word["start"] == offset and word["source"] == source), None)
    head = words[word["head"] - 1]["source"] if word and word["head"] else None
    actual = word is not None if isinstance(expected, bool) else head
    return {"expected": expected, "actual": actual, "match": actual == expected, "words": words}


def main():
    lattice_bytes = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_bytes).hexdigest() == LATTICE_HASH
    lattice = json.loads(lattice_bytes)
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    rows = {
        key: {"text": text,
              "lattice": diagnose(parse_syntax(text, lattice), text, source, expected),
              "character": diagnose(parse(text, character), text, source, expected)}
        for key, text, source, expected in CASES
    }
    scores = {method: sum(row[method]["match"] for row in rows.values()) for method in ("lattice", "character")}
    print(json.dumps({"model_sha256": [LATTICE_HASH, CHAR_HASH], "scores": scores, "cases": rows},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
