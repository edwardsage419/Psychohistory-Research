"""Bind a declared unit to the unique adjacent amount and its original period."""

from fractions import Fraction
from hashlib import sha256
import re
from types import SimpleNamespace
from unicodedata import normalize

from .decision_clause_topics import _declared_topic, attach_clause_topics
from .decision_cognition import METRICS, NOTICE_SOURCE, _CONCEPT_WORD, _METRIC_WORD, unresolved_source_attribution
from .decision_comparison_composition import _ATTRIBUTIVE_PREDICATE
from .decision_feasibility import GATE_ID, check_constraint
from .decision_language import (
    _COMPOSED_NUMERAL, _COST, _COUNTED_PERIOD, _CURRENCY_PREFIX, _CYCLE, _EXTENDED_UNITS, _PERIODS, _qualified_number,
    _unquoted_boundaries, quantity_scope_issue, single_sentence_clauses,
)
from .decision_quantities import _COUNT_UNITS, _CURRENCY_NAMES, _SIGN_PREFIX, currency_unit, unit_scale
from .decision_semantics import _EARLIER_NEGATION, _EXPLICIT_DUTY, _NEGATED_PROHIBITION, comparison_modality, source_anchor
from .decision_sequence_language import _anchor, complete_scalar_bridge
from .decision_structured_language import _OPERATOR, _REPORT, hypotheses


_UNIT_DECLARATION = re.compile(r"(?P<label>计量单位|单位|币种)\s*(?:为|是|用|按)\s*(?P<unit>[^，。,\s]{1,16})")
_CURRENCIES = frozenset(_CURRENCY_NAMES)
_UNSPECIFIED_CURRENCIES = {"元", "块", "块钱", "¥", "￥"}
_MONEY_CONCEPTS = {"cost", "income", "rent", "parking"}
_UNIT_EDGE = " \t\u3000\"'“”‘’「」『』《》"
_PER = re.compile(r"(?:每|按|[/／])\s*")
_DENOMINATOR = re.compile(rf"{_CYCLE}|户|份|组|件|张|台|箱|单|笔|桶")
_NAMED_PROPERTY = re.compile(r"[\w· -]{2,80}")
_PROVISIONAL_HEAD = re.compile(r"(?:(?:先|临时|臨時|暂时|暫時|暂且|暫且)\s*)?(?:暂|暫|初|拟|擬)[定订訂估判设設]|疑(?:似|为|為)")
_ATTESTATION_HEAD = re.compile(
    r"^(?:[^\W\d_]{1,16}?(?<![的])(?:通知|告知|通告|通报|通報|载明|載明|写明|寫明|注明|註明)|"
    r"(?:口头|口頭|书面|書面)(?:承诺|承諾))"
)
_BOUND_RELATIONS = {"upper_inclusive": "<=", "upper_strict": "<", "lower_inclusive": ">=", "lower_strict": ">"}
_OPERATOR_RELATIONS = {"ceiling": "<=", "low": "<", "floor": ">=", "high": ">"}
_DIMENSION_HEADS = (
    (re.compile(r"(?:时长|時間|时间|耗时|用时|等待|等候|工时)$"), {"minute"}),
    (re.compile(r"(?:距离|路程|厚度|长度|高度|宽度|深度|直径|半径|尺寸)$"), {"meter"}),
    (re.compile(r"(?:间隔|間隔)$"), {"minute", "meter"}),
    (re.compile(r"(?:重量|净重|毛重|自重|载重)$"), {"gram"}),
    (re.compile(r"(?:容积|容積|水量|进液量|出液量|储液量|液体体积)$"), {"liter"}),
    (re.compile(r"(?:比例|占比|百分比)$"), {"ratio"}),
    (re.compile(r"(?:次数|频次)$"), {"count"}),
    (re.compile(r"人数$"), {"person"}),
)
_GOVERNING_PREDICATE = re.compile(r"要求|规定|規定|约定|約定|希望|坚持|堅持|建议|建議")
_AVERAGED_PERIOD = re.compile(rf"(?:{_CYCLE}|场|晚)(?:度)?(?:平均|均)|平均每")
_PERIOD_EXTENSION = re.compile(r"度|份|半|末|初|上旬|中旬|下旬")
_RATE_FOLLOWER = re.compile(rf"(?:{_DENOMINATOR.pattern}|自然|公历|工作|晚|夜)")


