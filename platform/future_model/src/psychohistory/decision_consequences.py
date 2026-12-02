"""Bind a hard conditional consequence to its event and original scope."""

from datetime import date
from hashlib import sha256
import re

from .decision_cognition import dependent_source_qualifier, leading_source_qualifier, other_attribution
from .decision_feasibility import METHOD as FEASIBILITY_METHOD, check_constraint
from .decision_language import (
    _GUARD_OPENERS, _NUMERAL, _POSITIONAL_DIGIT, _SENTENCE_ENDS, _SUFFIX_GUARD,
    _number, _parts, _qualified_number, _unquoted_boundaries,
)
from .decision_relational_predicates import _REPORT_HEADER, _REPORT_OWNERSHIP
from .decision_semantics import occurrence, question_boundary, source_anchor
from .decision_state import Constraint, Quantity


_CONDITION = r"(?:如果|若是|要是|一旦|若)?\s*(?:我|我们|本人)?\s*"
_RESULT = r"(?:那么|就会|就|则|会|将)?\s*"
_DEADLINE = r"(?:(?:报名|提交|参赛|投标|申请|交付)?截止(?:时间|日期|时点)?|提交期限|期限)"
_TASK = r"(?P<task_open>[「『《])(?P<task>\w(?:[\w· -]{0,46}\w)?)(?P<task_close>[」』》])"
_TITLE_END = {"「": "」", "『": "』", "《": "》"}
_LATE = (rf"(?:(?:逾期|延期)(?:提交|递交|交付|报名)?|晚交|迟交|"
         rf"(?:超过|错过)(?:(?:{_TASK}的)(?:原定)?(?P<deadline_term>{_DEADLINE})|(?:原定)?{_DEADLINE}))")
_QUALIFICATION = r"(?:报名|参赛|投标|申请|录取|入围|审核)资格"
_INVALID = r"(?:就|将|会)?(?:自动)?(?:作废|失效)"
_DISQUALIFIED = (rf"(?:(?:失去|丧失){_QUALIFICATION}|(?:被)?(?:取消|撤销){_QUALIFICATION}|"
                 rf"(?:{_QUALIFICATION}|申请|报名|投标){_INVALID})")
_DISQUALIFICATION = re.compile(
    rf"{_CONDITION}(?P<trigger>{_LATE})\s*(?:[，,]\s*)?{_RESULT}(?P<effect>{_DISQUALIFIED})"
)

