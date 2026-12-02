"""Resolve grounded edit expressions against immutable conversational evidence."""

from collections import Counter
from decimal import Decimal
import re
from typing import NamedTuple

from .decision_cognition import (
    METRICS, _INDEPENDENT_CONTINUATION, attribution_head, condition_qualifier, exact_duration_field,
    native_measure_limit, same_metric_unit,
)
from .decision_conversation_math import evidence_number, income_scope
from .decision_language import (
    _COUNT, _GUARD_OPENERS, _QUOTES, _SENTENCE_ENDS, _SUFFIX_GUARD, _WEEK, _clock_separators, _explicit_choice_pair,
    _options, _parts, _personal_choice_segments, _qualified_number, _reported_complements, _unquoted_boundaries,
)
from .decision_quantities import quantity_value_end
from .decision_relational_predicates import postposed_edit_predicate
from .decision_resource_language import DEMAND, UNIT, resource_edit_identity
from .decision_option_revision import declared_option_anchors
from .decision_semantics import CNY, MONTH, NON_CNY, REPORTING_CUES, bound_operator, income_basis, occurrence, source_anchor


# These are lexical roles. The same edit grammar and exact ledger binding
# operate over each role, independent of the decision domain.
_CONCEPTS = {
    **{key: spec[3] for key, spec in METRICS.items()},
    "income": r"工资|薪资|月薪|收入",
    "cost": r"预算|费用|支出|成本",
    "hours": r"工时|工作时间",
    "onsite": r"到岗|坐班",
}
_HEAD_WORDS = r"的|那条|这条|上条|上限|下限|底线|预算|时间|时长|数值|金额|税后|税前|到手"
_STOP = {"SUPERSEDED", "WITHDRAWN", "DISMISSED", "OBSOLETE"}
_ROLES = {"measurement", "constraint", "strict_constraint", "revision"}
_YUAN_AMOUNT = rf"(?:(?:人民币|[￥¥]|CNY|RMB)\s*{_COUNT}(?:\s*(?:元|块钱?))?|{_COUNT}\s*(?:元|块钱?))"
_OLD_BUDGET_HEAD = re.compile(
    rf"(?:(?:把|将|那条|这条|上条)\s*)?(?:"
    rf"(?P<before>{_YUAN_AMOUNT})\s*(?:的\s*)?(?:总)?预算(?:上限)?"
    rf"|(?:总)?预算(?:上限)?\s*(?:从|由)\s*(?P<after>{_YUAN_AMOUNT}))",
    re.IGNORECASE,
)
_BUDGET_EDIT_AMOUNT = re.compile(
    rf"{_COUNT}\s*(?:{CNY}|{NON_CNY})|(?:{CNY}|{NON_CNY})\s*{_COUNT}"
    rf"|预算(?:上限)?\s*(?:从|由)\s*(?={_COUNT})",
    re.IGNORECASE,
)
_REPORTED_BUDGET_EDIT = re.compile(
    rf"(?P<actor>[\u4e00-\u9fff]{{1,8}}?)\s*(?:{'|'.join(sorted(REPORTING_CUES))})\s*[:：]?\s*"
    rf"(?=(?:把|将|取消|撤回|撤掉)?\s*(?:{_YUAN_AMOUNT}\s*(?:的\s*)?)?(?:总)?预算)",
    re.IGNORECASE,
)
_HISTORICAL_BUDGET_CUE = r"之前|原先|原来|此前|先前|原本"
_ADJACENT_OLD_BUDGET = re.compile(
    rf"(?:(?:{_HISTORICAL_BUDGET_CUE})(?:的)?\s*(?:总)?预算(?:上限)?"
    rf"|(?:总)?预算(?:上限)?\s*(?:{_HISTORICAL_BUDGET_CUE}))"
    rf"\s*(?:是|为)?\s*(?P<amount>{_YUAN_AMOUNT})",
    re.IGNORECASE,
)
_ADJACENT_BUDGET_EDIT_HEAD = re.compile(r"(?:这次\s*)?(?:(?:总)?预算(?:上限)?)?")
_CROSS_SENTENCE_BUDGET_HEAD = re.compile(r"(?:这次|那条|上条)\s*(?:总)?预算(?:上限)?")
_CROSS_SENTENCE_BOUNDARY = re.compile(r"[ \t\r]*(?:[。；;]|\n)[ \t\r]*")
_YUAN_REPLACEMENT = re.compile(_YUAN_AMOUNT, re.IGNORECASE)
_POSTPOSED_BUDGET_REPORT = re.compile(
    rf"(?:(?:这是|这话是|这条(?:预算更正)?是)\s*(?P<actor>[\u4e00-\u9fff]{{1,8}}?)\s*"
    rf"(?:{'|'.join(sorted(REPORTING_CUES))})的|(?:这只是|这是)\s*(?P<adviser>[\u4e00-\u9fff]{{1,8}}?)\s*的建议"
    r"|这个(?:改动|更正)来自\s*(?P<source_actor>[\u4e00-\u9fff]{1,8}?)\s*的转述)"
)
_SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}
_REPORT_AMOUNT = r"[1-9][0-9]{0,5}(?:\.[0-9]{1,2})?"
_NAMED_BUDGET_REPORT = re.compile(
    rf"(?:(?:这条|那条)(?:(?P<inner>{_REPORT_AMOUNT})元的)?|(?P<prefix>{_REPORT_AMOUNT})元(?:这条|那条))"
    r"预算(?P<operation>更正|撤回)是\s*(?P<speaker>[\u4e00-\u9fff]{1,8}?)\s*(?:说|转述)的"
)
_UNFINISHED_REPORT = re.compile(rf"(?:{'|'.join(sorted(REPORTING_CUES))})[：:]?$")