def _declared_unit(clause):
    heading = _UNIT_DECLARATION.fullmatch(clause)
    if heading is None:
        return None
    token = heading["unit"]
    match = _EXTENDED_UNITS.fullmatch(token)
    unit = match.lastgroup if match else None
    currency = currency_unit(token)
    if currency in _CURRENCIES and token not in _UNSPECIFIED_CURRENCIES:
        return currency, heading.span("unit")
    if heading["label"] == "币种" or not unit or unit in {"currency", "quarter_hour"}:
        return None
    return _COUNT_UNITS.get(token, unit), heading.span("unit")


def _compatible_unit(metric, unit, *, require_axis=False, terminal=False):
    nominal = _PERIODS.sub("", metric).strip()
    monetary = (any(not terminal or hit.end() == len(nominal) for hit in re.finditer(_COST, nominal))
                or any(hit.lastgroup in _MONEY_CONCEPTS and (not terminal or hit.end() == len(nominal))
                       for hit in _CONCEPT_WORD.finditer(nominal))
                or len(nominal) > 2 and nominal.endswith("费") and not nominal.endswith("耗费"))
    if monetary or unit in _CURRENCIES:
        return bool(monetary) and unit in _CURRENCIES
    axes = {METRICS[hit.lastgroup][1] for hit in _METRIC_WORD.finditer(metric) if not terminal or hit.end() == len(metric)}
    canonical, _ = unit_scale(unit)
    if (require_axis or terminal) and not axes:
        return any(head.search(nominal) and canonical in compatible for head, compatible in _DIMENSION_HEADS)
    return not axes or axes == {canonical}


def named_currencies(source):
    return {currency_unit(hit[0]) for hit in _EXTENDED_UNITS.finditer(normalize("NFKC", source))
            if hit.lastgroup == "currency" and hit[0] not in _UNSPECIFIED_CURRENCIES}


def _complete_scalar(amount, source, start, end):
    if source[start:end] != amount[start:end] or quantity_scope_issue(source):
        return False
    left = normalize("NFKC", amount[:start]).rstrip(_UNIT_EDGE)
    right = normalize("NFKC", amount[end:]).lstrip(_UNIT_EDGE)
    if _SIGN_PREFIX.search(left) or _CURRENCY_PREFIX.search(left) or _EXTENDED_UNITS.match(right):
        return False
    return any((hit.start(), hit.start() + len(hit[0].rstrip())) == (start, end)
               for hit in _COMPOSED_NUMERAL.finditer(source))


def _period_source(text, originals):
    periods = []
    for clause, start in originals:
        visible = _unquoted_boundaries(clause)
        stated = list(_PERIODS.finditer(clause))
        if _COUNTED_PERIOD.search(clause) or any(visible[hit.start():hit.end()] != hit[0] for hit in stated):
            return None
        for prefix in _PER.finditer(clause):
            first = prefix.start()
            if _PERIODS.match(clause, first):
                continue
            if _EXTENDED_UNITS.match(clause, prefix.end()) or _DENOMINATOR.match(clause, prefix.end()):
                return None
        periods.extend((hit.lastgroup, _anchor(text, start + hit.start(), start + hit.end()))
                       for hit in stated)
    if len(periods) > 1:
        return None
    return periods[0] if periods else (None, None)


def _compatible_operator(operator, comparison):
    lexeme = _OPERATOR.fullmatch(operator["source"])
    return lexeme is not None and _OPERATOR_RELATIONS.get(lexeme.lastgroup) == comparison


def _closed_operator_prefix(text, first, operator):
    left = _unquoted_boundaries(text[first:operator["start"]])
    return not (_EARLIER_NEGATION.search(left) or _NEGATED_PROHIBITION.search(left)
                or any(term.lastgroup in _OPERATOR_RELATIONS for term in _OPERATOR.finditer(left)))


def _covered_rates(text, first, end, period):
    if _AVERAGED_PERIOD.search(text, first, end):
        return False
    if period and first <= period["end"] < end and _PERIOD_EXTENSION.match(text, period["end"], end):
        return False
    for rate in _PER.finditer(text, first, end):
        if (rate[0].startswith("按") and not _RATE_FOLLOWER.match(text, rate.end(), end)
                and not _COMPOSED_NUMERAL.match(text, rate.end(), end) and not _EXTENDED_UNITS.match(text, rate.end(), end)):
            continue
        if not period or not period["start"] <= rate.start() < rate.end() <= period["end"]:
            return False
    return True


