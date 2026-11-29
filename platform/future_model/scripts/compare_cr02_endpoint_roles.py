"""Compare subject-prefix and predicate evidence for punctuated 以及."""
import json
import re

from compare_cr02_epistemic_scope import PREFIX, predict
from psychohistory.decision_conversation import ConversationHub

LEFT = "我就携带车票"
LINK = "以及"
RIGHT_START = len(PREFIX) + len(LEFT) + len(LINK) + 1
PREDICATE = re.compile(r"(?:我|同事|家人|站方)(?:先|再)?(?:通知|登记|联络|核对)[\u4e00-\u9fff]+")
CASES = (
    ("通知", "同事通知家人", True),
    ("登记", "站方先登记车票", True),
    ("联络", "家人再联络站方", True),
    ("核对", "我核对名单", True),
    ("未收录谓词", "同事递交清单", True),
    ("新主体", "志愿者核对姓名", True),
    ("人称领属", "我的身份证", False),
    ("组织领属", "站方的出入证明", False),
    ("无标记领属", "同事身份证", False),
    ("动词性名词", "站方登记表", False),
    ("定语从句", "同事通知家人的记录", False),
    ("并列名词", "家人和同事", False),
)


def main():
    hub = ConversationHub()
    rows = []
    for name, right, positive in CASES:
        text = f"{PREFIX}{LEFT}，{LINK}{right}。"
        expected = ["AND", [len(PREFIX), RIGHT_START - len(LINK) - 1],
                    [RIGHT_START - len(LINK), RIGHT_START], [RIGHT_START, RIGHT_START + len(right)]] if positive else None
        prior = predict(text, global_exclusion=False)
        view = hub.start(text, release=True)
        assert view["analysis"] is None
        assert all(claim["status"] != "USER_CONFIRMED" for claim in view["claims"])
        rows.append({"case": name, "text": text, "expected": expected, "subject_prefix": prior,
                     "predicate": prior if PREDICATE.fullmatch(right) else None,
                     "native_claim_kinds": [claim["kind"] for claim in view["claims"]]})
    scores = {
        method: {
            "hits": sum(row["expected"] is not None and row[method] == row["expected"] for row in rows),
            "false_proposals": [row["case"] for row in rows if row["expected"] is None and row[method] is not None],
        }
        for method in ("subject_prefix", "predicate")
    }
    print(json.dumps({"scores": scores, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
