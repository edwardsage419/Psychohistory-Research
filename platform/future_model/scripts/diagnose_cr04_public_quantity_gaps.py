"""Partition frozen public misses and check a descriptive counted-window candidate."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import HARD, span
from psychohistory.decision_language import _COUNT, _CYCLE_UNITS, _SENTENCE_ENDS, _parts, _qualified_number
from psychohistory.decision_semantics import source_anchor


_WINDOW = re.compile(
    rf"(?P<subject>[A-Z](?![A-Za-z]))?\s*"
    rf"(?P<period>(?P<count>{_COUNT})\s*(?:个\s*)?(?P<cycle>天|日|周|星期|礼拜|月|年)(?:内)?)\s*"
    rf"(?P<operator>最多|至少|不超过|不少于)\s*(?P<value>{_COUNT})\s*(?P<unit>(?:个\s*)?(?:小时|钟头)|分钟|次|回)"
    r"(?P<rejected>也不行|也不合适)?"
)
_UNITS = {"小时": "hour", "钟头": "hour", "分钟": "minute", "次": "count", "回": "count"}
_OPERATOR = {"最多": "<=", "不超过": "<=", "至少": ">=", "不少于": ">="}
_CONTINUATION = re.compile(r"^(?:这(?:个|项|条)?(?:范围|限制|要求|说法)?|该(?:要求|限制))?"
                           r"(?:仅供参考|只是(?:举例|示例|转述)|先假定|适用范围|只在|仅在|只对|仅对|改成|实际上)")
_INDEPENDENT_PREFERENCE = re.compile(r"(?:我)?(?:想|希望|更愿意)(?:学|练|读|做|复习)(?:得)?越多越好")


def bounded_windows(text, turn):
    digest = turn["raw_turn"]["raw_sha256"]
    if sha256(text.encode()).hexdigest() != digest:
        return []
    outcomes = []
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    quantities = {(item["span"]["start"], item["span"]["end"]): item for item in turn["candidates"]
                  if item["kind"] == "quantity"}
    for position, (sentence, start) in enumerate(sentences):
        if any(_CONTINUATION.match(later) for later, _ in sentences[position:]):
            continue
        if text[start + len(sentence):start + len(sentence) + 1] in {"?", "？"}:
            continue
        for clause, offset in _parts(sentence, "，,", protect_groups=True):
            pattern = _WINDOW.fullmatch(clause)
            if pattern is None or offset != 0:
                continue
            if clause != sentence:
                tail = sentence[len(clause) + 1:].lstrip()
                if not (pattern["rejected"] and tail.startswith("我说的是") or _INDEPENDENT_PREFERENCE.fullmatch(tail)):
                    continue
            count = _qualified_number(pattern["count"])
            value = _qualified_number(pattern["value"])
            value_span = (start + pattern.start("value"), start + pattern.end("value"))
            native = quantities.get(value_span)
            unit = _UNITS[re.sub(r"^个\s*", "", pattern["unit"])]
            if (count is None or not count.isdecimal() or not 1 <= int(count) <= 1000 or value is None
                    or native is None or native["value"] != value or native["unit"] != unit or native["period"] is not None):
                continue
            if unit == "count" and not value.isdecimal():
                continue
            cycle = _CYCLE_UNITS[pattern["cycle"]]
            period = cycle if count == "1" else f"{count}{cycle}s"
            outcomes.append({"period": period, "cycle": cycle, "count": int(count), "unit": unit, "value": value,
                             "operator": _OPERATOR[pattern["operator"]], "subject": pattern["subject"],
                             "reading": "REJECTED_BOUND" if pattern["rejected"] else "UNANCHORED_WINDOW",
                             "period_anchor": source_anchor(pattern["period"], start + pattern.start("period"), digest),
                             "value_anchor": source_anchor(pattern["value"], value_span[0], digest),
                             "calendar_anchor": None, "authority": "NONE"})
    return outcomes


def fixed_gaps(receipt):
    gaps = {"currency_without_identity": [], "counted_window": [], "implicit_zero": [], "hard_annotation": []}
    for turn in receipt["turns"]:
        for ann in turn["annotations"]:
            row = {"turn": turn["id"], "source": ann["source"], "field": ann["field"]}
            if ann["class"] in HARD and ann["matched_hard_count"] == 0:
                gaps["hard_annotation"].append({**row, "role": ann["class"], "revision": ann["revision_operation"]})
            for observation in ann["numeric"].values():
                if not observation["lexical_value_match"]:
                    assert observation["expected"] == 0
                    gaps["implicit_zero"].append(row)
                if observation["lexical_typed_match"] is False:
                    expected = ann["annotation_unit"]
                    if expected.startswith("CNY"):
                        assert any(item["unit"] is None for item in observation["lexical_values"])
                        group = "currency_without_identity"
                    else:
                        assert expected in {"count/year", "hour/4weeks"}
                        group = "counted_window"
                    gaps[group].append({**row, "value": observation["expected"], "unit": expected})
    assert {group: len(rows) for group, rows in gaps.items()} == {
        "currency_without_identity": 11, "counted_window": 2, "implicit_zero": 3, "hard_annotation": 8,
    }
    return gaps


def readback(view, text):
    turn = view["semantic"]["turns"][-1]
    assert all(span(item, text) is not None for item in turn["candidates"] if item["kind"] == "quantity")
    return {"author": bounded_windows(text, turn),
            "native": [{key: item.get(key) for key in ("source", "value", "unit", "period", "period_scope")}
                       for item in turn["candidates"] if item["kind"] == "quantity"],
            "analysis": view["analysis"] is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text())
    gaps = fixed_gaps(receipt)
    case_ids = {row["turn"] for row in gaps["counted_window"]}
    cases = {row["id"]: row["text"] for row in receipt["turns"] if row["id"] in case_ids}
    checks = {
        "relative_unanchored": ("四周内最多十个小时。", "4weeks"),
        "subject_bound": ("B五个月至少两次。", "5months"),
        "count_window": ("两天内最多五次。", "2days"),
        "explicit_future": ("未来四周最多十小时。", None),
        "explicit_rolling": ("任意连续四周最多十小时。", None),
        "explicit_repeat": ("每四周最多十小时。", None),
        "explicit_current": ("这个月最多十小时。", None),
        "ask": ("四周最多十小时？", None),
        "other_actor": ("同事说，四周最多十小时。", None),
        "conditional": ("如果工作忙，四周最多十小时。", None),
        "quoted": ("‘四周最多十小时’。", None),
        "afterthought": ("四周最多十小时。这个只是举例。", None),
        "reversed_order": ("最多十小时，在四周以内用完。", None),
        "alternative": ("四周最多十小时或者两周最多五小时。", None),
        "same_sentence_addendum": ("四周最多十小时，按团队口径。", None),
        "no_counted_window": ("每年最多十次。", None),
        "ambiguous_decimal_count": ("四周最多一点五次。", None),
        "implicit_money": ("四周最多一万。", None),
    }
    with TemporaryDirectory(prefix="ph-cr04-window-coverage-") as workspace:
        hub = create_conversation_root(Path(workspace), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)

        def replay(text, before=None):
            view = call(hub, "start", question=before or text)
            if before:
                view = call(hub, "turn", view, text=text)
            result = readback(view, text)
            call(hub, "end", view)
            return result

        previous = next(row["text"] for row in receipt["turns"] if row["id"] == "L02.1")
        public = {key: replay(text, previous if key == "L02.2" else None) for key, text in cases.items()}
        assert public["L02.2"]["author"][0]["reading"] == "REJECTED_BOUND"
        assert public["L15.1"]["author"][0]["period"] == "4weeks"
        controls = {name: replay(text) for name, (text, _) in checks.items()}
    for name, (_, period) in checks.items():
        actual = [item["period"] for item in controls[name]["author"]]
        assert actual == ([] if period is None else [period]), (name, actual)
    assert all(not row["analysis"] for row in (*public.values(), *controls.values()))
    print(json.dumps({"model_sha256": DIGEST, "corpora": receipt["corpora"], "gaps": gaps,
                      "public": public, "controls": controls}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