def _complete_clause_scalar(text, frame, original_clauses, period):
    parts = frame["parts"]
    operator, quantity = parts["operator"], parts["quantity"]
    amount, first = original_clauses[-1]
    if not complete_scalar_bridge(text, first, first + len(amount), operator, quantity):
        return False
    if frame["kind"] in _BOUND_RELATIONS and not _compatible_operator(operator, _BOUND_RELATIONS[frame["kind"]]):
        return False
    if not _closed_operator_prefix(text, first, operator):
        return False
    if frame["kind"] in _BOUND_RELATIONS and comparison_modality(text[first:operator["end"]]) is not None:
        return False
    if any(not _covered_rates(text, start, start + len(clause), period) for clause, start in original_clauses):
        return False
    if (parts.get("time") is not None and parts["time"] != period
            or any(scope["kind"] == "time" and _anchor(text, scope["start"], scope["end"]) != period
                   for scope in frame.get("scopes", ()))):
        return False
    negation = parts.get("negation")
    return not negation or operator["start"] <= negation["start"] < negation["end"] <= operator["end"]


def _binding(text, frame, clauses, *, closed_scalar=False):
    parts = frame["parts"]
    amount, amount_start = clauses[-2]
    statement, unit_start = clauses[-1]
    quantity = parts["quantity"]
    metric = parts.get("metric")
    value = _qualified_number(quantity["source"])
    unit_reading = _declared_unit(statement)
    if (not unit_reading or not value or not metric or "operator" not in parts
            or frame.get("reading") not in {"direct", "estimated"} or "speaker" in parts
            or not amount_start <= quantity["start"] < quantity["end"] <= amount_start + len(amount)):
        return None
    source = _unquoted_boundaries(amount)
    start, end = (quantity[key] - amount_start for key in ("start", "end"))
    unit, unit_span = unit_reading
    if (_REPORT.search(source) or not _complete_scalar(amount, source, start, end)
            or any(named_currencies(clause) for clause, _ in clauses[:-1])
            or not _compatible_unit(metric["source"], unit)):
        return None
    if len(clauses) == 3:
        topic, first = clauses[0]
        source_topic = _declared_topic(text, topic, first)
        if (not source_topic or quantity_scope_issue(_unquoted_boundaries(topic))
                or parts.get("topic") != _anchor(text, first, first + len(topic))
                or any(parts.get(role) != source_topic[0].get(role) for role in ("subject", "metric"))):
            return None
    period = _period_source(text, clauses[:-1])
    if period is None:
        return None
    period_name, period_anchor = period
    if closed_scalar and not _complete_clause_scalar(text, frame, clauses[:-1], period_anchor):
        return None
    anchors = {"unit_declaration": _anchor(text, unit_start, unit_start + len(statement)),
               "unit": _anchor(text, *(unit_start + pos for pos in unit_span))}
    if period_anchor:
        anchors["period"] = period_anchor
    return {"value": value, "unit": unit, "period": period_name}, anchors


def attach_clause_units(text, frames, *, closed_scalar=False):
    if len(frames) != 1 or not any(label in text for label in ("单位", "币种")):
        return frames
    clauses = single_sentence_clauses(text)
    if len(clauses) not in {2, 3}:
        return frames
    statement, end_at = clauses[-1]
    first, end = clauses[0][1], end_at + len(statement)
    if end - first > 400 or not _declared_unit(statement):
        return frames
    [frame] = frames
    if len(clauses) == 3:
        prefix, prefix_at = clauses[-2]
        [frame] = attach_clause_topics(text[:prefix_at + len(prefix)], frames)
    result = _binding(text, frame, clauses, closed_scalar=closed_scalar)
    if result is None:
        return frames
    quantity, anchors = result
    return [{**frame, **_anchor(text, first, end), "parts": {**frame["parts"], **anchors},
             "qualified_quantity": quantity}]


def validate_clause_unit(text, frame, *, closed_scalar=False):
    clauses = single_sentence_clauses(text)
    result = _binding(text, frame, clauses, closed_scalar=closed_scalar) if len(clauses) in {2, 3} else None
    if result is None:
        raise ValueError("A qualified quantity requires its source and declared unit")
    quantity, anchors = result
    if (frame["qualified_quantity"] != quantity
            or any(frame["parts"].get(role) != source for role, source in anchors.items())
            or "period" in frame["parts"] and "period" not in anchors):
        raise ValueError("The declaration does not match the anchored value, unit and period")
    return quantity


