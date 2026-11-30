"""Study source links for a conditional cancellation without changing the conversation."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_language import _SENTENCE_ENDS, _parts
from psychohistory.decision_semantics import source_anchor


_DAY = r"周[一二三四五六日天]"
_ACTIVITY = r"(?!(?:不|没|完|了|是否|能否))[\u4e00-\u9fff]{0,8}答疑"
_RULE = re.compile(
    rf"(?P<guard>(?:如果|若|要是)(?P<when>{_DAY})(?:我)?(?:需要|要)加班)[，,]\s*"
    rf"(?P<effect>(?P<day>{_DAY})的?(?P<activity>{_ACTIVITY})(?:就|便)?取消)[。！!]?"
)
_ACTION = re.compile(rf"(?:或者|或)?(?P<action>(?:我(?:计划|打算|准备)?)?(?P<day>{_DAY})参加(?P<activity>{_ACTIVITY}))")
_ALTERNATIVE = re.compile(rf"(?:或者|或)?{_DAY}(?:去[^，,]{{1,14}}复习|复习|(?:去|参加){_ACTIVITY})")
_QUALIFIER = re.compile(r"^(?:但(?:是)?|不过)?\s*(?:这(?:个|项|条)?(?:安排|活动|提议)?|该安排)?\s*"
                        r"(?:只在|仅在|只给|仅限|只(?:对|适用|有)|仅(?:本|下)周|前提是|条件是|除非|"
                        r"只(?:是(?:一个)?(?:例子|示例|建议)|是?举例)|"
                        r"(?:老师|同学|同事|朋友)(?:说|建议|提议)|[^，,]{1,12}的(?:建议|提议)(?:如下|是))")


def _weekday(text):
    return text.replace("周天", "周日")


def _contained_action(text, frame, sentence_parts, digest):
    action = _ACTION.fullmatch(frame["source"])
    span = frame["span"]
    if (not action or frame["action"] != "参加" or frame["actor"] or frame["guard"]
            or frame["scope"] or frame["epistemic"] != "ASSERTED"
            or text[span["start"]:span["end"]] != frame["source"]):
        return None
    for sentence, start in sentence_parts:
        if start <= span["start"] < span["end"] <= start + len(sentence):
            if text[start + len(sentence):start + len(sentence) + 1] in {"?", "？"}:
                return None
            left = text[start:span["start"]].strip()
            right = text[span["end"]:start + len(sentence)].strip()
            if (left and (left[-1] not in "，," or not frame["source"].startswith("或")
                          or not _ALTERNATIVE.fullmatch(left[:-1].strip()))
                    or right and (right[0] not in "，," or not right[1:].lstrip().startswith("或")
                                  or not _ALTERNATIVE.fullmatch(right[1:].strip()))):
                return None
            return action, source_anchor(action["action"], span["start"] + action.start("action"), digest)
    return None


def proposed_link(before, after, text):
    """Reuse native condition and action frames and verify their raw source positions."""
    rule = _RULE.fullmatch(text.strip())
    if rule is None or _weekday(rule["when"]) != _weekday(rule["day"]):
        return None
    turns = after["semantic"]["turns"]
    current = turns[-1]
    raw = current["raw_turn"]
    if sha256(text.encode()).hexdigest() != raw["raw_sha256"]:
        return None
    offset = len(text) - len(text.lstrip())
    guard = source_anchor(rule["guard"], rule.start("guard") + offset, raw["raw_sha256"])
    effect = source_anchor(rule["effect"], rule.start("effect") + offset, raw["raw_sha256"])
    native = current.get("condition_rules", ())
    if len(native) != 1 or (native[0]["guard_anchor"], native[0]["target_anchor"], native[0]["polarity"], native[0].get("reason")) != (
        guard, effect, "when_true", "UNSUPPORTED_EXPRESSION",
    ):
        return None
    texts = (item["text"] for item in before["dialogue"] if item["role"] == "user")
    matches = []
    history = list(zip(texts, turns[:-1], strict=True))
    for index, (origin, turn) in enumerate(history):
        previous = turn["raw_turn"]
        if (sha256(origin.encode()).hexdigest() != previous["raw_sha256"]
                or previous["session_instance"] != raw["session_instance"]
                or previous["authority_generation"] != raw["authority_generation"]):
            continue
        sentences = list(_parts(origin, _SENTENCE_ENDS, protect_groups=True))
        if any(_QUALIFIER.match(sentence) for sentence, _ in sentences):
            continue
        for frame in turn["frames"]:
            if bound := _contained_action(origin, frame, sentences, previous["raw_sha256"]):
                action, source = bound
                if _weekday(action["day"]) == _weekday(rule["day"]) and (
                    rule["activity"] == "答疑" or rule["activity"] == action["activity"]
                ):
                    matches.append((index, {"revision": previous["revision"], "anchor": source, "frame_id": frame["id"]}))
    if len(matches) != 1:
        return None
    [(index, prior)] = matches
    for later, _ in history[index + 1:]:
        if any(_QUALIFIER.match(sentence) for sentence, _ in _parts(later, _SENTENCE_ENDS, protect_groups=True)) or (
            _weekday(rule["day"]) in _weekday(later) and "答疑" in later
        ):
            return None
    return {"prior": prior, "predicate": {"kind": "overtime_required", "weekday": _weekday(rule["when"]),
                                           "calendar_date": None, "status": "UNKNOWN", "anchor": guard},
            "consequence": {"kind": "cancel_planned_action", "anchor": effect},
            "polarity": "when_true", "authority": "NONE"}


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
    result = {"proposal": proposed_link(before, after, current), "first_surface_match": first_surface_match(before, current),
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