class BudgetReport(NamedTuple):
    actor: dict
    third_party: bool
    operation: str | None = None
    amount: Decimal | None = None


def budget_report(text, raw_sha256, *, offset=0):
    source = text.strip().rstrip("。！!").strip()
    if match := _NAMED_BUDGET_REPORT.fullmatch(source):
        amount = match["inner"] or match["prefix"]
        operation = "confirm_correction" if match["operation"] == "更正" else "withdraw_evidence"
        if amount and operation == "withdraw_evidence":
            return None
        speaker = match["speaker"]
        offset += len(text) - len(text.lstrip())
        actor = source_anchor(speaker, offset + match.start("speaker"), raw_sha256)
        third_party = speaker not in _SELF_SPEAKERS and not speaker.endswith(("没", "没有", "不", "未"))
        return BudgetReport(actor, third_party, operation, Decimal(amount) if amount else None)
    if actor := later_budget_report(text, raw_sha256, offset=offset):
        return BudgetReport(actor, third_party=True)
    return None


def later_budget_report(text, raw_sha256, *, offset=0):
    source = text.strip().rstrip("。！!").strip()
    match = _POSTPOSED_BUDGET_REPORT.fullmatch(source)
    if not match:
        return None
    speaker = match[match.lastgroup]
    if speaker in _SELF_SPEAKERS or (match.lastgroup == "actor" and speaker.endswith(("没", "没有", "不", "未"))):
        return None
    offset += len(text) - len(text.lstrip())
    return source_anchor(speaker, offset + match.start(match.lastgroup), raw_sha256)


class MixedBudgetReport(NamedTuple):
    report: BudgetReport
    anchor: dict
    remainder: str


def mixed_budget_report(text, raw_sha256):
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    if len(sentences) < 2:
        return None
    reports = [(index, report) for index, (sentence, offset) in enumerate(sentences)
               if (report := budget_report(sentence, raw_sha256, offset=offset))]
    if len(reports) != 1:
        return None
    [(index, report)] = reports
    sentence, start = sentences[index]
    end = start + len(sentence)
    if text[end:].lstrip().startswith(("？", "?")):
        return None
    if index and (
        report.operation is None or _UNFINISHED_REPORT.search(sentences[index - 1][0]) or any(
            re.search(_CONCEPTS["cost"], prefix) or _GUARD_OPENERS.match(prefix) for prefix, _ in sentences[:index]
        )
    ):
        return None
    if index + 1 < len(sentences) and _SUFFIX_GUARD.fullmatch(sentences[index + 1][0]):
        return None
    return MixedBudgetReport(report, source_anchor(sentence, start, raw_sha256),
                             text[:start] + " " * len(sentence) + text[end:])


_SCOPE_FIELDS = {"准确率": "accuracy_min", "预算": "cost_max", "步行上限": "duration_walk_max"}
_SCOPE_PAIRS = {("正式交付", "试验阶段"), ("正式上线", "内部试运行"), ("正式验收", "预演阶段")}
_SCOPE_NARROWING = re.compile(
    r"(?P<metric>准确率|预算|步行上限)(?:的要求|这项要求|这项底线)?"
    r"(?:仅用于|只用于|只适用于)(?P<included>[\u4e00-\u9fff]{2,8})[，,]"
    r"(?P<excluded>[\u4e00-\u9fff]{2,8}?)(?:不套用这个底线|不适用|不执行这项要求)[。.]?"
)
_BOTH_PHASES = re.compile(
    r"两个阶段都(?:适用|执行)(?:这项|原来那项)?(?P<metric>准确率|预算|步行上限)(?:的)?(?:要求|底线)?[。.]?"
)
_SCOPE_ATTRIBUTION = re.compile(
    r"(?:上一条|刚才那条|前面那条)(?:的)?阶段(?:限定|范围|更正)(?:只|仅)?是"
    r"(?:同事|朋友|室友|对方|工作人员)(?:的(?:示例|例子|说法)|(?:说|转述)的)[，,]"
    r"(?:与|和)(?:我|我们|本人)的(?:决定|计划|要求)无关[。.]?"
)


