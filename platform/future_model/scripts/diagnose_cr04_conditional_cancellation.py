"""Study source links for a conditional cancellation without changing the conversation."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_conditional_cancellation import _RULE, _weekday, conditional_cancellation_candidate


def first_surface_match(before, text):
    """Measure a same-weekday and same-label first-match comparison."""
    rule = _RULE.search(text)
    if rule is None:
        return None
    return next((frame["source"] for turn in before["semantic"]["turns"] for frame in turn["frames"]
                 if _weekday(rule["day"]) in _weekday(frame["source"]) and rule["activity"] in frame["source"]), None)


def replay(hub, previous, current):
    first, *continuations = previous
    before = call(hub, "start", question=first)
    for text in continuations:
        before = call(hub, "turn", before, text=text)
    after = call(hub, "turn", before, text=current)
    turns = after["semantic"]["turns"]
    prior_texts = (item["text"] for item in before["dialogue"] if item["role"] == "user")
    proposal = conditional_cancellation_candidate(current, turns[-1], turns[:-1], prior_texts)
    native_link = turns[-1].get("conditional_cancellation_review")
    assert native_link == ({**proposal, "source_revision": turns[-1]["raw_turn"]["revision"]} if proposal else None)
    result = {"proposal": proposal, "first_surface_match": first_surface_match(before, current),
              "native_condition": [[row["guard_status"], row["status"], row["reason"]]
                                   for row in after["semantic"]["condition_evaluations"]],
              "native_option_labels": [item["label"] for item in after["options"]],
              "analysis": after["analysis"] is not None}
    call(hub, "end", after)
    return result


def main():
    [episode] = [row for src in CORPORA for row in load_corpus(*src) if row["id"] == "S03"]
    first, current = [row["text"] for row in episode["turns"]]
    positive = {
        "one": (("周五参加答疑。",), current, "周五参加答疑"),
        "named": (("周五参加统计答疑。周五参加数学答疑。",), "若周五要加班，周五统计答疑就取消。", "周五参加统计答疑"),
        "other_day_held": (("周五参加答疑。周三参加答疑。",), current, "周五参加答疑"),
        "left_alternative": (("周五参加答疑，或周三去图书馆复习。",), current, "周五参加答疑"),
        "unrelated_turn": ((first, "另有一个500元硬预算。"), current, "周五参加答疑"),
        "sunday": (("周天参加答疑。",), "若周日要加班，周日的答疑就取消。", "周天参加答疑"),
    }
    negative = {
        "another_day": (("周三参加答疑。",), current),
        "no_antecedent": (("我想理解统计推断。",), current),
        "ambiguous_name": (("周五参加统计答疑。周五参加数学答疑。",), current),
        "repeated_action": ((first, "周五参加答疑。"), current),
        "prior_negative": (("周五不参加答疑。",), current),
        "prior_ambiguous_role": (("周五去答疑。",), current),
        "prior_completed_wording": (("周五参加完答疑。",), current),
        "prior_question": (("周五参加答疑吗？",), current),
        "prior_conditional": (("如果有时间，周五参加答疑。",), current),
        "prior_quoted": (("老师说：“周五参加答疑。”",), current),
        "prior_report": (("张老师建议周五参加答疑。",), current),
        "prior_example": (("周五参加答疑。只是一个例子。",), current),
        "later_scope": ((first, "这个安排只在本周有效。"), current),
        "later_named": ((first, "周五上午参加物理答疑。"), current),
        "later_withdrawal": ((first, "周五答疑我已经取消了。"), current),
        "later_generic_withdrawal": (("周五参加统计答疑。", "周五答疑我已经取消了。"), "若周五要加班，周五统计答疑就取消。"),
        "later_sunday_alias": (("周日参加答疑。", "周天上午参加物理答疑。"), "若周日要加班，周日答疑就取消。"),
        "guard_day_mismatch": ((first,), current.replace("周五答疑", "周三答疑")),
        "negative_guard": ((first,), current.replace("需要加班", "不需要加班")),
        "hypothetical": ((first,), current.replace("如果", "假设")),
        "current_question": ((first,), current.rstrip("。") + "吗？"),
        "current_example": ((first,), current + "这个只是举例。"),
        "current_report": ((first,), "老师说，" + current),
        "unsupported_calendar": ((first,), current.replace("周五", "下周五")),
    }
    with TemporaryDirectory(prefix="ph-cr04-conditional-cancel-") as workspace:
        hub = create_conversation_root(Path(workspace), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        public = replay(hub, (first,), current)
        assert public["native_condition"] == [["UNKNOWN", "UNKNOWN", "UNSUPPORTED_EXPRESSION"]]
        assert public["native_option_labels"] == []
        assert public["proposal"]["prior"]["anchor"]["source"] == "周五参加答疑"
        accepted = {name: replay(hub, prior, change) for name, (prior, change, _) in positive.items()}
        for name, (_, _, expected) in positive.items():
            assert accepted[name]["proposal"]["prior"]["anchor"]["source"] == expected, name
        withheld = {name: replay(hub, prior, change) for name, (prior, change) in negative.items()}
        assert all(row["proposal"] is None for row in withheld.values()), withheld
        assert all(not row["analysis"] for row in [public, *accepted.values(), *withheld.values()])
    negative_surface_links = sorted(name for name, row in withheld.items() if row["first_surface_match"] is not None)
    print(json.dumps({"corpora": dict(CORPORA), "model_sha256": DIGEST, "public": public,
                     "positive": accepted, "negative": withheld, "first_surface_false_links": negative_surface_links},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
