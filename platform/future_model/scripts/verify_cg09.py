"""Frozen author fixtures. No private inputs."""
import json
import sys
from itertools import product
from psychohistory.decision_query import RawTurn, replay

BASE = "我的生活账户有80人民币，学习账户有50人民币，本月有2小时，面试从生活账户花70人民币用1小时，课程从学习账户花60人民币用50分钟，够吗"
MOVE = "假设从生活账户转10人民币到学习账户"
DEV = [
    ("隔离", [BASE], "FAIL"),
    ("转移", [BASE, MOVE], "PASS"),
    ("修订链", [BASE, MOVE, "课程改为80人民币", "它改为40人民币"], "PASS"),
    ("否定", [BASE, "取消课程"], "PASS"),
    ("歧义一致", [BASE, "它改为90人民币"], "FAIL"),
    ("歧义分歧", [BASE, "它改为40人民币"], "UNKNOWN"),
    ("转述", [BASE, "小林说课程改为40人民币"], "UNKNOWN"),
    ("义务", [BASE, MOVE, "生活账户必须支付1人民币"], "FAIL"),
    ("条件", [BASE, "如果下雨，如果改期，取消课程"], "UNKNOWN"),
    ("单位", [BASE, MOVE, "面试改为1.5小时"], "FAIL"),
]
DIAG = [
    ("双否定", [BASE, "不是不需要课程"], "FAIL"),
    ("异主", [BASE.replace("学习账户有", "小李的学习账户有")], "UNKNOWN"),
    ("预计", [BASE, "学习账户预计到账20人民币"], "FAIL"),
    ("冲突", [BASE, "撤回取消课程"], "UNKNOWN"),
]


def oracle(a, b, time, late):
    # optional jobs, A can run in either month, B requires A strictly earlier
    choices = []
    for x, y in product((-1, 0, 1), repeat=2):
        if y >= 0 and not 0 <= x < y:
            continue
        if x >= 0 and (time < 2 or a < 3):
            continue
        if y >= 0 and (time < 1 or b + (0 if late else 2) < 4):
            continue
        choices.append(3 * (x >= 0) + 5 * (y >= 0))
    return max(choices)


def measure(cases):
    rows = []
    for name, turns, expected in cases:
        raw = [RawTurn(t, "1"*32, i+1, i, 0) for i, t in enumerate(turns)]
        q = replay(raw, revision=len(raw))
        actual = q.get("outcomes", {}).get("@joint", "UNKNOWN")
        rows.append(dict(name=name, actual=actual, expected=expected,
                         correct=actual == expected and q["authority"] == "NONE",
                         false_allow=actual == "PASS" and expected != "PASS",
                         false_reject=actual != "PASS" and expected == "PASS",
                         ask_expected=expected == "UNKNOWN", asked=bool(q.get("question"))))
    return rows


if __name__ == "__main__":
    print(json.dumps(measure(DIAG if "--diagnostic" in sys.argv else DEV), ensure_ascii=False, indent=2))
