"""Recognize bounded, unanchored count periods and rejected comparisons."""

from hashlib import sha256
import re

from .decision_language import _COUNT, _CYCLE_UNITS, _SENTENCE_ENDS, _parts, _qualified_number
from .decision_quantities import quantity_expression
from .decision_semantics import fingerprint, source_anchor


_WINDOW = re.compile(
    rf"(?P<subject>[A-Z](?![A-Za-z]))?\s*"
    rf"(?P<period>(?P<count>{_COUNT})\s*(?P<cycle>天|周|年|(?:个\s*)?(?:星期|礼拜)|个\s*月)(?:内)?)\s*"
    rf"(?P<operator>最多|至少|不超过|不少于)\s*(?P<value>{_COUNT})\s*(?P<unit>(?:个\s*)?(?:小时|钟头)|分钟|次|回)"
    r"(?P<rejected>也不行|也不合适)?"
)
_UNITS = {"小时": "hour", "钟头": "hour", "分钟": "minute", "次": "count", "回": "count"}
_OPERATOR = {"最多": "<=", "不超过": "<=", "至少": ">=", "不少于": ">="}
_CONTINUATION = re.compile(r"^(?:这(?:个|项|条)?(?:范围|限制|要求|说法)?|该(?:要求|限制))?"
                           r"(?:仅供参考|只是(?:一个)?(?:举例|示例|例子|转述|假设)|只(?:适用|用于)|仅(?:适用|用于)|"
                           r"先假定|假设|(?:下面只是)?举(?:个|一个)?例|适用范围|"
                           r"只在|仅在|只对|仅对|改成|实际上|如果|要是|或(?:者)?|"
                           r"是(?:同事|老师|朋友|对方)(?:的口径|说的)|"
                           r"(?:同事|老师|朋友|对方)(?:刚|曾经)?(?:说|建议|提议))")
_INDEPENDENT_PREFERENCE = re.compile(r"(?:我)?(?:想|希望|更愿意)(?:学|练|读|做|复习)(?:得)?越多越好")
_DATED_SCOPE = re.compile(r"从[^，,；;]{0,18}(?:日|号|今天|明天|周[一二三四五六日天])(?:起|算|开始)|(?:今天|明天|后天)起")


def counted_window_candidates(text, turn):
    """Read a counted interval without supplying a calendar or decision authority."""
    digest = turn["raw_turn"]["raw_sha256"]
    if not any(operator in text for operator in _OPERATOR) or sha256(text.encode()).hexdigest() != digest:
        return []
    outcomes = []
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    quantities = {(item["span"]["start"], item["span"]["end"]): item for item in turn["candidates"]
                  if item["kind"] == "quantity"}
    if any(_CONTINUATION.match(sentence) or _DATED_SCOPE.search(sentence) for sentence, _ in sentences):
        return []
    for sentence, start in sentences:
        if re.match(r"[^\S\n]*[?？]", text[start + len(sentence):]):
            continue
        for clause, offset in _parts(sentence, "，,", protect_groups=True):
            pattern = _WINDOW.fullmatch(clause)
            if pattern is None or offset != 0:
                continue
            if clause != sentence:
                tail = re.sub(r"^\s*[，,]\s*", "", sentence[len(clause):], count=1)
                if not (pattern["rejected"] and tail.startswith("我说的是") or _INDEPENDENT_PREFERENCE.fullmatch(tail)):
                    continue
            count = _qualified_number(pattern["count"])
            value = _qualified_number(pattern["value"])
            value_span = (start + pattern.start("value"), start + pattern.end("value"))
            native = quantities.get(value_span)
            unit = _UNITS[re.sub(r"^个\s*", "", pattern["unit"])]
            unit_anchor = source_anchor(pattern["unit"], start + pattern.start("unit"), digest)
            if (count is None or not count.isdecimal() or not 1 <= int(count) <= 1000 or value is None
                    or native is None or native["value"] != value or native["unit"] != unit
                    or native.get("unit_anchor") != unit_anchor):
                continue
            if unit == "count" and not value.isdecimal():
                continue
            cycle = _CYCLE_UNITS[re.sub(r"^个\s*", "", pattern["cycle"])]
            period = cycle if count == "1" else f"{count}{cycle}s"
            window = {"period": period, "cycle": cycle, "count": int(count), "unit": unit, "value": value,
                      "operator": _OPERATOR[pattern["operator"]], "subject": pattern["subject"],
                      "reading": "REJECTED_BOUND" if pattern["rejected"] else "UNANCHORED_WINDOW",
                      "anchor": source_anchor(clause, start, digest), "unit_anchor": unit_anchor,
                      "operator_anchor": source_anchor(pattern["operator"], start + pattern.start("operator"), digest),
                      "period_anchor": source_anchor(pattern["period"], start + pattern.start("period"), digest),
                      "value_anchor": source_anchor(pattern["value"], value_span[0], digest),
                      "calendar_anchor": None, "authority": "NONE"}
            if native["period"] is None or (native["period"] == period and native.get("period_scope") == _basis(window)):
                outcomes.append(window)
    return outcomes


def _coordinates(anchor):
    span = anchor["span"]
    return span["start"], span["end"]


def _basis(window):
    return {"kind": "UNANCHORED_WINDOW", "cycle": window["cycle"], "count": window["count"],
            "direction": None, "anchor": window["period_anchor"], "reading": window["reading"],
            "calendar_anchor": None, "authority": "NONE"}


