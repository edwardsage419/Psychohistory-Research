"""Compare references to an unnamed destination walk limit on fixed S02."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, confirmed_control, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_language import _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts
from psychohistory.decision_semantics import source_anchor


STATION = "任何一套都必须离车站步行十五分钟以内。"
WEEKEND = "周末" + STATION
WEEKDAY = "工作日" + STATION
CLINIC = "任何一套都必须离诊所步行二十分钟以内。"
BARE = "步行上限改为十二分钟"
EDIT = BARE + "，其他条件保留。"
REVIEW = "PRIOR_ROUTE_SCOPE_REVIEW"
LABEL = re.compile(r"(?P<timing>工作日|周末)?步行上限(?P<marker>改为|改成|调整为|更正为)\s*(?P<value>.+)")
LEADING_REPORT = re.compile(r"[\u4e00-\u9fff]{1,8}?(?:说|称|表示|转述)[:：]?")
POSTPOSED_REPORT = re.compile(r"(?:这是|这话是|这条更正是)(?P<speaker>.{1,12})(?:说|转述|表示|告诉我)的")
UNCERTAIN_SUFFIX = re.compile(r"这(?:只是|是)(?:估计|猜测|传闻|假设)")
SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}
INACTIVE = {"SUPERSEDED", "WITHDRAWN", "DISMISSED", "OBSOLETE"}


@dataclass(frozen=True)
class Probe:
    name: str
    before: str
    change: str
    expected: bool = False
    obligation: str = ""
    intervening: tuple[str, ...] = ()
    withdraw_prior: bool = False
    expected_prior: str = ""


CASES = (
    Probe("unique_all_options", STATION, EDIT, True),
    Probe("unique_no_option_scope", "必须离车站步行十五分钟以内。", BARE + "。", True,
          expected_prior="必须离车站步行十五分钟以内"),
    Probe("unique_timed_prior", WEEKEND, EDIT, True, expected_prior=WEEKEND),
    Probe("explicit_matching_time", WEEKEND, "周末" + BARE + "。", True, expected_prior=WEEKEND),
    Probe("time_selects_one_scope", WEEKDAY + WEEKEND, "周末" + BARE + "。", True, expected_prior=WEEKEND),
    Probe("time_selects_earlier_scope", WEEKEND + WEEKDAY, "周末" + BARE + "。", True, expected_prior=WEEKEND),
    Probe("time_selects_one_destination", WEEKEND + "工作日" + CLINIC, "周末" + BARE + "。", True,
          expected_prior=WEEKEND),
    Probe("zero_inclusive_threshold", STATION, "步行上限改为零分钟。", True),
    Probe("fractional_minutes", STATION, "步行上限改成12.5分钟。", True),
    Probe("non_walk_number", STATION + "预算最多500元。", EDIT, True, "预算最多500元"),
    Probe("independent_budget", STATION, EDIT + "预算最多400元。", True, "预算最多400元"),
    Probe("independent_condition", STATION, EDIT + "如果下雨，最多排队十分钟。", True, "最多排队十分钟"),
    Probe("independent_comparison", STATION, EDIT + "等待时间要少于十分钟。", True, "等待时间要少于十分钟"),
    Probe("prior_nonbound_metric", STATION + "到学校实测步行已经花了八分钟。", EDIT, True),
    Probe("report_after_independent_sentence", STATION, EDIT + "朋友说要签合同。", True),
    Probe("self_attributed_change", STATION, BARE + "。这是我说的。", True),
    Probe("two_destinations", STATION + CLINIC, EDIT),
    Probe("two_time_scopes", WEEKDAY + WEEKEND, EDIT),
    Probe("two_scope_options", STATION + "方案甲必须离诊所步行十分钟以内。", EDIT),
    Probe("named_option_only", "方案甲必须离车站步行十五分钟以内。", EDIT),
    Probe("different_named_option", STATION, "方案甲的步行上限改为十二分钟。"),
    Probe("duplicate_scope", STATION + STATION, EDIT),
    Probe("contradicting_same_scope", STATION + STATION.replace("十五", "十八"), EDIT),
    Probe("generic_only", "步行最多二十分钟。", EDIT),
    Probe("generic_competitor", STATION + "步行最多二十分钟。", EDIT),
    Probe("conditional_competitor", STATION + "如果下雨，必须离诊所步行十分钟以内。", EDIT),
    Probe("same_turn_walk_competitor", STATION, EDIT + "步行时间最多十分钟。"),
    Probe("same_turn_numeric_qualifier", STATION, BARE + "，预算最多400元。", obligation="预算最多400元"),
    Probe("different_time", WEEKDAY, "周末" + BARE + "。"),
    Probe("new_time_not_previously_grounded", STATION, "周末" + BARE + "。"),
    Probe("unspecified_prior_time_competes", STATION + WEEKEND, "周末" + BARE + "。"),
    Probe("same_value", STATION, "步行上限改为十五分钟。"),
    Probe("strict_old_bound", "任何一套都必须离车站步行少于十五分钟。", EDIT),
    Probe("inclusive_and_strict_compete", STATION + "必须离诊所步行少于十分钟。", EDIT),
    Probe("strict_new_bound", STATION, "步行上限改为少于十二分钟。"),
    Probe("wrong_unit", STATION, "步行上限改为十二公里。"),
    Probe("negative", STATION, "步行上限改为-12分钟。"),
    Probe("range", STATION, "步行上限改为十到十二分钟。"),
    Probe("reported_old", "朋友说" + STATION, EDIT),
    Probe("postposed_report_old", STATION + "这是朋友转述的。", EDIT),
    Probe("reported_new", STATION, "朋友说，" + EDIT),
    Probe("weak_boundary_report", STATION, "朋友说；" + EDIT),
    Probe("quoted_old", "「例句。" + STATION + "」", EDIT),
    Probe("quoted_new", STATION, "「例句。" + EDIT + "」"),
    Probe("conditional_old", "如果下雨，" + STATION, EDIT),
    Probe("conditional_new", STATION, "如果下雨，" + EDIT),
    Probe("weak_boundary_condition", STATION, "如果下雨\n" + EDIT),
    Probe("postposed_condition_old", STATION + "前提是不下雨。", EDIT),
    Probe("postposed_condition", STATION, BARE + "。前提是地铁开通。"),
    Probe("question", STATION, BARE + "？"),
    Probe("question_old", STATION.replace("。", "？"), EDIT),
    Probe("postposed_report", STATION, BARE + "。这是朋友转述的。"),
    Probe("postposed_estimate", STATION, BARE + "。这只是估计。"),
    Probe("withdrawn_prior", STATION, EDIT, withdraw_prior=True),
    Probe("older_route_without_adjacency", STATION, EDIT, intervening=("预算最多400元。",)),
    Probe("earlier_competing_route", CLINIC, EDIT, intervening=(WEEKEND,)),
    Probe("earlier_competing_generic", "步行最多二十分钟。", EDIT, intervening=(STATION,)),
)


def public_probe():
    [episode] = [row for row in load_corpus(*CORPORA[1]) if row["id"] == "S02"]
    prior, current = [turn["text"] for turn in episode["turns"]]
    return Probe("S02", prior, current, True, "任何一套都必须离车站步行十五分钟以内")


def source_matches(text, anchor, digest):
    span = anchor["span"]
    start, end = span["start"], span["end"]
    return text[start:end] == anchor["source"] and anchor["id"] == source_anchor(anchor["source"], start, digest)["id"]


def offered_walk_limits(turn):
    for frame in turn["frames"]:
        if frame.get("destination_bound") or (frame["concept"] == "duration_walk"
                                               and frame["operator"] in {"<", "<="}):
            yield frame


def unnamed_change(turn):
    for edit in turn["edits"]:
        target = edit["target"]
        match = LABEL.fullmatch(target["source"])
        if match and edit["operation"] == "replace":
            yield edit, match


def dependent_suffix(text):
    report = POSTPOSED_REPORT.fullmatch(text)
    return bool(_SUFFIX_GUARD.fullmatch(text) or UNCERTAIN_SUFFIX.fullmatch(text)
                or report and report["speaker"] not in SELF_SPEAKERS)


def independent_source(text, anchor):
    """Require an exact top-level clause and reject adjacent qualifiers."""
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for index, (sentence, offset) in enumerate(sentences):
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        if not any((offset + pos, offset + pos + len(clause)) == (start, end) for clause, pos in clauses):
            continue
        delimiter = text[offset + len(sentence):].lstrip(" \t\r")[:1]
        following = sentences[index + 1][0] if index + 1 < len(sentences) else ""
        if delimiter in {"?", "？"} or dependent_suffix(following) or any(
            dependent_suffix(clause) for clause, _ in clauses
        ):
            return False
        if index:
            previous, position = sentences[index - 1]
            separator = text[position + len(previous):offset].strip(" \t\r")
            if separator in {"；", ";", "\n"} and (_GUARD_OPENERS.match(previous) or LEADING_REPORT.fullmatch(previous)):
                return False
        return True
    return False


def reviewable_change(text, turn):
    candidates = list(unnamed_change(turn))
    if len(candidates) != 1:
        return None
    [(edit, match)] = candidates
    raw = turn["raw_turn"]
    digest = raw["raw_sha256"]
    target = edit["target"]
    if (not source_matches(text, target, digest) or not source_matches(text, edit["marker"], digest)
            or not independent_source(text, target)):
        return None
    by_span = {(frame["span"]["start"], frame["span"]["end"]): frame for frame in turn["frames"]}
    start, end = target["span"]["start"], target["span"]["end"]
    frame = by_span.get((start, end))
    if (not frame or frame["epistemic"] != "ASSERTED" or frame["subject"] or frame["actor"]
            or frame["ambiguous_subject"] or frame["guard"] or frame.get("qualifier")
            or frame["scope"] != "revision" or frame["operator"] != "<="):
        return None
    duration = frame.get("quantity_expression")
    if (not duration or duration["unit"] != "minute" or duration["kind"] != "scalar" or duration["period"]
            or duration["anchor"]["source"] != match["value"].strip()
            or not source_matches(text, duration["anchor"], digest)):
        return None
    if any(other["id"] != frame["id"] for other in offered_walk_limits(turn)):
        return None
    timing = match["timing"]
    return {"target": target, "marker": edit["marker"], "duration": duration, "operator": "<=",
            "destination": None, "option_scope": None,
            "time_scope": source_anchor(timing, start + match.start("timing"), digest) if timing else None}


def compare(texts, turns, inactive=()):
    *earlier, current = turns
    change = texts[-1]
    named = None
    if len(current.get("destination_edit_candidates", ())) == 1:
        [edit] = current["destination_edit_candidates"]
        named = next((frame["source"] for turn in earlier for frame in turn["frames"]
                      if frame["id"] == edit["prior_frame_id"]
                      and turn["raw_turn"]["revision"] == edit["prior_source_revision"]), None)
    last = next((frame for old in reversed(earlier) for frame in reversed(list(offered_walk_limits(old)))
                 if frame.get("destination_bound")), None)
    unscoped = last["source"] if last and next(unnamed_change(current), None) else None
    revision = reviewable_change(change, current)
    if not revision:
        return named, unscoped, None
    current_raw = current["raw_turn"]
    timing = revision["time_scope"]["source"] if revision["time_scope"] else None
    compatible = []
    for i, prior in enumerate(earlier):
        raw = prior["raw_turn"]
        if (raw["session_instance"] != current_raw["session_instance"]
                or raw["authority_generation"] != current_raw["authority_generation"]
                or raw["revision"] >= current_raw["revision"]):
            continue
        for frame in offered_walk_limits(prior):
            bound = frame.get("destination_bound")
            old_time = (bound or {}).get("time_scope", {}).get("source")
            if ((raw["revision"], frame["source"]) in inactive
                    or timing and old_time and timing != old_time):
                continue
            compatible.append((i, frame, raw, old_time))
    if len(compatible) != 1:
        return named, unscoped, None
    [(index, frame, raw, old_time)] = compatible
    bound = frame.get("destination_bound")
    if (index != len(earlier) - 1 or not bound or timing and timing != old_time
            or revision["duration"]["lower"] == bound["duration"]["lower"]
            or not independent_source(texts[index], frame)):
        return named, unscoped, None
    digest = raw["raw_sha256"]
    for anchor in (frame, bound["destination"], bound["duration"]["anchor"], bound["comparison"],
                   *(bound[name] for name in ("scope", "time_scope") if name in bound)):
        if not source_matches(texts[index], anchor, digest):
            return named, unscoped, None
    return named, unscoped, {
        "outcome": REVIEW, "prior_frame_id": frame["id"], "prior_revision": raw["revision"],
        "prior_source": {key: frame[key] for key in ("id", "source", "span")}, "prior": bound,
        "current": revision, "source_revision": current_raw["revision"], "authority": "NONE",
    }


def measure(view):
    latest = view["semantic"]["turns"][-1]
    return {"claims": [[c["field"], c["subject"], c["value"], c["status"], bool(c["prior_ids"])] for c in view["claims"]],
            "edits": [[e["target"]["source"], e["status"]] for e in latest["edits"]],
            "analysis": view["analysis"] is not None}


def replay(hub, probe, *, confirm_prior=False):
    texts = (probe.before, *probe.intervening, probe.change)
    base = call(hub, "start", question=texts[0])
    if confirm_prior or probe.withdraw_prior:
        [prior] = [f for f in base["semantic"]["turns"][-1]["frames"] if f.get("destination_bound")]
        base = call(hub, "confirm_destination_bound", base, candidate_id=prior["id"], confirmed=True)
        if probe.withdraw_prior:
            [claim] = [c for c in base["claims"] if c["kind"] == "route_bound"]
            base = call(hub, "withdraw_evidence", base, claim_ids=[claim["id"]], confirmed=True)
    for phrase in texts[1:]:
        base = call(hub, "turn", base, text=phrase)
    inactive = {(c["source_revision"], c["source"]) for c in base["claims"] if c["status"] in INACTIVE}
    named, unscoped, review = compare(texts, base["semantic"]["turns"], inactive)
    result = {
        "name": probe.name, "expected_prior": (probe.expected_prior or STATION).rstrip("。") if probe.expected else None,
        "named_route_only": named, "most_recent_route": unscoped,
        "source_bound": review["prior_source"]["source"] if review else None,
        "review": review, "runtime": measure(base),
    }
    if probe.obligation:
        result["independent_obligation_retained"] = any(
            item["source"] == probe.obligation for item in base["semantic"]["blocking_obligations"]
        ) or any(item["source"] == probe.obligation for item in base["claims"])
    if review:
        candidate = review["current"]["target"]
        try:
            call(hub, "confirm_destination_bound", base, candidate_id=candidate["id"], confirmed=True)
        except ValueError as exc:
            assert "当前轮唯一的路线候选" in str(exc), probe.name
            result["readonly_route_selection"] = "REJECTED"
        else:
            raise AssertionError(f"A descriptive target was accepted for {probe.name}")
    ack = call(hub, "turn", base, text="对。")
    result["short_ack"] = measure(ack)
    if confirm_prior:
        [draft] = [c for c in base["claims"] if c["kind"] == "revision" and c["field"] == "duration_walk_max"]
        confirmed = call(hub, "confirm", ack, claim_ids=[draft["id"]])
        assert [c["status"] for c in ack["claims"]] == ["USER_CONFIRMED", "PROVISIONAL"]
        assert [c["status"] for c in confirmed["claims"]] == ["USER_CONFIRMED", "USER_CONFIRMED"]
        result["generic_selection"] = measure(confirmed)
        call(hub, "end", confirmed)
    else:
        call(hub, "end", ack)
    return result


def named_control(hub):
    before = call(hub, "start", question=WEEKEND)
    frame = before["semantic"]["turns"][-1]["frames"][0]
    station = call(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    [original] = station["claims"]
    subsequent = call(hub, "turn", station, text="周末" + CLINIC)
    frame = subsequent["semantic"]["turns"][-1]["frames"][0]
    old_view = call(hub, "confirm_destination_bound", subsequent, candidate_id=frame["id"], confirmed=True)
    [other] = [claim for claim in old_view["claims"] if claim["subject"] == "诊所"]
    update = call(hub, "turn", old_view, text="周末车站的步行上限改为十二分钟。")
    [edit] = update["semantic"]["turns"][-1]["destination_edit_candidates"]
    ident = edit["destination"]["id"]
    rejected = []
    for name, view, prior, notice in (
        ("stale_revision", old_view, original["id"], "此会话已更新"),
        ("other_destination", update, other["id"], "同一目的地"),
        ("unspecified_prior", update, None, "同一目的地"),
    ):
        try:
            call(hub, "confirm_destination_bound", view, candidate_id=ident, prior_claim_id=prior, confirmed=True)
        except ValueError as exc:
            assert notice in str(exc)
            rejected.append(name)
        else:
            raise AssertionError(name)
    checked = call(hub, "confirm_destination_bound", update, candidate_id=ident,
                   prior_claim_id=original["id"], confirmed=True)
    result = {"rejected": rejected, "source_revision_matches": edit["prior_source_revision"] == before["revision"],
              "runtime": measure(checked)}
    assert [c["status"] for c in checked["claims"]] == ["SUPERSEDED", "USER_CONFIRMED", "USER_CONFIRMED"]
    call(hub, "end", checked)
    return result


def score(rows, policy):
    return {
        "hits": sum(row["expected_prior"] is not None and row[policy] == row["expected_prior"] for row in rows),
        "misses": [row["name"] for row in rows if row["expected_prior"] and not row[policy]],
        "wrong_prior": [row["name"] for row in rows if row["expected_prior"] and row[policy]
                        and row[policy] != row["expected_prior"]],
        "false_links": [row["name"] for row in rows if not row["expected_prior"] and row[policy]],
    }


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root) / "session", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        probe = public_probe()
        rows = [replay(hub, sample) for sample in (probe, *CASES)]
        confirmed = replay(hub, probe, confirm_prior=True)
        control = named_control(hub)
        generic = confirmed_control(hub)
        assert generic["before"]["linked"] and generic["after"]["supersedes"]
    policies = ("named_route_only", "most_recent_route", "source_bound")
    print(json.dumps({"model_sha256": DIGEST, "score": {key: score(rows, key) for key in policies},
                      "cases": rows, "confirmed_s02": confirmed, "named_control": control, "generic_control": generic},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
