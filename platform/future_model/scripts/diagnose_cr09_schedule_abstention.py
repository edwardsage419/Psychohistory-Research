"""Stress-test the frozen schedule trigger and observe native clarification priority."""
from contextlib import ExitStack
import json
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from diagnose_cr08_tracking_rollover import DAY_ONE, fixed_clock
from diagnose_cr09_schedule_predicates import predicate_directed


CASES = {
    "negative": (
        "请别安排下周的检查。",
        "请安排下周的检查？不用，保留原计划。",
    ),
    "reported": (
        "她说请安排下周的检查。",
        "请安排下周的检查，这是她的原话。",
    ),
    "metalinguistic": (
        "“请安排下周的检查”是什么意思？",
        "请安排下周的检查，这句话礼貌吗？",
    ),
    "lookup": (
        "帮我重新排过的活动在哪天？",
        "帮我安排好的检查在哪天？",
        "帮我查一下已经排好的检查。",
    ),
    "request": (
        "请安排下周的检查。",
        "能帮我把复查排在周五吗？",
    ),
    "hard_limit": (
        "请安排下周的检查。如果下雨，若车站开放，步行最多十五分钟。",
        "请安排下周的检查。总费用不能超过二十元。",
    ),
}


def main():
    rows = {}
    with TemporaryDirectory() as root, ExitStack() as stack:
        fixed_clock(stack, DAY_ONE)
        hub = create_conversation_root(root)
        for name, examples in CASES.items():
            rows[name] = []
            for source in examples:
                view = call(hub, "start", question=source)
                summary = view["summary"]
                assert view["analysis"] is None
                rows[name].append({"text": source, "trigger": predicate_directed(source),
                                   "native_question": summary["question"], "native_warning": summary["warning"]})
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
