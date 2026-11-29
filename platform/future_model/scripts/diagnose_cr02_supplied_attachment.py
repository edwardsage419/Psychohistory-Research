"""Isolate frozen head selection using author-supplied words and UPOS."""
from hashlib import sha256
import json

from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import load_character_model
from psychohistory.decision_syntax_zh import rank_heads, rooted_heads

PREFIX = "若/SCONJ 站台/NOUN 封闭/VERB ，/PUNCT 若/SCONJ 公交/NOUN 停驶/VERB ，/PUNCT 我/PRON 就/ADV 携带/VERB 车票/NOUN ，/PUNCT 以及/CCONJ"
CASES = (
    ("inside_object", "同事/NOUN 再/ADV 核对/VERB 旧站/NOUN 的/PART 名单/NOUN", "旧站", "名单"),
    ("relative_clause", "站方/NOUN 先/ADV 登记/VERB 名单/NOUN 的/PART 记录/NOUN", "登记", "记录"),
    ("possessive", "同事/NOUN 的/PART 出入/VERB 证明/NOUN", "同事", "证明"),
)


def evaluate(tagged, child, expected, weights):
    forms, tags = zip(*(word.rsplit("/", 1) for word in tagged.split()), strict=True)
    forms = ("ROOT", *forms)
    child_id = forms.index(child)
    head_id = forms.index(expected)
    scores = rank_heads(("ROOT", *tags), weights)
    tree = rooted_heads(scores)
    row = scores[child_id - 1]
    return {"source": "".join(forms[1:]), "expected_head": expected,
            "tree_head": forms[tree[child_id - 1]],
            "local_equal_or_higher": sum(score >= row[head_id] for score in row.values())}


def main():
    raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(raw).hexdigest() == LATTICE_HASH
    models = {"lattice": json.loads(raw), "character": load_character_model(
        ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH
    )}
    rows = {name: {
        scope: {model: evaluate(source, child, head, data["arcs"]) for model, data in models.items()}
        for scope, source in (("fragment", tagged), ("conditional", f"{PREFIX} {tagged} 。/PUNCT"))
    } for name, tagged, child, head in CASES}
    print(json.dumps({"model_sha256": [LATTICE_HASH, CHAR_HASH], "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