def scope_narrowing_prior(field, prior_claims, *, allow_revision=False, allow_provisional=False):
    matching = [item for item in prior_claims if item["field"] == field and not item["subject"].strip()
                and item["kind"] in _ROLES and item["status"] not in _STOP]
    if len(matching) != 1:
        return None
    [prior] = matching
    eligible = prior["kind"] in {"constraint", "strict_constraint"} or (
        allow_revision and prior["kind"] == "revision" and prior["supersedes"]
    )
    if eligible and prior["status"] == "USER_CONFIRMED" and "source_revision" in prior:
        return prior
    if (allow_provisional and eligible and prior["status"] == "PROVISIONAL" and prior.get("source_revision")
            and prior["evidence_kind"] == "fact"
            and (prior.get("metadata") or {}).get("channel") == "user_self_report"):
        return prior
    return None


def scope_narrowing_source(text):
    match = _SCOPE_NARROWING.fullmatch(text)
    if match and (match["included"], match["excluded"]) in _SCOPE_PAIRS:
        return match, _SCOPE_FIELDS[match["metric"]]
    return None


def scope_narrowing_candidate(text, prior_claims, raw_sha256, *, allow_provisional=False):
    """Bind an explicit stage pair to a unique, source-bearing global constraint."""
    trimmed = text.strip()
    source = scope_narrowing_source(trimmed)
    if source is None:
        return None
    match, field = source
    typed = allow_provisional and field != "cost_max"
    prior = scope_narrowing_prior(field, prior_claims, allow_provisional=allow_provisional, allow_revision=typed)
    if prior is None:
        return None
    offset = len(text) - len(text.lstrip())
    candidate = {"field": field, "prior_claim_id": prior["id"], "prior_source_revision": prior["source_revision"],
            "authority": "NONE", "target": source_anchor(trimmed, offset, raw_sha256),
            **{key: source_anchor(match[key], offset + match.start(key), raw_sha256)
               for key in ("metric", "included", "excluded")}}
    if prior["status"] == "PROVISIONAL" or typed:
        candidate["prior_status"] = prior["status"]
    return candidate


def scope_deactivation_candidate(text, raw_sha256, claims, previous_revision):
    trimmed = text.strip()
    match = _BOTH_PHASES.fullmatch(trimmed)
    attributed = _SCOPE_ATTRIBUTION.fullmatch(trimmed)
    if not match and not attributed:
        return None
    targets = [item for item in claims
               if item["kind"] == "scope_narrowing" and item["status"] in {"PROVISIONAL", "USER_CONFIRMED", "UNKNOWN"}
               and item["metadata"]["scope_narrowing"].get("origin_status") == "USER_CONFIRMED"
               and (item["field"] == f'scope_narrowing:{_SCOPE_FIELDS[match["metric"]]}' if match
                    else item["source_revision"] == previous_revision)]
    confirmed = [item for item in targets if item["confirmed_at"]]
    if not targets or len(confirmed) > 1 or attributed and len(targets) != 1:
        return None
    source = source_anchor(trimmed, len(text) - len(text.lstrip()), raw_sha256)
    review = {"target": source, "authority": "NONE"}
    if confirmed:
        [prior] = confirmed
        review["prior"] = {"id": prior["id"], "source": prior["source"], "revision": prior["source_revision"]}
    return targets, review


