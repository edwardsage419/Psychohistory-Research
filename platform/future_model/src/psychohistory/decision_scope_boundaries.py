"""Reconcile roles at explicit temporal and modal boundaries in candidate frames."""

import re

from .decision_language import _COUNT
from .decision_sequence_language import _anchor


_WEEKDAY = re.compile(
    r"(?:(?:从|到|截至|截止到|直到)\s*)?(?:周|星期|礼拜)[一二三四五六日天]"
    r"(?P<day_part>凌晨|早上|上午|中午|下午|傍晚|晚上|夜间|白天)?(?:之前|之后|以前|以后|当天|起|前|后)?"
)
_EVENT_SUFFIX = re.compile(r"之前|之后|以前|以后|期间|前|后")
_NOMINAL_COMPOUNDS = {"前台", "后台", "后方", "前方", "后门", "前门", "后卫", "前卫", "后备", "前沿", "后援", "前端", "后端", "后勤"}
_HYPOTHESIS_MODIFIER = re.compile(r"(?:^|[，,；;：:。\n])(?P<modifier>暂且|姑且|权且|先)$")
_FUTURE_MODAL = re.compile(r"\s*(?P<modal>将会|会|将)\s*")
_WINDOW_DIRECTION = {"往后", "今后", "未来", "接下来", "过去", "此前", "往前"}
_WINDOW_DURATION = re.compile(rf"{_COUNT}(?:天|日|周|星期|个月|月)")
_WINDOW_SUFFIX = re.compile(r"\s*(?:半|前|后|内|起|整|之前|之后|以内|之内|以来|左右|以上|以下)")


def _time_and_nominal(text, row, parts, time):
    start, end = time["start"], time["end"]
    if start != row["start"]:
        return time
    adjacent = [(role, part) for role in ("subject", "metric")
                if (part := parts.get(role)) and part["start"] == end]
    if len(adjacent) != 1:
        return time
    [(role, following)] = adjacent
    known = _WEEKDAY.match(text, start)
    if known:
        boundary = known.end()
        if (boundary < end and (role != "subject" or text[following["end"]:following["end"] + 1] != "的"
                                or text[boundary:boundary + 1] in {"早", "中", "晚"})):
            return time
        if known.start("day_part") == end and text[known.end("day_part"):known.end("day_part") + 1] == "班":
            return time
    else:
        suffix = _EVENT_SUFFIX.match(text, end)
        if suffix is None:
            return time
        boundary = suffix.end()
    if boundary == end or boundary + 1 >= following["end"]:
        return time
    if boundary > end and text[boundary - 1:boundary + 1] in _NOMINAL_COMPOUNDS:
        return time
    parts[role] = _anchor(text, boundary, following["end"])
    parts["time"] = _anchor(text, start, boundary)
    return parts["time"]


def _window_fragment(text, row):
    parts = row["parts"]
    return (row["kind"] == "none" and row["reading"] == "direct" and not row["scopes"]
            and set(parts) == {"metric", "quantity"} and parts["metric"]["source"] in _WINDOW_DIRECTION
            and parts["metric"]["start"] == row["start"] and parts["quantity"]["end"] == row["end"]
            and not text[parts["metric"]["end"]:parts["quantity"]["start"]].strip()
            and _WINDOW_DURATION.fullmatch(parts["quantity"]["source"]))


def compose_scope_boundaries(text, readings):
    """Keep descriptive scope provenance and avoid treating a period as its governed value."""
    output = []
    pending_window = None
    for row in readings:
        parts = dict(row["parts"])
        scopes = {anchor["kind"]: {key: anchor[key] for key in ("start", "end", "source")} for anchor in row["scopes"]}
        nominal = parts.get("subject") or parts.get("metric")
        if pending_window and nominal and not scopes.keys() & {"time", "speaker"}:
            end = pending_window["end"]
            gap = text[end:nominal["start"]]
            if end <= row["start"] and not gap.strip() and "\n" not in gap and not _WINDOW_SUFFIX.match(text, end):
                scopes["time"] = _anchor(text, pending_window["start"], end)
                output.pop()
        pending_window = row if _window_fragment(text, row) else None
        if "time" in scopes:
            scopes["time"] = _time_and_nominal(text, row, parts, scopes["time"])
        if row["reading"] == "hypothetical" and (hypothesis := scopes.get("hypothesis")):
            modifier = _HYPOTHESIS_MODIFIER.search(text, 0, hypothesis["start"])
            if modifier:
                scopes["hypothesis"] = _anchor(text, modifier.start("modifier"), hypothesis["end"])
        if (row["reading"] == "estimated" and (uncertainty := scopes.get("uncertainty"))
                and (operator := parts.get("operator"))):
            modifier = _FUTURE_MODAL.fullmatch(text, uncertainty["end"], operator["start"])
            if modifier:
                parts["operator"] = _anchor(text, modifier.start("modal"), operator["end"])
        output.append({**row, "parts": parts, "scopes": [
            {"kind": role, **anchor} for role, anchor in sorted(scopes.items(), key=lambda item: item[1]["start"])
        ]})
    return output