_FUND = r"(?:奖金|补助|补贴|尾款|回款|津贴|报销款)"
_FUNDING_BASIS = re.compile(
    rf"(?:我的|我们的|本人的)?(?P<payment>预算|预付款|房租|租金|首期款|押金|学费)\s*"
    rf"(?:要靠|全靠|必须靠|取决于|依赖)\s*(?P<funding>(?:这|那)笔{_FUND})"
)
_NOT_RECEIVED = r"(?:不发(?:放)?|没有到账|没到账|不到账|未到账|收不到)"
_INSUFFICIENT = r"(?:撑不住|付不起|交不起|无法(?:支付|付款|交款)|无法按时付款)"
_SHORTFALL = re.compile(
    rf"{_CONDITION}(?P<trigger>{_NOT_RECEIVED})\s*(?:[，,]\s*)?{_RESULT}(?P<effect>{_INSUFFICIENT})"
)
_EFFECT_MARKER = re.compile(r"资格|作废|失效|不起|撑不住|无法")
_DRAFT_FRAMING = re.compile(
    r"(?:上面|下面|以上|以下|刚才|这里)?(?:这(?:些|句话|段话|个说法)?|那(?:些|句话|段话)?|本段)?"
    r"(?:只|仅)?(?:是|为|(?:是)?(?:作为|做))\s*(?:[\u4e00-\u9fff]{1,16}的)?(?:一个|个|一些)?"
    r"(?:例子|示例|演示|假设|草稿|样稿|参考稿|(?:算术)?练习)"
)
_SOURCE_NOTICE = re.compile(r"[\u4e00-\u9fff]{1,14}(?:通知|公告|备忘录|口头答复)[：:]?")
_SCOPE_RESTRICTION = re.compile(r"(?:仅|只)(?:对|用于|限于|适用于)")
_CLARIFICATION_INTRO = re.compile(r"(?:补充|说明|澄清)(?:一下)?")
_ILLUSTRATIVE_CONTEXT = re.compile(
    r"(?:请|以下|下面|这里|后面|以上|现在)?(?:只|仅)?(?:把这(?:段|些))?"
    r"(?:当作|当成|视为|作为)(?:一个|个)?(?:例子|示例|演示|假设)"
)
_REPORT_CONTEXT = re.compile(r"(?:以下|下面|这里|后面|以上|接下来)(?:只|仅)?(?:引用|转述|复述)(?:.+)")
_PERSPECTIVE = re.compile(
    r"(?:其实|原本|本来|这里)?(?:(?P<earlier>(?:说|讲|指)的是|"
    r"(?:以上|上面|刚才|这(?:条|个|句话)?)(?:只|仅|原本)?(?:是|指))"
    r"|回到|说回|现在谈|(?:以下|下面)(?:只|仅|原本)?(?:是|指))"
    r"(?P<owner>我(?:们|自己)?|本人|他(?:们|人)?|她(?:们)?|别人|其他队|别队|另一方|"
    r"室友|邻居|同事|朋友|对方|校方|协会)的[\u4e00-\u9fff]{1,35}"
)
_SELF = {"我", "我们", "我自己", "本人"}
_DETACHMENT = re.compile(r"(?:和|与|跟)(?:我(?:们|自己)?|本人)(?:的)?[^，,。！？]{0,18}(?:无关|没有关系)")
_BACK_REFERENCE = re.compile(r"这么|那样|如此|以上|前面|上面|刚才|这(?:条|句|段|件|个)|那(?:条|句|段|件|个)")
_OUTER_CONDITION = re.compile(r"假如|假使|假若|倘若|假定|假设|如果|若|只要|万一|一旦|要是")
_CLOSED_CONDITION = re.compile(r"就|那么|否则|则|才(?:会|能)")
_QUOTE_END = {"「": "」", "『": "』", "“": "”", '"': '"'}
_ATTRIBUTION_COMMAND = re.compile(
    r"(?:上一条|刚才那(?:条|句)|前面那(?:条|句))\s*(?P<opening>[「『“\"])(?P<quoted>[^」』”\"]{1,400})"
    r"(?P<closing>[」』”\"])\s*(?:只|仅)?是"
    r"(?P<owner>同事|朋友|室友|邻居|对方|协会|校方|主办方|工作人员|会计|财务|物业)"
    r"(?:的(?:例子|示例|假设|说法)|(?:说|转述|引用)的)"
    r"[，,]\s*(?P<disavowal>(?:不是|不属于)(?:我(?:们|自己)?|本人)的(?:义务|要求|底线|计划)|"
    rf"{_DETACHMENT.pattern})\s*[。.!！]?"
)
_CIVIL_DATE = rf"(?P<date>\d{{4}}-\d{{2}}-\d{{2}}|{_NUMERAL}{{4}}年{_POSITIONAL_DIGIT}{{1,3}}月{_POSITIONAL_DIGIT}{{1,3}}日)"
_DUE_DATE = re.compile(
    rf"{_TASK}的(?P<deadline_term>(?:提交)?截止日期)(?:是|为)\s*{_CIVIL_DATE}\s*(?P<open>[（(])"
    r"(?P<boundary>(?:不)?(?:含|包含)当天)(?P<close>[）)])"
)
_SUBMISSION_DATE = re.compile(rf"我(?:在|于)\s*{_CIVIL_DATE}\s*(?:实际)?(?:提交了|已提交){_TASK}")
_SUBMISSION_DEADLINES = {"截止日期", "提交截止日期"}


def _perspectives(segments):
    current = False
    for source, _, _ in segments:
        if declared := _PERSPECTIVE.fullmatch(source):
            current = declared["owner"] not in _SELF
        yield current