def bind_option_pairs(text, turn, prior_turns, options):
    """Record explicit pair declarations with positions, separate from UI order."""
    known = {option["label"] for option in options}
    turn["inherited_pair"] = prior_turns[-1].get("reference_pair") if prior_turns else None
    declarations = []
    clock_separators = _clock_separators(turn["candidates"])
    sentences = list(_parts(text, _SENTENCE_ENDS))
    reports = _reported_complements(text) if "frames" in turn else {}
    for index, (whole, offset) in enumerate(sentences):
        for sentence, start in _personal_choice_segments(whole, offset, clock_separators, reports):
            names = list(_explicit_choice_pair(sentence)) or _options([(sentence, start)], "", clock_separators)
            if len(names) < 2 or not set(names) <= known:
                continue
            declarations.append({"end": start + len(sentence), "pair": names if len(names) == 2 else None})
            prior = sentences[index - 1][0] if index else ""
            next_sentence = sentences[index + 1][0] if index + 1 < len(sentences) else ""
            if (attribution_head(prior) or condition_qualifier(prior) or condition_qualifier(next_sentence)
                    or re.match(r"[^\S\n]*[？?]", text[start + len(sentence):])):
                continue
            if anchors := declared_option_anchors(sentence, start, names, turn["raw_sha256"]):
                turn.setdefault("option_declarations", []).append({
                    "declaration": source_anchor(sentence, start, turn["raw_sha256"]),
                    "options": anchors, "authority": "NONE",
                })
    turn["pair_declarations"] = declarations
    turn["reference_pair"] = reference_pair_at(turn, len(text))


def reference_pair_at(turn, offset):
    return next((entry["pair"] for entry in reversed(turn.get("pair_declarations", ()))
                 if entry["end"] <= offset), turn.get("inherited_pair"))



def _prior_operator(item):
    return bound_operator(item["field"], item["kind"], item["source"], item.get("operator"))


def _qty(text, start, end, frame, field, unit):
    expression = frame.get("quantity_expression")
    if (expression and unit in {"second", *(spec[1] for spec in METRICS.values())}
            and expression["anchor"]["span"] == {"start": start, "end": end}
            and same_metric_unit(field, expression["unit"], unit) and expression["period"] is None):
        low, high = expression["lower"], expression["upper"]
        if exact_duration_field(field) and not 0 <= Decimal(low) <= Decimal(high) <= native_measure_limit(expression["unit"]):
            return None
        return (low if low == high else f"{low}..{high}"), expression["unit"]
    # Infer an omitted unit only in the exact replacement value slot. A
    # currency/period or a dimensional suffix must agree with the antecedent.
    raw = text[start:end]
    accepted = {
        "yuan": r"(?:人民币|[￥¥])?\s*(?P<amount>.+?)\s*(?:元|块钱?)?",
        "yuan/month": rf"(?:{MONTH})?\s*(?:人民币|[￥¥])?\s*(?P<amount>.+?)\s*(?:元|块钱?)?\s*(?:{MONTH})?",
        "hours/week": rf"(?:{_WEEK})?\s*(?P<amount>.+?)\s*(?:个?小时)?",
        "days/week": rf"(?:{_WEEK})?\s*(?P<amount>.+?)\s*(?:天)?",
    }
    match = re.fullmatch(accepted.get(unit, r"(?P<amount>.+)"), raw)
    if not match:
        return None
    amount = match["amount"].strip()
    value = _qualified_number(amount) if re.fullmatch(_COUNT, amount) else None
    if value is None or unit == "ratio" and Decimal(value) > 1 or unit == "days/week" and Decimal(value) > 7:
        return None
    if exact_duration_field(field) and Decimal(value) > native_measure_limit(unit):
        return None
    return value, unit


def _subjects(frame, references, pair):
    if frame["subject"] and not frame["ambiguous_subject"]:
        return {frame["subject"]}, ""
    if not references:
        return {""}, ""
    ref = references[0]
    source = ref["anchor"]["source"]
    if source in {"前者", "后者"}:
        if not pair:
            return set(), source
        return {pair[0 if source == "前者" else 1]}, source
    # A demonstrative identifies a plan, but its exact identity remains open.
    return set(ref["possible_targets"]), source


class _BudgetEdit(NamedTuple):
    old_amount: str | None
    adjacent: bool = False


def _historical_budget_clause(clause):
    return "预算" in clause and re.search(_HISTORICAL_BUDGET_CUE, clause) and _BUDGET_EDIT_AMOUNT.search(clause)


def _budget_history_frame(previous, current):
    return (previous and previous["scope"] == "previous" and not previous["guard"] and not previous["actor"]
            and not previous["ambiguous_subject"] and not current["ambiguous_subject"]
            and previous["subject"] == current["subject"])


def _edit_for_old_amounts(sources):
    amounts = set()
    for source in sources:
        old = _ADJACENT_OLD_BUDGET.fullmatch(source)
        amount = re.search(_COUNT, old["amount"]) if old else None
        value = _qualified_number(amount[0]) if amount else None
        if value is None:
            return _BudgetEdit(None)
        amounts.add(value)
    return _BudgetEdit(amounts.pop(), adjacent=True) if len(amounts) == 1 else _BudgetEdit(None)