def _unresolved_named_source(clause):
    return (_unquoted_boundaries(clause) != clause or unresolved_source_attribution(clause)
            or any(pattern.search(clause) for pattern in (
                _REPORT, _ATTRIBUTIVE_PREDICATE, _GOVERNING_PREDICATE, NOTICE_SOURCE, _ATTESTATION_HEAD))
            or _PROVISIONAL_HEAD.match(clause))


def _named_unit_declaration(text, raw):
    clauses = single_sentence_clauses(text)
    if len(clauses) != 1 or any(char in text for char in "？?"):
        return None
    [(clause, first)] = clauses
    if _unresolved_named_source(clause):
        return None
    statement = _UNIT_DECLARATION.search(clause)
    if statement is None or statement.end() != len(clause):
        return None
    target = clause[:statement.start()].rstrip().removesuffix("的").rstrip()
    declared = _declared_unit(statement[0])
    if not declared or not _NAMED_PROPERTY.fullmatch(target):
        return None
    unit, (lo, hi) = declared
    start = first + statement.start()
    return unit, {"revision": raw["revision"], "raw_sha256": raw["raw_sha256"],
                  "target": source_anchor(target, first, raw["raw_sha256"]),
                  "anchor": source_anchor(clause, first, raw["raw_sha256"]),
                  "unit": source_anchor(text[start + lo:start + hi], start + lo, raw["raw_sha256"])}


def _named_scalar(text, raw, target, unit):
    clauses = single_sentence_clauses(text)
    if len(clauses) != 1 or any(char in text for char in "？?"):
        return None
    [(clause, first)] = clauses
    visible = _unquoted_boundaries(clause)
    if _unresolved_named_source(clause) or named_currencies(visible):
        return None
    frames = hypotheses(text, qualify_unit_tails=True, extended_dimensions=True, complete_quantity_frames=True,
                        contextual_single_scalar=True)
    if len(frames) != 1:
        return None
    [frame] = frames
    parts = frame.parts
    metric, operator, quantity = parts.get("metric"), parts.get("operator"), parts["quantity"]
    if (frame.scope != "direct" or frame.cue not in _BOUND_RELATIONS or not metric or frame.quantity["unit"]
            or not operator or {"speaker", "guard", "reference", "revision_marker"} & parts.keys()):
        return None
    comparison = _BOUND_RELATIONS[frame.cue]
    if (operator["source"].startswith("比") or not _compatible_operator(operator, comparison)
            or not _closed_operator_prefix(text, first, operator)
            or comparison_modality(text[first:operator["end"]]) is not None
            or not complete_scalar_bridge(text, first, first + len(clause), operator, quantity)):
        return None
    lo, hi = (quantity[key] - first for key in ("start", "end"))
    if not _complete_scalar(clause, visible, lo, hi):
        return None
    period = _period_source(text, clauses)
    if period is None or not _compatible_unit(metric["source"], unit):
        return None
    if unit not in _CURRENCIES and not _METRIC_WORD.search(metric["source"]):
        return None
    period_name, period_anchor = period
    subject = parts.get("subject")
    target_start, target_end = metric["start"], metric["end"]
    if subject:
        if text[subject["end"]:target_start] != "的":
            return None
        target_start = subject["start"]
    label = text[target_start:target_end].rstrip()
    if (label != target and period_anchor and metric["start"] <= period_anchor["start"] < target_end
            and period_anchor["end"] == target_end):
        label = text[target_start:period_anchor["start"]].rstrip()
    if label != target:
        return None
    modal = parts.get("modal")
    if modal and operator["start"] <= modal["start"] < modal["end"] <= operator["end"]:
        modal = None  # A composite operator already proves its embedded modal.
    if modal and (not _EXPLICIT_DUTY.fullmatch(modal["source"]) or modal["end"] > operator["start"]):
        return None
    property_anchor = _anchor(text, target_start, target_start + len(label))
    if not _complete_named_bound(text, first, first + len(clause), property_anchor, operator, quantity, period_anchor, modal):
        return None
    value = _qualified_number(quantity["source"])
    if value is None:
        return None
    digest = raw["raw_sha256"]
    evidence = {"revision": raw["revision"], "raw_sha256": digest, "anchor": source_anchor(clause, first, digest),
                "target": source_anchor(label, target_start, digest),
                "value": source_anchor(quantity["source"], quantity["start"], digest),
                "operator": source_anchor(operator["source"], operator["start"], digest)}
    for role, anchor in (("period", period_anchor), ("modal", modal)):
        if anchor:
            evidence[role] = source_anchor(anchor["source"], anchor["start"], digest)
    return {"value": value, "period": period_name, "comparison": comparison, "original": evidence}