def _restricting_context(source):
    perspective = _PERSPECTIVE.fullmatch(source)
    return (leading_source_qualifier(source) or _REPORT_HEADER.fullmatch(source) or other_attribution(_unquoted_boundaries(source))
            or _SOURCE_NOTICE.fullmatch(source) or _DRAFT_FRAMING.fullmatch(source)
            or _ILLUSTRATIVE_CONTEXT.fullmatch(source) or _REPORT_CONTEXT.fullmatch(source)
            or _SUFFIX_GUARD.fullmatch(source) or _SCOPE_RESTRICTION.match(source)
            or _OUTER_CONDITION.match(source) and not _CLOSED_CONDITION.search(source)
            or perspective and perspective["owner"] not in _SELF)


def _frame_restricts(frame, start, task_label):
    actor = frame["actor"]
    label_in_frame = bool(task_label and frame["span"]["start"] <= task_label[0] < task_label[1] <= frame["span"]["end"])
    actor_in_label = bool(task_label and actor and task_label[0] <= actor["span"]["start"]
                          < actor["span"]["end"] <= task_label[1])
    guard = frame["guard"]
    return (actor and not actor_in_label or frame["epistemic"] == "COUNTERFACTUAL"
            or frame["epistemic"] == "REPORTED" and not (label_in_frame or actor_in_label)
            or guard and guard["span"]["start"] < start)


def _qualifies(text, segments, perspectives, frames, first, last, *, task_label=None):
    _, start, sentence = segments[first]
    ending, offset, _ = segments[last]
    end = offset + len(ending)
    if perspectives[first] or question_boundary(text, end):
        return False
    if any(start <= frame["span"]["start"] < end and _frame_restricts(frame, start, task_label) for frame in frames):
        return False
    preceding = [part for part, _, number in segments[:first] if number == sentence]
    if first and not preceding:
        preceding = [segments[first - 1][0]]
    if any(_restricting_context(part) for part in preceding):
        return False
    after = last + 1
    if after < len(segments) and _CLARIFICATION_INTRO.fullmatch(segments[after][0]):
        after += 1
    if after >= len(segments):
        return True
    following, _, next_sentence = segments[after]
    if (after + 1 < len(segments) and segments[after + 1][2] == next_sentence
            and _BACK_REFERENCE.search(following) and _DETACHMENT.fullmatch(segments[after + 1][0])):
        return False
    perspective = _PERSPECTIVE.fullmatch(following)
    return not (dependent_source_qualifier(following) or _DRAFT_FRAMING.fullmatch(following)
                or _REPORT_HEADER.fullmatch(following) or _REPORT_OWNERSHIP.fullmatch(following)
                or _DETACHMENT.fullmatch(following)
                or perspective and perspective["earlier"] and perspective["owner"] not in _SELF
                or _SUFFIX_GUARD.fullmatch(following) or _SCOPE_RESTRICTION.match(following)
                or next_sentence == segments[last][2] and _GUARD_OPENERS.match(following))


def _consequence(text, match, start, end, digest, category, **context):
    if match.groupdict().get("task"):
        for part in ("task", "deadline_term"):
            context[part] = source_anchor(match[part], start + match.start(part), digest)
    return {
        "type": category, "authority": "NONE", "source": source_anchor(text[start:end], start, digest),
        **{role: source_anchor(match[role], start + match.start(role), digest) for role in ("trigger", "effect")},
        **context,
    }


def _joined_roles(pattern, text, segments, index):
    source, start, sentence = segments[index]
    if match := pattern.fullmatch(source):
        return match, start + len(source), index
    if index + 1 < len(segments) and segments[index + 1][2] == sentence:
        following, offset, _ = segments[index + 1]
        end = offset + len(following)
        if match := pattern.fullmatch(text[start:end]):
            return match, end, index + 1
    return None


def _segments(text):
    return [(part, start + offset, number)
            for number, (sentence, start) in enumerate(_parts(text, _SENTENCE_ENDS, protect_groups=True))
            for part, offset in _parts(sentence, ",，", protect_groups=True)]


def _task_label(match, start):
    if _TITLE_END.get(match["task_open"]) == match["task_close"]:
        return start + match.start("task"), start + match.end("task")
    return None