def bind_counted_windows(text, turn):
    """Publish one consistent, grounded quantity reading for each verified window."""
    windows = counted_window_candidates(text, turn)
    if not windows:
        return
    quantities = {_coordinates(item): item for item in turn["candidates"] if item["kind"] == "quantity"}
    expressions = {}
    for window in windows:
        value_span = _coordinates(window["value_anchor"])
        amount = {**quantities[value_span], "period": window["period"],
                  "period_anchor": window["period_anchor"], "period_scope": _basis(window)}
        quantities[value_span] = amount
        start, end = _coordinates(window["period_anchor"])
        for (left, right), item in quantities.items():
            if start <= left < right <= end:
                quantities[left, right] = {**item, "scope_component": True}
        amount_start = value_span[0]
        amount_end = window["unit_anchor"]["span"]["end"]
        expression = quantity_expression(text[amount_start:amount_end], amount_start, [amount], turn["raw_sha256"])
        if expression:
            expressions[window["anchor"]["id"]] = expression
    turn["counted_window_candidates"] = windows
    turn["candidates"] = [quantities[_coordinates(item)] if item["kind"] == "quantity" else item
                          for item in turn["candidates"]]
    for frame in turn["frames"]:
        if expression := expressions.get(frame["id"]):
            frame["quantities"] = [quantities[_coordinates(item)] for item in frame["quantities"]]
            frame["quantity_expression"] = expression


_QUALIFIER = re.compile(
    r"(?P<reference>这项每周工时上限|这项每周工时下限|这个上限|这个限制|这)\s*"
    r"(?:(?P<example>只是(?:个|一个)?(?:例子|示例))|(?P<rejection>(?:也)?(?:不行|不合适|不能接受)))[。！!]?"
)
_EXPLICIT = {"这项每周工时上限": "hours_max", "这项每周工时下限": "hours_min"}
_DIRECT_WEEKLY_BOUND = re.compile(
    rf"(?:我|本人)?\s*每\s*(?:个\s*)?(?:周|星期|礼拜)\s*"
    rf"(?:工作|工时)?\s*(?:最多|不超过|至少|不少于)\s*(?:工作)?\s*{_COUNT}\s*(?:个\s*)?(?:小时|钟头|时)"
)


def weekly_followup_candidate(text, raw, prior_texts, prior_turns, claims):
    """Locate one preceding source eligible for a descriptive status distinction."""
    statement = _QUALIFIER.fullmatch(text.strip())
    if statement is None or sha256(text.encode()).hexdigest() != raw["raw_sha256"]:
        return None
    prior_text = prior_texts[-1]
    prior_turn = prior_turns[-1]
    previous = prior_turn["raw_turn"]
    if (previous["session_instance"] != raw["session_instance"]
            or previous["authority_generation"] != raw["authority_generation"]
            or sha256(prior_text.encode()).hexdigest() != previous["raw_sha256"]):
        return None
    explicit = _EXPLICIT.get(statement["reference"])
    field = explicit or ("hours_max" if statement["reference"] == "这个上限" else None)
    counted = [item for item in claims if item["field"] in {"hours_max", "hours_min"} and item["unit"] == "hours/week"
               and item["kind"] in {"constraint", "strict_constraint"}
               and item["status"] in {"PROVISIONAL", "USER_CONFIRMED"}]
    candidates = []
    for item in prior_turn["obligations"]:
        source = item["source"]
        span = item["span"]
        if (not item["hard"] or item["reason"] != "AWAITING_CONFIRMATION" or item["condition"] or item["reference"]
                or not _DIRECT_WEEKLY_BOUND.fullmatch(source) or prior_text[span["start"]:span["end"]] != source
                or field is not None and item["field"] != field
                or not explicit and prior_text.strip().rstrip("。！!").strip() != source):
            continue
        repeated = [previous["revision"]]
        lineage = repeated.copy()
        consecutive = True
        for older_text, older_turn in reversed(list(zip(prior_texts[:-1], prior_turns[:-1], strict=True))):
            older = older_turn["raw_turn"]
            if (older_text != prior_text or older["raw_sha256"] != previous["raw_sha256"]
                    or older["session_instance"] != raw["session_instance"]
                    or older["authority_generation"] != raw["authority_generation"] or item not in older_turn["obligations"]):
                consecutive = False
                continue
            lineage.append(older["revision"])
            if consecutive:
                repeated.append(older["revision"])
        matches = [claim for claim in counted if fingerprint(claim) in item["matches"]
                   and claim["source_revision"] in (lineage if claim["status"] == "USER_CONFIRMED" else repeated)]
        if len(matches) == 1:
            [bound] = matches
            sources = lineage if bound["status"] == "USER_CONFIRMED" else repeated
            candidates.append({**source_anchor(source, span["start"], previous["raw_sha256"]),
                               "revision": previous["revision"], "claim_id": bound["id"], "claim_status": bound["status"],
                               **({"repeated_revisions": sorted(sources[1:])} if len(sources) > 1 else {})})
    if len(candidates) != 1:
        return None
    [prior] = candidates
    offset = len(text) - len(text.lstrip())
    return {"prior": prior, "qualification": source_anchor(statement[0], offset, raw["raw_sha256"]),
            "kind": "EXAMPLE" if statement["example"] else "REJECTED", "authority": "NONE"}
