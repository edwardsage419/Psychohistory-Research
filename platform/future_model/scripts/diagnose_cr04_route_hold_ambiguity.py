"""Compare walk-limit holds for competing prior routes and adjacent attribution."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, confirmed_control, create_conversation_root
from diagnose_cr04_unnamed_route_revision import BARE, CLINIC, EDIT, STATION, WEEKDAY, WEEKEND, named_control, public_probe
from psychohistory.decision_cognition import _DESTINATION_BOUND, _INDEPENDENT_CONTINUATION
from psychohistory.decision_language import _COUNT, _SENTENCE_ENDS, _parts, _qualified_number
from psychohistory.decision_route_scope import _EDIT, _independent_source, _source_matches
from psychohistory.decision_semantics import source_anchor


GENERIC = "步行最多二十分钟。"
REPORT = "这是朋友转述的。"
OPTION_STATION = "方案甲必须离车站步行十五分钟以内。"
OPTION_CLINIC = "方案乙必须离诊所步行二十分钟以内。"
THIRD_PARTY = re.compile(
    r"(?:这是|这话是|这条(?:步行上限)?更正是)\s*(?P<speaker>[\u4e00-\u9fff]{1,12}?)"
    r"\s*(?P<cue>说|称|转述|表示|告诉我)的"
)
REPORT_HEADER = re.compile(r"(?P<speaker>[\u4e00-\u9fff]{1,8}?)(?P<cue>说|称|表示|转述)[:：]?")
NUMBERED_REPORT = re.compile(rf"(?P<number>{_COUNT})\s*分钟是(?P<speaker>[\u4e00-\u9fff]{{1,12}}?)的(?:建议|说法)")
STRICT_ROUTE = re.compile(
    rf"(?P<time_scope>工作日|周末)?(?:任何一套都)?必须离[\u4e00-\u9fff]{{1,12}}?步行(?:少于|低于|不到)\s*(?P<value>{_COUNT}\s*分钟)"
)
SELF = {"我", "本人", "我本人", "我自己"}
INACTIVE = {"WITHDRAWN", "SUPERSEDED", "DISMISSED", "OBSOLETE"}


@dataclass(frozen=True)
class Probe:
    name: str
    prior: tuple[str, ...]
    change: str
    expected: str
    confirm: str = ""
    source: str = BARE
    obligation: str = ""
    withdraw: str = ""


def probe(name, prior, change, expected, **kwargs):
    return Probe(name, (prior,) if isinstance(prior, str) else prior, change, expected, **kwargs)


CASES = (
    probe("single_previous_route", STATION, EDIT, "HOLD"),
    probe("two_destinations", STATION + CLINIC, EDIT, "HOLD"),
    probe("confirmed_two_destinations", STATION + CLINIC, EDIT, "HOLD", confirm="route"),
    probe("earlier_competing_route", (CLINIC, WEEKEND), EDIT, "HOLD", confirm="route"),
    probe("two_time_scopes", WEEKDAY + WEEKEND, EDIT, "HOLD"),
    probe("same_destination_conflicting_amounts", STATION + STATION.replace("十五", "十八"), EDIT, "HOLD"),
    probe("duplicate_raw_route", STATION + STATION, EDIT, "HOLD"),
    probe("route_plus_option_specific_route", STATION + OPTION_CLINIC, EDIT, "HOLD"),
    probe("two_option_specific_routes", OPTION_STATION + OPTION_CLINIC, EDIT, "HOLD"),
    probe("two_routes_with_budget", STATION + CLINIC, EDIT + "预算最多400元。", "HOLD", obligation="预算最多400元"),
    probe("two_routes_with_conditional_wait", STATION + CLINIC, EDIT + "如果下雨，最多排队十分钟。", "HOLD",
          obligation="最多排队十分钟"),
    probe("report_after_edit", STATION, BARE + "。" + REPORT, "HOLD", confirm="route"),
    probe("report_after_other_conditions", STATION, EDIT + REPORT, "HOLD"),
    probe("report_without_route", "先整理资料。", BARE + "。" + REPORT, "HOLD"),
    probe("report_of_linked_generic", GENERIC, BARE + "。这是朋友说的。", "HOLD", confirm="generic"),
    probe("report_of_generic_and_route", (GENERIC, STATION), EDIT + REPORT, "HOLD", confirm="both"),
    probe("named_attribution", STATION, BARE + "。这条步行上限更正是同事说的。", "HOLD"),
    probe("semicolon_report", STATION, "朋友说；" + EDIT, "HOLD"),
    probe("cross_line_report", STATION, "朋友转述\n" + EDIT, "HOLD"),
    probe("one_named_one_strict", STATION + "必须离诊所步行少于十分钟。", EDIT, "HOLD"),
    probe("strict_and_inclusive_with_budget", STATION + "必须离诊所步行不到十分钟。", EDIT + "预算最多400元。",
          "HOLD", obligation="预算最多400元"),
    probe("colloquial_report", STATION, BARE + "。十二分钟是同事的建议。", "HOLD"),
    probe("colloquial_report_of_linked_generic", GENERIC, BARE + "。十二分钟是同事的建议。", "HOLD", confirm="generic"),
    probe("numeric_ascii_report", GENERIC, BARE + "。12分钟是同事的说法。", "HOLD", confirm="generic"),
    probe("relayed_by_self_on_generic", GENERIC, BARE + "。这是我转述的。", "HOLD", confirm="generic"),
    probe("generic_only", GENERIC, EDIT, "KEEP", confirm="generic"),
    probe("generic_with_two_confirmed_routes", (GENERIC, STATION + CLINIC), EDIT, "KEEP", confirm="both"),
    probe("provisional_generic_with_routes", STATION + CLINIC + GENERIC, EDIT, "KEEP"),
    probe("direct_generic_after_two_routes", STATION + CLINIC, "步行最多十二分钟。", "KEEP", source="步行最多十二分钟"),
    probe("explicit_self_attribution", GENERIC, BARE + "。这是我说的。", "KEEP", confirm="generic"),
    probe("different_numeric_attribution", GENERIC, BARE + "。十分钟是同事的建议。", "KEEP", confirm="generic"),
    probe("numeric_self_attribution", GENERIC, BARE + "。十二分钟是我本人的建议。", "KEEP", confirm="generic"),
    probe("numeric_attribution_of_other_activity", GENERIC, BARE + "。排队十二分钟是同事的建议。", "KEEP", confirm="generic"),
    probe("quoted_suffix_is_not_attribution", GENERIC, BARE + "。『这是朋友转述的。』", "KEEP", confirm="generic"),
    probe("unrelated_reporting_sentence", GENERIC, BARE + "。朋友说要签合同。", "KEEP", confirm="generic"),
    probe("report_belongs_to_budget", "先整理资料。", BARE + "。预算最多400元。" + REPORT, "KEEP"),
    probe("ordinary_generic_without_route", "先整理资料。", EDIT, "KEEP"),
    probe("old_routes_across_irrelevant_turn", (STATION + CLINIC, "预算最多400元。"), EDIT, "KEEP"),
    probe("older_report_is_independent", ("朋友说要签合同。", GENERIC), EDIT, "KEEP", confirm="generic"),
    probe("all_routes_withdrawn", STATION, EDIT, "KEEP", confirm="route", withdraw="车站"),
    probe("actual_generic_with_old_route_withdrawn", (STATION, GENERIC), EDIT, "KEEP", confirm="both", withdraw="车站"),
    probe("conditional_current", STATION + CLINIC, "如果下雨，" + EDIT, "NO_DRAFT"),
    probe("quoted_current", STATION + CLINIC, "「例句。" + EDIT + "」", "NO_DRAFT"),
    probe("strict_current", STATION, "步行上限改为少于十二分钟。", "NO_DRAFT", source="步行上限改为少于十二分钟"),
    probe("timed_two_destinations", "周末" + STATION + "周末" + CLINIC, "周末" + BARE + "。", "NO_DRAFT",
          source="周末" + BARE),
    probe("same_sentence_attribution", STATION, BARE + "，这是朋友说的。", "NO_DRAFT"),
    probe("relayed_by_self", STATION, BARE + "。这是我转述的。", "HOLD"),
    probe("named_destination_follows_multi_route", STATION + CLINIC, "车站的步行上限改为十二分钟。", "NO_DRAFT",
          source="车站的步行上限改为十二分钟"),
)


def third_party_reference(text, target, digest, *, value=None):
    clauses = [(clause, offset + index) for sentence, offset in _parts(text, _SENTENCE_ENDS, protect_groups=True)
               for clause, index in _parts(sentence, "，,", protect_groups=True)]
    for index, (phrase, start) in enumerate(clauses):
        if phrase != target["source"] or start != target["span"]["start"]:
            continue
        if index:
            header, position = clauses[index - 1]
            separator = text[position + len(header):start].strip(" \t\r")
            preceding = REPORT_HEADER.fullmatch(header) if separator in {"；", ";", "\n"} else None
            if preceding and (preceding["speaker"] not in SELF or preceding["cue"] == "转述"):
                return source_anchor(header, position, digest)
        for suffix, position in clauses[index + 1:]:
            if _INDEPENDENT_CONTINUATION.fullmatch(suffix):
                continue
            report = THIRD_PARTY.fullmatch(suffix)
            if report and (report["speaker"] not in SELF or report["cue"] == "转述"):
                return source_anchor(suffix, position, digest)
            numeric = NUMBERED_REPORT.fullmatch(suffix) if value is not None else None
            if numeric and numeric["speaker"] not in SELF and _qualified_number(numeric["number"]) == value:
                return source_anchor(suffix, position, digest)
            break
    return None


def competing_routes(texts, previous, current, claims, timing, *, include_strict=False):
    inactive = {(c["source_revision"], c["source"]) for c in claims if c["status"] in INACTIVE
                and c["field"].startswith("route_walk_max:")}
    identity = current["raw_turn"]
    anchors = []
    for text, turn in zip(texts, previous, strict=True):
        raw = turn["raw_turn"]
        if (raw["session_instance"] != identity["session_instance"]
                or raw["authority_generation"] != identity["authority_generation"] or raw["revision"] >= identity["revision"]):
            continue
        for frame in turn["frames"]:
            route = frame.get("destination_bound")
            subject = frame["subject"]
            text_without_subject = frame["source"].removeprefix(subject).strip()
            option = _DESTINATION_BOUND.fullmatch(text_without_subject) if subject and text_without_subject != frame["source"] else None
            strict = STRICT_ROUTE.fullmatch(text_without_subject) if include_strict and frame["operator"] == "<" else None
            if strict:
                quantity = frame.get("quantity_expression", {})
                if (quantity.get("kind") != "scalar" or quantity.get("unit") != "minute" or quantity.get("period")
                        or quantity["anchor"]["source"] != strict["value"]):
                    strict = None
            if (not (route or option or strict) or frame["epistemic"] != "ASSERTED" or frame["actor"] or frame["guard"]
                    or frame["scope"] or frame.get("qualifier") or frame["ambiguous_subject"]
                    or (raw["revision"], frame["source"]) in inactive or not _independent_source(text, frame)
                    or not _source_matches(text, frame, raw["raw_sha256"])):
                continue
            when = route.get("time_scope", {}).get("source") if route else (option or strict)["time_scope"]
            if not timing or not when or timing == when:
                anchors.append({"revision": raw["revision"], "source": frame["source"], "span": frame["span"]})
    if not anchors or anchors[-1]["revision"] != previous[-1]["raw_turn"]["revision"]:
        return []
    return anchors


def confirm_originals(hub, view, mode):
    if mode in {"generic", "both"}:
        ids = [c["id"] for c in view["claims"] if c["field"] == "duration_walk_max" and c["status"] == "PROVISIONAL"]
        if ids:
            view = call(hub, "confirm", view, claim_ids=ids)
    if mode in {"route", "both"}:
        frames = [f for f in view["semantic"]["turns"][-1]["frames"] if f.get("destination_bound")]
        for frame in frames:
            view = call(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    return view


def test_selection(hub, after, draft):
    ack = call(hub, "turn", after, text="对。")
    result = {"short_ack": None, "explicit": None, "stale_rejected": False}
    if draft:
        [observed] = [c for c in ack["claims"] if c["id"] == draft["id"]]
        result["short_ack"] = observed["status"]
        prior = draft["prior_ids"]
        binding = (draft.get("metadata") or {}).get("revision_binding")
        payload = ({"corrections": [{"claim_id": draft["id"], "supersedes": binding["prior_claim_id"]}]}
                   if binding else {"claim_ids": [draft["id"]]})
        try:
            call(hub, "confirm", after, **payload)
        except ValueError as exc:
            assert "此会话已更新" in str(exc)
            result["stale_rejected"] = True
        else:
            raise AssertionError("A stale walk selection was accepted")
        if observed["status"] == "PROVISIONAL":
            try:
                ack = call(hub, "confirm", ack, **payload)
            except ValueError:
                if not prior:
                    raise
                result["explicit"] = "REJECTED"
            else:
                result["explicit"] = next(c["status"] for c in ack["claims"] if c["id"] == draft["id"])
    call(hub, "end", ack)
    return result


def replay(hub, case):
    view = None
    for text in case.prior:
        view = call(hub, "turn", view, text=text) if view else call(hub, "start", question=text)
        view = confirm_originals(hub, view, case.confirm)
    if case.withdraw:
        [claim] = [c for c in view["claims"] if c["kind"] == "route_bound" and c["subject"] == case.withdraw]
        view = call(hub, "withdraw_evidence", view, claim_ids=[claim["id"]], confirmed=True)
    after = call(hub, "turn", view, text=case.change)
    *previous, current = after["semantic"]["turns"]
    drafts = [c for c in after["claims"] if c["field"] == "duration_walk_max" and c["source"] == case.source
              and c["source_revision"] == current["raw_turn"]["revision"] and c["status"] == "PROVISIONAL"]
    assert len(drafts) <= 1, case.name
    draft = drafts[0] if drafts else None
    held = bool(current.get("route_scope_review", {}).get("generic_draft_withheld"))
    assert not (draft and held)
    no_draft = not (draft or held)
    if case.expected == "NO_DRAFT":
        assert no_draft, case.name

    anchored = [e["target"] for e in current["edits"] if e["target"]["source"] == case.source and e["operation"] == "replace"]
    timing = _EDIT.fullmatch(case.source)
    old_routes, extended_routes, report, extended_report = [], [], None, None
    if len(anchored) == 1 and timing and not no_draft:
        [target] = anchored
        digest = current["raw_turn"]["raw_sha256"]
        assert _source_matches(case.change, target, digest)
        old_routes = competing_routes(case.prior, previous, current, after["claims"], timing["timing"])
        extended_routes = competing_routes(case.prior, previous, current, after["claims"], timing["timing"], include_strict=True)
        report = third_party_reference(case.change, target, digest)
        extended_report = report or third_party_reference(case.change, target, digest, value=draft["value"] if draft else None)
        if extended_report:
            assert _source_matches(case.change, extended_report, digest)
    linked = bool(draft and draft["prior_ids"])
    ambiguity_hold = held or (len(old_routes) > 1 and not linked)
    obligation = None
    if case.obligation:
        obligation = any(item["source"] == case.obligation for item in
                         (*after["semantic"]["blocking_obligations"], *after["claims"]))
    return {
        "name": case.name, "expected": case.expected, "draft": "LINKED" if linked else "UNBOUND" if draft else None,
        "already_held": held, "no_draft": no_draft, "eligible_routes": old_routes,
        "attribution_anchor": report, "source_bound_hold": held, "ambiguity_hold": ambiguity_hold,
        "attribution_aware_hold": ambiguity_hold or report is not None, "obligation_retained": obligation,
        "extended_routes": extended_routes, "extended_attribution_anchor": extended_report,
        "extended_hold": held or (len(extended_routes) > 1 and not linked) or extended_report is not None,
        "prior_claims_after_edit": [[c["field"], c["value"], c["status"]] for c in after["claims"]
                                   if c["source_revision"] != current["raw_turn"]["revision"]],
        "selection": test_selection(hub, after, draft),
    }


def score(rows, method):
    eligible = [row for row in rows if not row["no_draft"]]
    return {
        "correct_holds": sum(row["expected"] == "HOLD" and row[method] for row in eligible),
        "missed_holds": [row["name"] for row in eligible if row["expected"] == "HOLD" and not row[method]],
        "false_holds": [row["name"] for row in eligible if row["expected"] == "KEEP" and row[method]],
        "correct_keeps": sum(row["expected"] == "KEEP" and not row[method] for row in eligible),
    }


def main():
    fixed = public_probe()
    public = probe(fixed.name, fixed.before, fixed.change, "HOLD", obligation=fixed.obligation)
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory) / "research", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, case) for case in (public, *CASES)]
        named = named_control(hub)
        generic = confirmed_control(hub)
    methods = ("source_bound_hold", "ambiguity_hold", "attribution_aware_hold", "extended_hold")
    print(json.dumps({"model_sha256": DIGEST, "cases": rows, "score": {name: score(rows, name) for name in methods},
                      "named_control": named, "generic_control": generic}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