def _adjacent_budget_edit(clauses, index, head, frame, frames):
    if not index or not _historical_budget_clause(clauses[index - 1][0]):
        return None
    if not ("预算" in head or _ADJACENT_BUDGET_EDIT_HEAD.fullmatch(head.strip())):
        return None
    source, start = clauses[index - 1]
    end = start + len(source)
    previous = frames.get((start, end))
    qualifier = frame.get("qualifier") or {}
    if (not _ADJACENT_BUDGET_EDIT_HEAD.fullmatch(head.strip()) or qualifier.get("span") != {"start": start, "end": end}
            or not _budget_history_frame(previous, frame)):
        return _BudgetEdit(None)
    sources = []
    for clause, _ in reversed(clauses[:index]):
        if not _historical_budget_clause(clause):
            break
        sources.append(clause)
    return _edit_for_old_amounts(sources)


def _historical_budget_sentence(sentence):
    quote = next((index for index, char in enumerate(sentence) if char in _QUOTES or char == '"'), len(sentence))
    return _historical_budget_clause(sentence[:quote])


def _cross_sentence_budget_edit(text, sentences, index, head, tail, frame, frames):
    if not index or ("预算" not in head and head.strip()):
        return None
    start = sentences[index][1]
    sources = []
    for source, offset in reversed(sentences[:index]):
        end = offset + len(source)
        if not _CROSS_SENTENCE_BOUNDARY.fullmatch(text[end:start]) or not _historical_budget_sentence(source):
            break
        sources.append(source)
        start = offset
    if not sources:
        return None
    source, offset = sentences[index - 1]
    previous = frames.get((offset, offset + len(source)))
    if ((head.strip() and not _CROSS_SENTENCE_BUDGET_HEAD.fullmatch(head.strip()))
            or not _YUAN_REPLACEMENT.fullmatch(tail.strip()) or frame.get("qualifier")
            or not _budget_history_frame(previous, frame)):
        return _BudgetEdit(None)
    return _edit_for_old_amounts(sources)


def prepare_budget_edits(text, turn):
    """Keep unsupported old targets and reported edits out of generic claim ingestion."""
    protected = {}
    if "预算" not in text or not turn.get("edits"):
        return protected
    frames = {(frame["span"]["start"], frame["span"]["end"]): frame for frame in turn.get("frames", ())}
    sentences = list(_parts(text, _SENTENCE_ENDS))
    locations = {}
    attribution_only = set()
    for sentence_index, (sentence, sentence_start) in enumerate(sentences):
        clauses = [(clause, sentence_start + offset) for clause, offset in _parts(sentence, ",，")]
        locations.update({offset: (clauses, index, sentence_index) for index, (_, offset) in enumerate(clauses)})
    for edit in turn.get("edits", ()):
        target = edit["target"]
        source = target["source"]
        start = target["span"]["start"]
        span = start, target["span"]["end"]
        if span in attribution_only:
            continue
        marker = edit["marker"]["span"]
        head = source[:marker["start"] - start]
        if edit["operation"] == "retract":
            head += source[marker["end"] - start:]
        report = _REPORTED_BUDGET_EDIT.match(source)
        reporter = (report["actor"], start + report.start("actor")) if report else None
        adjacent = None
        if start in locations and (frame := frames.get(span)):
            clauses, index, sentence_index = locations[start]
            sentence, sentence_start = sentences[sentence_index]
            if edit["operation"] == "replace":
                adjacent = _adjacent_budget_edit(clauses, index, head, frame, frames)
                if adjacent is None and start == sentence_start:
                    adjacent = _cross_sentence_budget_edit(text, sentences, sentence_index, head,
                                                            text[marker["end"]:span[1]], frame, frames)
            if "预算" in head or adjacent is not None:
                suffix, offset = clauses[index + 1] if index + 1 < len(clauses) else ("", 0)
                if not suffix and span[1] == sentence_start + len(sentence) and sentence_index + 1 < len(sentences):
                    following, after = sentences[sentence_index + 1]
                    if _CROSS_SENTENCE_BOUNDARY.fullmatch(text[span[1]:after]):
                        first = next(_parts(following, ",，"), None)
                        if first:
                            suffix, offset = first[0], after + first[1]
                if attribution := _POSTPOSED_BUDGET_REPORT.fullmatch(suffix):
                    group = attribution.lastgroup
                    reporter = attribution[group], offset + attribution.start(group)
                    attribution_only.add((offset, offset + len(suffix)))
        reported = reporter is not None and reporter[0] not in _SELF_SPEAKERS
        explicit = "预算" in head and _BUDGET_EDIT_AMOUNT.search(head)
        if not reported and not explicit and adjacent is None:
            continue
        old = _OLD_BUDGET_HEAD.fullmatch(head.strip()) if not reported else None
        amount = re.search(_COUNT, old["before"] or old["after"]) if old else None
        if reported or explicit:
            protected[span] = _BudgetEdit(_qualified_number(amount[0]) if amount else None)
        else:
            protected[span] = adjacent
        edit.pop("prior_ids", None)
        edit.pop("prior_source_revision", None)
        edit.pop("possible_targets", None)
        guard = next((item["condition"] for item in turn["obligations"] if item["span"] == target["span"]
                      and item["condition"]), None)
        edit.update(status="UNRESOLVED_TARGET", needs_target=not (reported or guard))
        reason = "VERIFY_SUBJECT" if reported else "VERIFY_CONDITION" if guard else "VERIFY_REVISION"
        reference = reporter[0] if reported else None
        if reported:
            actor = source_anchor(reference, reporter[1], turn["raw_sha256"])
            relation = {"kind": "attribution", "actor": actor, "target": target,
                        "authority": "NONE", "applicability": "UNKNOWN"}
            if relation not in turn["relations"]:
                turn["relations"].append(relation)
        for key in ("obligations", "unknowns"):
            turn[key] = [item for item in turn[key] if item["span"] != target["span"] or
                         item["field"] not in {"cost", "cost_max", "constraint"}]
        turn["obligations"].append(occurrence(source, start, field="constraint", subject="", hard=True,
                                              condition=guard, reason=reason, reference=reference))
    if attribution_only:
        turn["edits"] = [edit for edit in turn["edits"] if
                         (edit["target"]["span"]["start"], edit["target"]["span"]["end"]) not in attribution_only]
        for key in ("obligations", "unknowns"):
            turn[key] = [item for item in turn[key]
                         if (item["span"]["start"], item["span"]["end"]) not in attribution_only]
        protected.update({span: _BudgetEdit(None) for span in attribution_only})
    if protected:
        turn["claim_candidates"] = [item for item in turn["claim_candidates"]
                                    if (item["span"]["start"], item["span"]["end"]) not in protected]
    return protected


