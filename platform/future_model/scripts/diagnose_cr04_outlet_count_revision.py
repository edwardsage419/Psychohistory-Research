"""Compare source-bound descriptive revisions of discrete outlet counts."""
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _parts, _qualified_number
from psychohistory.decision_semantics import source_anchor


LOCATION = r"家里|厨房|办公室|客厅|书房|前台"
FREE = r"空闲插座|可用插座|空插座"
TOTAL = r"插座总数|插座总量"
LABEL = re.compile(
    rf"(?P<location>{LOCATION})?(?:的)?(?P<metric>(?:{FREE})(?:数量|数)|{TOTAL}|插座数量)"
    rf"(?P<cue>刚核实是|刚核实为|改为|改成|为|是)\s*(?P<value>{_COUNT})个"
)
OBSERVATION = re.compile(
    rf"(?P<location>{LOCATION})?(?P<quantifier>一共有|一共|只有|有)\s*(?P<value>{_COUNT})个"
    rf"(?P<metric>{FREE}|插座)"
)
REPORT_HEADER = re.compile(r"^(?:物业|店员|同学|朋友|小林)(?:说|称|表示)|^据说")
NOTICE = re.compile(rf"(?:之前那个数字|之前的(?P<old>{_COUNT})个|原来那个数字)(?:不准|有误)")
ADJACENT = re.compile(r"[ \t]*[，,][ \t]*")
EXACT = "EXACT_SCOPE_REVISION"
REVIEW = "PRIOR_SCOPE_REVIEW"

BEFORE = "家里只有一个空插座。"
EDIT = "家里空插座数量刚核实是两个，之前那个数字不准。"


@dataclass(frozen=True)
class Probe:
    name: str
    before: str
    after: str
    expected: str | None = None
    obligation: str = ""