def hard_consequences(text, frames, digest):
    if not _EFFECT_MARKER.search(text):
        return []
    readings = []
    segments = _segments(text)
    perspectives = list(_perspectives(segments))
    for index, (_, start, number) in enumerate(segments):
        if joined := _joined_roles(_DISQUALIFICATION, text, segments, index):
            consequence, end, last = joined
            label = _task_label(consequence, start) if consequence["task"] else None
            if ((not consequence["task"] or label)
                    and _qualifies(text, segments, perspectives, frames, index, last, task_label=label)):
                readings.append(_consequence(text, consequence, start, end, digest, "eligibility_loss"))

        if not index or (joined := _joined_roles(_SHORTFALL, text, segments, index)) is None:
            continue
        shortfall, end, last = joined
        prior, prior_start, prior_number = segments[index - 1]
        if (number - prior_number <= 1 and (basis := _FUNDING_BASIS.fullmatch(prior))
                and not question_boundary(text, prior_start + len(prior))
                and _qualifies(text, segments, perspectives, frames, index - 1, last)):
            readings.append(_consequence(
                text, shortfall, start, end, digest, "funding_shortfall",
                basis=source_anchor(prior, prior_start, digest),
                resource=source_anchor(basis["funding"], prior_start + basis.start("funding"), digest),
                payment=source_anchor(basis["payment"], prior_start + basis.start("payment"), digest),
            ))
    return readings


def consequence_obligation(reading):
    source = reading["source"]
    question = "VERIFY_ELIGIBILITY" if reading["type"] == "eligibility_loss" else "VERIFY_FUNDING"
    return occurrence(source["source"], source["span"]["start"], field=reading["type"], subject="",
                      hard=True, condition=reading["trigger"]["source"], reason=question)


def later_consequence_attribution(text, current, prior_text, prior):
    if not prior.get("hard_consequences") or not (command := _ATTRIBUTION_COMMAND.fullmatch(text.strip())):
        return None
    if _QUOTE_END[command["opening"]] != command["closing"]:
        return None
    original, present = prior["raw_turn"], current["raw_turn"]
    if (any(original[key] != present[key] for key in ("session_instance", "authority_generation"))
            or original["revision"] >= present["revision"]
            or sha256(prior_text.encode()).hexdigest() != original["raw_sha256"]
            or sha256(text.encode()).hexdigest() != present["raw_sha256"]):
        return None
    matches = []
    for reading in prior["hard_consequences"]:
        start = reading.get("basis", reading["source"])["span"]["start"]
        end = reading["source"]["span"]["end"]
        if prior_text[start:end] == command["quoted"]:
            matches.append(source_anchor(prior_text[start:end], start, original["raw_sha256"]))
    if len(matches) != 1:
        return None
    [anchor] = matches
    leading = len(text) - len(text.lstrip())
    return {"previous": {"revision": original["revision"], "raw_sha256": original["raw_sha256"], "anchor": anchor},
            "attribution": source_anchor(text.strip(), leading, present["raw_sha256"]), "authority": "NONE"}


def dated_eligibility_sources(text, frames, digest):
    if "截止日期" not in text and "提交" not in text:
        return []
    segments = _segments(text)
    perspectives = list(_perspectives(segments))
    observations = []
    for index, (source, start, _) in enumerate(segments):
        due = _DUE_DATE.fullmatch(source)
        submitted = None if due else _SUBMISSION_DATE.fullmatch(source)
        match = due or submitted
        if not match or not (label := _task_label(match, start)):
            continue
        if not _qualifies(text, segments, perspectives, frames, index, index, task_label=label):
            continue
        if due and (due["open"], due["close"]) not in {("(", ")"), ("（", "）")}:
            continue
        try:
            year, month, day_token = re.split(r"[-年月]", match["date"].removesuffix("日"))
            day = date(int(_number(year)), int(_qualified_number(month)), int(_qualified_number(day_token)))
        except (TypeError, ValueError):
            continue
        reading = {"type": "deadline" if due else "submission", "day": day.isoformat(),
                   "source": source_anchor(source, start, digest),
                   **{part: source_anchor(match[part], start + match.start(part), digest) for part in ("task", "date")}}
        if due:
            reading.update(boundary=source_anchor(due["boundary"], start + due.start("boundary"), digest),
                           deadline_term=source_anchor(due["deadline_term"], start + due.start("deadline_term"), digest),
                           operator="<" if due["boundary"].startswith("不") else "<=")
        observations.append(reading)
    return observations