def _postposed_operand(text, start, end, frame, edit):
    expression = frame.get("quantity_expression")
    metric = METRICS.get(frame["concept"])
    if not metric or not expression or frame["ambiguous_subject"] or edit["operation"] != "replace":
        return None
    value = expression["anchor"]["span"]
    predicate = postposed_edit_predicate(text, start, end, value["start"], value["end"])
    if predicate is None:
        return None
    marker = edit["marker"]["span"]
    if (not predicate.start("marker") <= marker["start"] < marker["end"] <= predicate.end("marker")
            or _unquoted_boundaries(text)[start:end] != text[start:end]):
        return None
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    if (text[start:end], start) not in sentences or any(
        offset != start and not _INDEPENDENT_CONTINUATION.fullmatch(sentence) for sentence, offset in sentences
    ):
        return None
    field = predicate["nominal"].rstrip()
    owner = predicate["owner"] or ""
    time_suffix = r"(?:时间|时长)?" if metric[1] == "minute" else ""
    target = re.fullmatch(rf"(?P<activity>{metric[3]}){time_suffix}(?P<direction>上限|下限)?", field)
    # Global bounds need a direction and observations need an explicit owner.
    if target is None or bool(target["direction"]) == bool(owner) or frame["subject"] not in {"", owner}:
        return None
    return field, owner, value["start"], value["end"], target["activity"]