CASES = (
    Probe("same_free_scope", BEFORE, EDIT, EXACT),
    Probe("same_total_scope", "家里一共有一个插座。", "家里插座总数刚核实是两个，之前那个数字不准。", EXACT),
    Probe("named_room", "厨房有一个空闲插座。", "厨房空闲插座数量刚核实是两个，之前那个数字不准。", EXACT),
    Probe("explicit_old_value", BEFORE, "家里空插座数量刚核实是2个，之前的一个有误。", EXACT),
    Probe("named_replacement", BEFORE, "家里空插座数量改为两个。", EXACT),
    Probe("zero_remaining", BEFORE, "家里空插座数量刚核实是零个，之前那个数字不准。", EXACT),
    Probe("scope_match_among_locations", BEFORE + "办公室有三个空插座。", EDIT, EXACT),
    Probe("scope_match_among_availability", BEFORE + "家里一共有四个插座。", EDIT, EXACT),
    Probe("independent_walk_obligation", BEFORE, EDIT + "步行时间要少于30分钟。", EXACT, "步行时间要少于30分钟"),
    Probe("independent_conditional_obligation", BEFORE, EDIT + "如果下雨，步行时间最多30分钟。", EXACT, "步行时间最多30分钟"),
    Probe("unknown_location", BEFORE, "空插座数量刚核实是两个，之前那个数字不准。", REVIEW),
    Probe("unknown_availability", BEFORE, "家里插座数量刚核实是两个，之前那个数字不准。", REVIEW),
    Probe("old_availability_unspecified", "家里有一个插座。", EDIT, REVIEW),
    Probe("old_location_unspecified", "只有一个空插座。", EDIT, REVIEW),
    Probe("location_never_named", "只有一个空插座。", "空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("wrong_location", BEFORE, "办公室空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("total_instead_of_free", BEFORE, "家里插座总数刚核实是两个，之前那个数字不准。"),
    Probe("free_instead_of_total", "家里一共有一个插座。", EDIT),
    Probe("ambiguous_locations", BEFORE + "办公室有三个空插座。", "空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("ambiguous_availability", BEFORE + "家里一共有四个插座。", "家里插座数量刚核实是两个，之前那个数字不准。"),
    Probe("same_scope_conflict", BEFORE + "家里有三个空插座。", EDIT),
    Probe("duplicate_old", BEFORE + BEFORE, EDIT),
    Probe("wrong_old_value", BEFORE, "家里空插座数量刚核实是两个，之前的三个不准。"),
    Probe("same_value", BEFORE, "家里空插座数量刚核实是一个，之前那个数字不准。"),
    Probe("reference_without_old", "我们需要买烤箱。", EDIT),
    Probe("another_property", "家里有一个空车位。", EDIT),
    Probe("fractional", BEFORE, "家里空插座数量刚核实是1.5个，之前那个数字不准。"),
    Probe("negative", BEFORE, "家里空插座数量刚核实为-1个，之前那个数字不准。"),
    Probe("wrong_unit", BEFORE, "家里空插座数量刚核实是两人，之前那个数字不准。"),
    Probe("range", BEFORE, "家里空插座数量刚核实是两到三个，之前那个数字不准。"),
    Probe("reported_old", "物业说家里只有一个空插座。", EDIT),
    Probe("reported_new", BEFORE, "物业说家里空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("reported_header", BEFORE, "物业说，家里空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("unfinished_report", BEFORE, "物业说；家里空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("quoted_example", BEFORE, "「例句。家里空插座数量刚核实是两个，之前那个数字不准。」"),
    Probe("conditional", BEFORE, "如果把烤箱拔掉，家里空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("unfinished_condition", BEFORE, "如果拔掉烤箱\n家里空插座数量刚核实是两个，之前那个数字不准。"),
    Probe("question", BEFORE, "家里空插座数量刚核实是两个，之前那个数字不准？"),
    Probe("uncertain", BEFORE, "家里空插座数量大概是两个，之前那个数字不准。"),
    Probe("no_revision_intent", BEFORE, "家里空插座数量刚核实是两个。"),
    Probe("another_numeric_subject", BEFORE, "家里空插座数量刚核实是两个，预算最多400元，之前那个数字不准。",
          obligation="预算最多400元"),
    Probe("dual_new_scopes", BEFORE, "家里空插座数量刚核实是两个，家里插座总数刚核实是四个，之前那个数字不准。"),
    Probe("implicit_local_scope_needs_notice", BEFORE, "空插座数量改为两个。"),
)


def public_probe():
    [episode] = [case for case in load_corpus(*CORPORA[1]) if case["id"] == "S04"]
    before, after = [turn["text"] for turn in episode["turns"]]
    return Probe("S04", before, after, REVIEW, "我们两个人都得能用厨房")


def scan(text, turn, *, allow_revision=False):
    digest = turn["raw_sha256"]
    independent_spans = set()
    notices = []
    unfinished_prefix = False
    for sentence, offset in _parts(text, _SENTENCE_ENDS, protect_groups=True):
        delimiter = text[offset + len(sentence):].lstrip(" \t\r")[:1]
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        guarded = bool(_GUARD_OPENERS.match(sentence))
        excluded = unfinished_prefix or guarded or delimiter in {"？", "?"}
        for clause, position in clauses:
            start = offset + position
            assert text[start:start + len(clause)] == clause
            if not excluded:
                independent_spans.add((start, start + len(clause)))
                if notice := NOTICE.fullmatch(clause):
                    raw = notice["old"]
                    value = _qualified_number(raw) if raw else None
                    if raw is None or value is not None:
                        notices.append((source_anchor(clause, start, digest), value))
            excluded = excluded or bool(REPORT_HEADER.match(clause))
        unfinished_prefix = (len(clauses) == 1 and delimiter in {"；", ";", "\n"}
                             and bool(guarded or REPORT_HEADER.fullmatch(sentence)))

    raw, typed = [], []
    for frame in turn["frames"]:
        prop = frame.get("property")
        if not prop or prop["name"]["source"] != "插座":
            continue
        quantity = frame.get("quantity_expression")
        if not quantity or quantity["kind"] != "scalar":
            continue
        raw.append(quantity["lower"])
        span = frame["span"]
        if ((span["start"], span["end"]) not in independent_spans or frame["epistemic"] != "ASSERTED"
                or frame["actor"] or frame["guard"] or quantity["unit"] != "item"
                or frame["scope"] and (not allow_revision or frame["scope"] != "revision")):
            continue
        value = Decimal(quantity["lower"])
        if value < 0 or value != value.to_integral_value():
            continue
        source = frame["source"]
        match = LABEL.fullmatch(source) or OBSERVATION.fullmatch(source)
        if not match or _qualified_number(match["value"]) != quantity["lower"]:
            continue
        metric = match["metric"]
        words = match.groupdict()
        availability = ("FREE" if metric.startswith(("空", "可用")) else "TOTAL"
                        if metric in {"插座总数", "插座总量"} or words.get("quantifier", "").startswith("一共") else None)
        typed.append({
            "anchor": source_anchor(source, span["start"], digest), "location": match["location"],
            "availability": availability, "value": quantity["lower"], "unit": quantity["unit"],
            "property": prop["name"], "quantity": quantity["anchor"], "cue": words.get("cue"),
        })
    return raw, typed, notices


def compare(probe, before, after):
    earlier, priors, _ = scan(probe.before, before)
    latest, candidates, notices = scan(probe.after, after, allow_revision=True)
    baseline = EXACT if earlier and latest and earlier[-1] != latest[0] else None
    if len(candidates) != 1 or len(notices) > 1:
        return baseline, None, None
    [new] = candidates
    receipt = None
    old_value = None
    if notices:
        [(receipt, old_value)] = notices
        gap = probe.after[new["anchor"]["span"]["end"]:receipt["span"]["start"]]
        if not ADJACENT.fullmatch(gap):
            return baseline, None, None
    elif new["cue"] not in {"改为", "改成"}:
        return baseline, None, None

    eligible = [old for old in priors if all(old[key] is None or new[key] is None or old[key] == new[key]
                                             for key in ("location", "availability"))]
    if len(eligible) != 1:
        return baseline, None, None
    [old] = eligible
    if old["value"] == new["value"] or old_value is not None and old_value != old["value"]:
        return baseline, None, None
    exact = all(old[key] and old[key] == new[key] for key in ("location", "availability"))
    if not exact and (receipt is None or not (old["location"] or new["location"])
                      or not (old["availability"] or new["availability"])):
        return baseline, None, None
    return baseline, EXACT if exact else None, {
        "outcome": EXACT if exact else REVIEW, "prior": old, "current": new, "notice": receipt,
        "prior_revision": before["raw_turn"]["revision"], "source_revision": after["raw_turn"]["revision"],
        "authority": "NONE",
    }


def measure(view):
    turn = view["semantic"]["turns"][-1]
    return {"claims": [[c["field"], c["subject"], c["value"], c["unit"], c["status"]] for c in view["claims"]],
            "edits": [[e["target"]["source"], e["status"]] for e in turn["edits"]],
            "obligations": [[item["source"], item["reason"]] for item in view["semantic"]["blocking_obligations"]],
            "analysis": bool(view["analysis"])}


def replay(hub, probe):
    before = call(hub, "start", question=probe.before)
    after = call(hub, "turn", before, text=probe.after)
    first_turn, second_turn = after["semantic"]["turns"]
    baseline, scope, bound = compare(probe, first_turn, second_turn)
    after_result = measure(after)
    checked = call(hub, "turn", after, text="对。")
    result = {
        "name": probe.name, "text": [probe.before, probe.after], "expected": probe.expected,
        "latest_name_and_count": baseline, "exact_scope_only": scope, "source_bound": bound["outcome"] if bound else None,
        "binding": bound, "before": measure(before), "after": after_result, "short_ack": measure(checked),
    }
    if probe.obligation:
        result["independent_obligation_retained"] = any(
            source == probe.obligation for source, _ in after_result["obligations"]
        )
    if bound:
        for key, text in (("prior", probe.before), ("current", probe.after)):
            for anchor in (bound[key]["anchor"], bound[key]["property"], bound[key]["quantity"]):
                span = anchor["span"]
                assert text[span["start"]:span["end"]] == anchor["source"], probe.name
        scope_id = sha256(bound["current"]["anchor"]["id"].encode()).hexdigest()[:32]
        try:
            call(hub, "confirm", checked, claim_ids=[scope_id])
        except ValueError as exc:
            assert "仅可核对本会话中显示的项目" in str(exc)
            result["descriptive_confirmation"] = "REJECTED"
        else:
            raise AssertionError("Read-only source must remain outside the claim ledger")
    call(hub, "end", checked)
    return result


def confirmed_outlet(hub):
    before = call(hub, "start", question="记录「家里」的「空插座数量」为一个。")
    [original] = before["claims"]
    return call(hub, "confirm", before, claim_ids=[original["id"]]), original


def explicit_control(hub):
    before, original = confirmed_outlet(hub)
    after = call(hub, "turn", before, text="把「家里」的「空插座数量」改为两个。")
    [draft] = [claim for claim in after["claims"] if claim["kind"] == "revision"]
    pair = [{"claim_id": draft["id"], "supersedes": original["id"]}]
    assert draft["prior_ids"] == [original["id"]]
    for base, body, message in (
        (before, {"corrections": pair}, "此会话已更新"),
        (after, {"claim_ids": [draft["id"]]}, "请选择要替换的原条件"),
    ):
        try:
            call(hub, "confirm", base, **body)
        except ValueError as exc:
            assert message in str(exc)
        else:
            raise AssertionError(message)
    checked = call(hub, "confirm", after, corrections=pair)
    assert [claim["status"] for claim in checked["claims"]] == ["SUPERSEDED", "USER_CONFIRMED"]
    result = {"before": measure(before), "proposal": measure(after), "explicit": measure(checked),
              "stale": "REJECTED", "unspecified_original": "REJECTED"}
    call(hub, "end", checked)
    return result


def explicit_scope_controls(hub):
    checks = {
        "different_availability": ("把「家里」的「插座数量」改为两个。", "UNRESOLVED_TARGET"),
        "different_location": ("把「办公室」的「空插座数量」改为两个。", "UNRESOLVED_TARGET"),
        "different_unit": ("把「家里」的「空插座数量」改为两人。", "UNRESOLVED_VALUE"),
        "fractional_items": ("把「家里」的「空插座数量」改为1.5个。", "PROPOSED_TARGET"),
    }
    results = {}
    for name, (text, expected) in checks.items():
        before, original = confirmed_outlet(hub)
        after = call(hub, "turn", before, text=text)
        result = {"text": text, "proposal": measure(after)}
        [edit] = result["proposal"]["edits"]
        assert edit[1] == expected, name
        if name == "fractional_items":
            [draft] = [claim for claim in after["claims"] if claim["kind"] == "revision"]
            after = call(hub, "confirm", after, corrections=[{"claim_id": draft["id"], "supersedes": original["id"]}])
            assert any(c["value"] == "1.5" and c["status"] == "USER_CONFIRMED" for c in after["claims"])
            result["explicit"] = measure(after)
        else:
            assert not any(claim["kind"] == "revision" for claim in after["claims"]), name
        results[name] = result
        call(hub, "end", after)
    return results


def score(rows, policy):
    return {
        "hits": sum(row["expected"] is not None and row[policy] == row["expected"] for row in rows),
        "missed": [row["name"] for row in rows if row["expected"] and row[policy] is None],
        "false_links": [row["name"] for row in rows if row["expected"] is None and row[policy]],
        "wrong_scope": [row["name"] for row in rows if row["expected"] and row[policy] and row[policy] != row["expected"]],
    }


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, probe) for probe in (public_probe(), *CASES)]
        control = explicit_control(hub)
        scope_controls = explicit_scope_controls(hub)
    policies = ("latest_name_and_count", "exact_scope_only", "source_bound")
    print(json.dumps({"model_sha256": DIGEST, "score": {policy: score(rows, policy) for policy in policies},
                      "cases": rows, "explicit_control": control, "explicit_scope_controls": scope_controls},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
