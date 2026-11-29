"""Check nominal-tail filters on matched event and object controls."""
import json
import re

from compare_cr02_endpoint_roles import PREDICATE

NOMINAL_TAIL = re.compile(r"(?:表|记录|证明|名单|回执)$")
PREDICATE_SCOPE = re.compile(
    r"(?P<subject>志愿者|管理员|同事|家人|站方|我)(?:先|再)?"
    r"(?P<verb>通知|登记|联络|核对|递交|整理)(?P<object>[\u4e00-\u9fff]+)"
)
PAIRS = (
    ("站方登记名单", "站方登记表"),
    ("同事通知家人", "同事通知家人的记录"),
    ("志愿者核对值班表", "志愿者的值班表"),
    ("管理员先整理发货回执", "管理员整理发货回执的证明"),
    ("同事递交交接记录", "同事交接记录"),
    ("我核对旧站的名单", "我核对名单的记录"),
    ("家人联络站方", "家人联络记录"),
)


def scope_candidate(text):
    match = PREDICATE_SCOPE.fullmatch(text)
    if match is None:
        return False
    obj = match["object"]
    return len(obj) >= 2 and not ("的" in obj and obj.rsplit("的", 1)[-1] in {"记录", "证明"})


def main():
    methods = {
        "prior": lambda text: bool(PREDICATE.fullmatch(text)),
        "tail": lambda text: bool(PREDICATE_SCOPE.fullmatch(text) and not NOMINAL_TAIL.search(text)),
        "scope_fixed_lexicon": lambda text: bool(PREDICATE.fullmatch(text)) and scope_candidate(text),
        "scope": scope_candidate,
    }
    rows = [{"text": text, "expected": expected, **{key: method(text) for key, method in methods.items()}}
            for pair in PAIRS for text, expected in zip(pair, (True, False), strict=True)]
    scores = {
        key: {"hits": sum(row[key] and row["expected"] for row in rows),
              "false_proposals": [row["text"] for row in rows if row[key] and not row["expected"]]}
        for key in methods
    }
    print(json.dumps({"scores": scores, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