def bind_edits(text, turn, claims, budget_edits):
    """Yield provisional claim/binding pairs and keep unresolved edits visible."""
    frame_by_span = {(frame["span"]["start"], frame["span"]["end"]): frame
                     for frame in turn.get("frames", ())}
    for edit in turn.get("edits", ()):
        target = edit["target"]
        start, end = target["span"]["start"], target["span"]["end"]
        budget_edit = budget_edits.get((start, end))
        if budget_edit is not None and budget_edit.old_amount is None:
            continue
        frame = frame_by_span.get((start, end))
        adjacent_budget = budget_edit is not None and budget_edit.adjacent
        if (frame is None or (not adjacent_budget and frame["concept"] not in _CONCEPTS) or frame["actor"] or frame["guard"]
                or frame["epistemic"] != "ASSERTED" or (frame.get("qualifier") and not adjacent_budget)
                or frame["scope"] not in {"", "revision"}):
            continue
        concept = "cost" if adjacent_budget else frame["concept"]
        refs = [ref for ref in turn["references"] if ref["anchor"]["span"]["start"] == start]
        subjects, reference = _subjects(frame, refs, reference_pair_at(turn, start))
        if refs:
            refs[0]["possible_targets"] = sorted(subjects)
        if not subjects:
            edit["needs_target"] = True
            continue
        edge = edit["marker"]["span"]
        head = text[start:edge["start"]]
        tail_start = edge["end"]
        value_end = None
        activity = None
        if edit["operation"] == "retract":
            head += text[tail_start:end]
        names = sorted((subject for subject in subjects if subject), key=lambda name: (-len(name), name))
        prefixes = "|".join(map(re.escape, [name for name in [reference, *names] if name]))
        if prefixes:
            head = re.sub(rf"^(?:{prefixes})\s*[：:]?\s*", "", head, count=1)
        if budget_edit is not None:
            head = "预算上限"
        elif postposed := _postposed_operand(text, start, end, frame, edit):
            head, owner, tail_start, value_end, activity = postposed
            subjects = {owner}
            reference = ""
        surface = _CONCEPTS[concept]
        if not re.search(surface, head):
            continue
        residue = re.sub(rf"{surface}|{_HEAD_WORDS}|\s", "", head)
        if residue:
            continue
        candidates = [item for item in claims
                      if item["field"] in {concept, concept + "_min", concept + "_max"}
                      and item["subject"] in subjects and item["status"] not in _STOP
                      and item["kind"] in _ROLES and item["evidence_kind"] == "fact"
                      and item.get("source_revision") is not None
                      and (item.get("metadata") or {}).get("channel") == "user_self_report"
                      and not (item.get("metadata") or {}).get("history")]
        if "上限" in head or "下限" in head:
            suffix = "_max" if "上限" in head else "_min"
            candidates = [item for item in candidates if item["field"].endswith(suffix)]
        if budget_edit is not None:
            old_amount = Decimal(budget_edit.old_amount)
            candidates = [item for item in candidates if item["field"] == "cost_max" and item["unit"] == "yuan"
                          and item["status"] == "USER_CONFIRMED" and evidence_number(item) == old_amount]
        # A still-unconfirmed interpretation cannot hide a unique active original.
        confirmed = [item for item in candidates if item["confirmed_at"]]
        candidates = confirmed or candidates
        if activity and any(
            set(re.findall(surface, item["source"].replace(item["subject"], "", 1))) != {activity}
            for item in candidates
        ):
            # A common dimension alone cannot identify the measured activity.
            for key in ("prior_ids", "prior_source_revision", "possible_targets"):
                edit.pop(key, None)
            edit.update(status="UNRESOLVED_TARGET", needs_target=True, review_reason="ACTIVITY_MISMATCH")
            continue
        if confirmed:
            edit["challenged_claim_ids"] = [item["id"] for item in confirmed]
        elif len(candidates) == 2 and edit["operation"] == "replace":
            repeated = [item for item in candidates if item["kind"] == "revision" and item["status"] == "PROVISIONAL"
                        and item["source"] == target["source"] and (item.get("metadata") or {}).get("revision_binding")]
            if len(repeated) == 1:
                [draft] = repeated
                original = next(item for item in candidates if item["id"] != draft["id"])
                if (draft["metadata"]["revision_binding"]["prior_claim_id"] == original["id"]
                        and original["status"] == "PROVISIONAL"):
                    edit["repeated_proposal_id"] = draft["id"]
                    candidates = [original]
        if len(candidates) != 1 or reference and len(subjects) != 1:
            if candidates or reference:
                edit.update(status="AMBIGUOUS_TARGET" if candidates else "UNRESOLVED_TARGET",
                            possible_claims=[item["id"] for item in candidates],
                            possible_subjects=sorted(subjects - {""}), needs_target=True)
            continue
        prior = candidates[0]
        if budget_edit is not None:
            edit.pop("needs_target", None)
        if edit["operation"] == "retract":
            if prior["confirmed_at"]:
                edit.update(status="PROPOSED_TARGET", prior_claim_ids=[prior["id"]], requires="withdraw_evidence")
            continue
        while tail_start < end and text[tail_start].isspace():
            tail_start += 1
        if value_end is None:
            value_end = quantity_value_end(text, end, frame["quantities"])
        quantity = _qty(text, tail_start, value_end, frame, prior["field"], prior["unit"])
        value, unit = quantity if quantity else (None, None)
        bounded = prior["field"] != concept
        if value is None or bounded and ".." in value:
            edit["needs_value"] = True
            if bounded and prior["confirmed_at"] and any(
                item["reading"] == "UNQUALIFIED_UNIT_TAIL"
                and item["span"] == {"start": tail_start, "end": value_end}
                for item in frame["quantities"]
            ):
                edit["unresolved_value_prior"] = {"claim_id": prior["id"], "source_revision": prior["source_revision"]}
            continue
        basis = income_scope(prior)
        explicit_basis = income_basis(head)
        if concept in {"income", "cost"} and evidence_number(prior) is None:
            continue
        if concept == "income" and (basis is None or explicit_basis and explicit_basis != basis):
            continue
        operator = _prior_operator(prior) if bounded else None
        if bounded and not operator:
            continue
        proposal = {"kind": "revision", "field": prior["field"], "subject": prior["subject"],
                    "value": value, "unit": unit, "source": target["source"]}
        if operator:
            proposal["operator"] = operator
            anchored = occurrence(target["source"], start, field=prior["field"], subject="", hard=True,
                                  operator=operator, matches=[proposal])
            for key in ("obligations", "unknowns"):
                turn[key] = [item for item in turn[key] if item["span"] != target["span"] or item["field"] not in {
                    concept, prior["field"], "constraint",
                }]
            turn["obligations"].append(anchored)
        edit.update(status="PROPOSED_TARGET", prior_claim_ids=[prior["id"]],
                    prior_source_revision=prior["source_revision"],
                    requires="confirm_correction" if prior["confirmed_at"] else "review_original")
        yield proposal, {"prior_claim_id": prior["id"], "income_basis": basis or None if concept == "income" else None}


