"""Bind one conditional cancellation as a reading of an existing planned action."""

from hashlib import sha256
import re

from .decision_language import _SENTENCE_ENDS, _parts
from .decision_semantics import source_anchor


_DAY = r"周[一二三四五六日天]"
_ACTIVITY = r"(?!(?:不|没|完|了|过|的|是否|能否))[\u4e00-\u9fff]{0,8}答疑"
_RULE = re.compile(
    rf"(?P<guard>(?:如果|若|要是)(?P<when>{_DAY})(?:我)?(?:需要|要)加班)[，,]\s*"
    rf"(?P<effect>(?P<day>{_DAY})的?(?P<activity>{_ACTIVITY})(?:就|便)?取消)[。！!]?"
)
_ACTION = re.compile(rf"(?:或者|或)?(?P<action>(?:我(?:计划|打算|准备)?)?(?P<day>{_DAY})参加(?P<activity>{_ACTIVITY}))")
_ALTERNATIVE = re.compile(rf"(?:或者|或)?{_DAY}(?:去[^，,]{{1,14}}复习|复习|(?:去|参加){_ACTIVITY})")
_POSSIBLE_ACTION = re.compile(rf"(?:或者|或)?{_DAY}(?:参加|去)(?P<activity>{_ACTIVITY})")
_QUALIFIER = re.compile(r"^(?:但(?:是)?|不过)?\s*(?:这(?:个|项|条)?(?:安排|活动|提议)?|该安排|我)?\s*"
                        r"(?:只在|仅在|只给|仅限|只(?:对|适用|有)|仅(?:本|下)周|前提是|条件是|除非|"
                        r"只(?:是(?:一个|一种)?(?:例子|示例|建议|设想|假设)|是?举例)|举(?:个|一个)?例|"
                        r"(?:老师|同学|同事|朋友)(?:说|建议|提议)|[^，,]{1,12}的(?:建议|提议)(?:如下|是))")
_HISTORICAL = re.compile(r"^(?:这|那|该)(?:个|项|条)?(?:是|为)?(?:上周|前周|去年|上个月|前天|昨天|过去)的?"
                         r"(?:安排|活动|计划|提议)")
_ACTION_CHANGE = re.compile(
    rf"答疑.{{0,18}}(?:取消|撤掉|不办)|(?:取消|撤掉).{{0,18}}答疑|"
    rf"^(?:{_DAY})?(?:我(?:就|已经)?|本人)?(?:不会|不再|不想|不打算|决定不|不)(?:去|参加)|"
    rf"^(?:我|本人)?(?:把(?:这|那)(?:个|项|条)?(?:安排|活动|计划)?)?(?:已经|已|刚)?(?:取消掉?|撤掉)了?$|"
    rf"^(?:我)?(?:改为|改成|换到|改到)[^？?，,]{{0,18}}(?:答疑|{_DAY})"
)


def _weekday(text):
    return text.replace("周天", "周日")


def _dependent_scope(sentence):
    return _QUALIFIER.match(sentence) or _HISTORICAL.match(sentence) or _ACTION_CHANGE.search(sentence)


def _competing_action(text, day, activity):
    if _weekday(day) not in _weekday(text) or "答疑" not in text:
        return False
    exact = _POSSIBLE_ACTION.fullmatch(text)
    return activity == "答疑" or exact is None or exact["activity"] in {"答疑", activity}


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
            if (bool(left) != frame["source"].startswith("或")
                    or left and (left[-1] not in "，," or not _ALTERNATIVE.fullmatch(left[:-1].strip()))
                    or right and (right[0] not in "，," or not right[1:].lstrip().startswith("或")
                                  or not _ALTERNATIVE.fullmatch(right[1:].strip()))):
                return None
            return action, source_anchor(action["action"], span["start"] + action.start("action"), digest)
    return None


def conditional_cancellation_candidate(text, current, prior_turns, prior_texts):
    """Reuse native condition and action frames and verify their raw source positions."""
    rule = _RULE.fullmatch(text.strip())
    if rule is None or _weekday(rule["when"]) != _weekday(rule["day"]):
        return None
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
    matches = []
    history = list(zip(prior_texts, prior_turns, strict=True))
    for index, (origin, turn) in enumerate(history):
        previous = turn["raw_turn"]
        if (sha256(origin.encode()).hexdigest() != previous["raw_sha256"]
                or previous["session_instance"] != raw["session_instance"]
                or previous["authority_generation"] != raw["authority_generation"]):
            continue
        sentences = list(_parts(origin, _SENTENCE_ENDS, protect_groups=True))
        if any(_dependent_scope(sentence) for sentence, _ in sentences):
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
    if any(frame["id"] != prior["frame_id"] and _competing_action(frame["source"], rule["day"], rule["activity"])
           for frame in history[index][1]["frames"]):
        return None
    for later, _ in history[index + 1:]:
        if any(_dependent_scope(sentence) or _competing_action(sentence, rule["day"], rule["activity"])
               for sentence, _ in _parts(later, _SENTENCE_ENDS, protect_groups=True)):
            return None
    return {"prior": prior, "predicate": {"kind": "overtime_required", "weekday": _weekday(rule["when"]),
                                           "calendar_date": None, "status": "UNKNOWN", "anchor": guard},
            "consequence": {"kind": "cancel_planned_action", "anchor": effect},
            "polarity": "when_true", "authority": "NONE"}


def evaluate_dated_cancellation(weekday, occurrence_date, evidence, *, as_of):
    """Only the user's evidence for the expressly selected civil date applies."""
    result = {"status": "UNKNOWN", "authority": "NONE", "evidence": []}
    if occurrence_date.weekday() != "一二三四五六日".index(weekday[-1]):
        return {**result, "reason": "VERIFY_WEEKDAY"}
    if occurrence_date < as_of:
        return {**result, "reason": "OCCURRENCE_EXPIRED"}
    matched = sorted({(item.required, item.source) for item in evidence if item.date == occurrence_date})
    if not matched:
        return {**result, "reason": "VERIFY_CURRENT_OVERTIME"}
    result["evidence"] = [{"date": occurrence_date.isoformat(), "required": required, "source": source}
                          for required, source in matched]
    if matched[0][0] != matched[-1][0]:
        return {**result, "reason": "CONFLICTING_OVERTIME"}
    return {**result, "status": "APPLIES" if matched[0][0] else "DOES_NOT_APPLY", "reason": "DATED_OVERTIME"}