def _complete_named_bound(text, first, end, target, operator, quantity, period, modal):
    anchors = [target, operator, quantity]
    if modal:
        anchors.append(modal)
    if period and not target["start"] <= period["start"] < period["end"] <= target["end"]:
        anchors.append(period)
    if not _covered_rates(text, first, end, period):
        return False
    for anchor in sorted(anchors, key=lambda item: item["start"]):
        start, stop = anchor["start"], anchor["end"]
        if not first <= start < stop <= end or text[first:start].strip():
            return False
        first = stop
    return not text[first:end].strip()


def named_unit_followup(text, raw, prior_text, prior_raw):
    """Read back an explicit qualification of one named, adjacent original scalar."""
    if (not any(label in text for label in ("单位", "币种")) or prior_raw["revision"] + 1 != raw["revision"]
            or any(prior_raw[key] != raw[key] for key in ("session_instance", "authority_generation"))
            or any(sha256(source.encode()).hexdigest() != turn["raw_sha256"]
                   for source, turn in ((text, raw), (prior_text, prior_raw)))):
        return None
    named = _named_unit_declaration(text, raw)
    if named is None:
        return None
    unit, declaration = named
    original = _named_scalar(prior_text, prior_raw, declaration["target"]["source"], unit)
    if original is None:
        return None
    return {**original, "unit": unit, "declaration": declaration, "status": "REVIEW_REQUIRED", "authority": "NONE"}


def evaluate_named_interval(review, observation):
    """Compare caller-supplied observations without adopting them into the ledger."""
    bound_unit, bound_scale = unit_scale(review["unit"])
    observed_unit, observed_scale = unit_scale(observation.unit)
    status, calculation = "UNKNOWN", None
    if observation.target != review["original"]["target"]["source"]:
        reason = "观测属性与原文不一致。"
    elif observation.horizon != review["period"]:
        reason = "观测与原文的计量周期不一致。"
    elif bound_unit != observed_unit:
        reason = "观测与原文的度量单位或币种不一致。"
    elif (observation.kind != "fact" or not observation.source.strip() or observation.lower is None
          or observation.upper is None or observation.lower < 0):
        reason = "请提供带有来源的非负实测闭区间。"
    elif bound_unit in _COUNT_UNITS.values() and any(point % 1 for point in (observation.lower, observation.upper)):
        reason = "计数区间的上下界必须为整数。"
    else:
        threshold = Fraction(review["value"]) * bound_scale
        lower, upper = (Fraction(point) * observed_scale for point in (observation.lower, observation.upper))
        # C028 only requires ordered endpoints and preserves rational comparisons.
        bound = SimpleNamespace(threshold=threshold, operator=review["comparison"], unit=bound_unit,
                                horizon=review["period"], source=review["original"]["anchor"]["source"])
        interval = SimpleNamespace(lower=lower, upper=upper, unit=bound_unit, horizon=observation.horizon,
                                   kind=observation.kind, source=observation.source)
        status, reason = check_constraint(bound, interval, None)
        calculation = {key: [str(term) for term in point.as_integer_ratio()]
                       for key, point in (("threshold", threshold), ("lower", lower), ("upper", upper))}
        calculation.update(unit=bound_unit, comparison=review["comparison"])
    return {"method_id": GATE_ID, "status": status, "reason": reason, "calculation": calculation,
            "authority": "NONE", "admission": "NOT_ADMITTED", "source": review,
            "observation": observation.model_dump(mode="json")}


def compare_named_intervals(prior, current, observation):
    def scope(review):
        return (review["original"]["target"]["source"], review["period"], review["comparison"], unit_scale(review["unit"])[0])

    if scope(prior) != scope(current):
        raise ValueError("请选择同一属性、周期、比较方式和量纲的两项数值。")
    earlier, latest = (evaluate_named_interval(review, observation) for review in (prior, current))
    comparable = all(item["status"] != "UNKNOWN" for item in (earlier, latest))
    return {"method_id": GATE_ID, "authority": "NONE", "admission": "NOT_ADMITTED",
            "status": "RECOMPUTED" if comparable else "UNKNOWN",
            "outcome_changed": earlier["status"] != latest["status"] if comparable else None,
            "prior": earlier, "current": latest}