def bind_resource_edits(turn, claims, drafts):
    """Attach parsed resource replacements to one earlier, confirmed ledger entry."""
    replacements = {}
    for draft in drafts:
        if draft["role"] == "revision":
            replacements[draft["source"]] = draft
        else:
            yield draft

    for edit in turn.get("edits", ()):
        source = edit["target"]["source"]
        identity = resource_edit_identity(source) if edit["operation"] == "replace" else None
        if identity is None:
            continue
        subject, period = identity
        priors = [item for item in claims if item["field"].startswith(DEMAND)
                  and (period is None or item["field"] == DEMAND + period)
                  and item["subject"] == subject and item["unit"] == UNIT
                  and item["status"] not in _STOP and item["confirmed_at"]
                  and item.get("source_revision") is not None and item["evidence_kind"] == "fact"
                  and (item.get("metadata") or {}).get("channel") == "user_self_report"]
        ids = [item["id"] for item in priors]
        edit["challenged_claim_ids"] = ids
        if len(priors) != 1:
            edit.update(status="AMBIGUOUS_TARGET" if priors else "UNRESOLVED_TARGET",
                        possible_claims=ids, needs_target=True)
            continue
        [prior] = priors
        draft = replacements.get(source)
        if draft is None or draft["field"] != prior["field"]:
            edit.update(status="UNRESOLVED_VALUE", prior_claim_ids=ids, needs_value=True)
            continue
        metadata = {**draft["metadata"], "revision_binding": {"prior_claim_id": prior["id"]}}
        if metadata.get("scope") is None:
            metadata["scope"] = prior["metadata"].get("scope")
        edit.update(status="PROPOSED_TARGET", prior_claim_ids=ids,
                    prior_source_revision=prior["source_revision"], requires="confirm_correction")
        yield {**draft, "metadata": metadata}


def conflicting_edits(edits):
    """Require one unambiguous instruction per challenged ledger entry."""
    targets = [set(edit.get("challenged_claim_ids", ())) | set(edit.get("prior_claim_ids", ())) for edit in edits]
    counts = Counter(claim_id for ids in targets for claim_id in ids)
    sources = set()
    for edit, ids in zip(edits, targets):
        if any(counts[claim_id] > 1 for claim_id in ids):
            edit.pop("requires", None)
            edit.update(status="CONFLICTING_EDITS", needs_value=True)
            sources.add(edit["target"]["source"])
    return sources


def reviewed_edits(claims):
    """Identify explicit feedback outcomes using the ledger's own identifiers."""
    outcomes = []
    for item in claims:
        if item["supersedes"]:
            outcome, prior = "CORRECTION", item["supersedes"]
        elif item["status"] == "DISMISSED":
            outcome, prior = "DISMISSED_INTERPRETATION", None
        elif item["status"] == "WITHDRAWN":
            outcome, prior = "EVIDENCE_WITHDRAWAL", None
        else:
            continue
        metadata = item.get("metadata") or {}
        outcomes.append({"outcome": outcome, "claim_id": item["id"], "prior_claim_id": prior,
                         "parser": metadata.get("version"), "source_revision": item.get("source_revision"),
                         "field": item["field"], "research_use": "NOT_AUTHORIZED"})
    return outcomes