def _complete_eligibility_sources(turn, text):
    remembered_rules = [reading for reading in turn.get("hard_consequences", ()) if "task" in reading]
    remembered_dates = turn.get("dated_eligibility_sources", [])
    if not remembered_rules and not remembered_dates:
        return None
    raw = turn["raw_turn"]
    if sha256(text.encode()).hexdigest() != raw["raw_sha256"]:
        return None
    digest, frames = raw["raw_sha256"], turn["frames"]
    stated_rules = [reading for reading in hard_consequences(text, frames, digest) if "task" in reading]
    dates = dated_eligibility_sources(text, frames, digest)
    if stated_rules != remembered_rules or dates != remembered_dates:
        return None
    rules = [{"type": "rule", **{part: reading[part] for part in ("source", "task", "trigger", "effect", "deadline_term")}}
             for reading in stated_rules if reading["deadline_term"]["source"] in _SUBMISSION_DEADLINES]
    readings = [*rules, *dates]
    spans = [reading["source"]["span"] for reading in readings]
    if any(not any(span["start"] <= start and start + len(source) <= span["end"] for span in spans)
           for source, start, _ in _segments(text)):
        return None
    return [{**reading, "revision": raw["revision"], "raw_sha256": raw["raw_sha256"]} for reading in readings]


def deadline_eligibility(semantic_turns, messages, *, session_instance, authority_generation):
    roles = {}
    task = None
    oldest = len(messages)
    for index in range(len(messages) - 1, max(-1, len(messages) - 4), -1):
        turn, text = semantic_turns[index], messages[index]
        readings = _complete_eligibility_sources(turn, text)
        if readings is None:
            break
        raw = turn["raw_turn"]
        if (raw["session_instance"], raw["authority_generation"]) != (session_instance, authority_generation):
            break
        names = {reading["task"]["source"] for reading in readings}
        if len(names) != 1:
            return None
        [name] = names
        if task is not None and name != task:
            break
        task = name
        for reading in readings:
            role = reading["type"]
            if role in roles:
                return None
            roles[role] = reading
        oldest = index
    if set(roles) != {"rule", "deadline", "submission"}:
        return None
    if oldest and any(_restricting_context(source) for source, _, _ in _segments(messages[oldest - 1])):
        return None
    return roles


def evaluate_dated_eligibility(sources, as_of, *, confirmed):
    due, submission = sources["deadline"], sources["submission"]
    deadline_day, submitted_day = (date.fromisoformat(item["day"]) for item in (due, submission))
    operator = due["operator"]
    result = {"authority": "NONE", "basis": "USER_CONFIRMED_INPUTS" if confirmed else "RAW_SOURCE_CONDITIONAL",
              "operator": operator, "as_of": as_of.isoformat(),
              "task": due["task"]["source"], "sources": sources,
              "method": f"{FEASIBILITY_METHOD.model_id}@{FEASIBILITY_METHOD.version}"}
    if submitted_day > as_of:
        return {**result, "status": "UNKNOWN", "reason": "SUBMISSION_IN_FUTURE"}
    cutoff = Constraint(id="eligibility-deadline", label="截止日期", threshold=deadline_day.toordinal(), unit="day",
                        operator=operator, source=due["source"]["source"])
    observed = Quantity(lower=submitted_day.toordinal(), upper=submitted_day.toordinal(), unit="day", kind="fact",
                        source=submission["source"]["source"])
    checked, _ = check_constraint(cutoff, observed, None)
    applicability = {"CERTAIN_PASS": "DOES_NOT_APPLY", "CERTAIN_FAIL": "APPLIES"}
    return {**result, "status": applicability[checked], "reason": checked}
