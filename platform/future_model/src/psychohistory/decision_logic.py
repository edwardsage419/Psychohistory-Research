"""Source-bound conditional expressions over qualified quantities.

The evidence ledger owns facts. Formulas bind to stable option identities and
the evaluator reports local implication results without publishing new facts.
"""

from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import prod
import operator
import re

from .decision_cognition import METRICS, _CONCEPT_WORD, _GLUE, _METRIC_WORD, _POST_BOUND
from .decision_continuity import reference_pair_at
from .decision_conversation_math import _typed_interval, evidence_number, income_scope
from .decision_language import _lexical_candidates, _option_aliases
from .decision_quantities import quantity_expression
from .decision_semantics import COMPARATORS, comparison, comparison_modality, income_basis, source_anchor

_OPERATORS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}
_OPENER = re.compile(r"^(?:前提是|如果说|如果|假如|假设|除非|若是|只要|一旦|万一|要是|若)\s*")
_TARGET = re.compile(r"^(?:那么|否则|则|就)\s*")
_SCOPE_CONTINUATION = re.compile(
    r"[。；;]\s*(?:(?:但(?:是)?|不过)\s*)?(?:(?:这(?:个|条)?条件|该条件)\s*)?(?:仅|只)(?:限|适用|在|用于)"
)
_INCOME_BASIS = re.compile(r"扣税前|扣税后|税前|税后|到手|实发|应发")
_MODAL_GUARD = re.compile(r"必须|务必|不得|不能|不可以|不允许|绝不|只接受|只考虑|硬约束|底线")
_CONNECTIVE = re.compile(r"并且|而且|同时|或者|且|或(?!等于)")
_NEGATE = re.compile(r"^(?:并非|不是)\s*(?=[(（])")
_PAIRS = {"(": ")", "（": "）"}
_DIRECTIONS = {"并且": "and", "而且": "and", "同时": "and", "且": "and", "或者": "or", "或": "or"}
_UNCONFIRMED = {"guard_status": "UNKNOWN", "status": "UNKNOWN", "representatives": 0}
_CONFIRMED = {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}
_MAX_ATOMS = 12
_MAX_REPRESENTATIVES = 10000
_MAX_CONDITIONS = 96
_LEGACY_QUANTITIES = {
    "cost": ("yuan", "CNY", None, Fraction(1)),
    "income": ("yuan/month", "CNY", "month", Fraction(1)),
    "hours": ("hours/week", "minute", "week", Fraction(1, 60)),
    "onsite": ("days/week", "day", "week", Fraction(1)),
}


def _top_level(text):
    """Find conjunctions/disjunctions and the end of an outer group."""
    stack = []
    cuts = []
    outer_end = None
    index = 0
    while index < len(text):
        char = text[index]
        if char in _PAIRS:
            stack.append(_PAIRS[char])
        elif char in _PAIRS.values():
            if not stack or stack.pop() != char:
                raise ValueError("unbalanced condition")
            if not stack and text[0] in _PAIRS and outer_end is None:
                outer_end = index
        elif not stack and (connective := _CONNECTIVE.match(text, index)):
            cuts.append(connective)
            index = connective.end()
            continue
        index += 1
    if stack:
        raise ValueError("unbalanced condition")
    return cuts, outer_end


def _atoms(expression):
    if expression["operation"] == "comparison":
        yield expression
    else:
        for child in expression["operands"]:
            yield from _atoms(child)


def _compile_expression(text, start, digest, aliases, guard, *, depth=0):
    leading = len(text) - len(text.lstrip())
    text, start = text.strip(), start + leading
    if not text or depth > 8:
        raise ValueError("empty or deep condition")
    cuts, outer_end = _top_level(text)
    if cuts:
        kinds = {_DIRECTIONS[cut[0]] for cut in cuts}
        if len(kinds) != 1:
            raise ValueError("mixed connectives require grouping")
        children = []
        offset = 0
        for cut in cuts:
            children.append(_compile_expression(
                text[offset:cut.start()], start + offset, digest, aliases, guard, depth=depth + 1))
            offset = cut.end()
        children.append(_compile_expression(text[offset:], start + offset, digest, aliases, guard, depth=depth + 1))
        return {"operation": kinds.pop(), "operands": children}
    if outer_end == len(text) - 1:
        return _compile_expression(text[1:-1], start + 1, digest, aliases, guard, depth=depth + 1)
    if (negated := _NEGATE.match(text)) and guard:
        remainder = text[negated.end():]
        _, closing = _top_level(remainder)
        if closing == len(remainder) - 1:
            return {"operation": "not", "operands": [_compile_expression(
                remainder, start + negated.end(), digest, aliases, guard, depth=depth + 1)]}
    return _compile_comparison(text, start, digest, aliases, guard)


def _compile_comparison(text, start, digest, aliases, guard):
    name = next((name for name in aliases if text.startswith(name)), None)
    if name is None:
        raise ValueError("unresolved quantity subject")
    body = text[len(name):].lstrip("：: ")
    op = comparison(body)
    if comparison_modality(body) is not None or guard and _MODAL_GUARD.search(body):
        raise ValueError("unresolved comparison")
    metrics = list(_METRIC_WORD.finditer(body))
    if not metrics:
        metrics = [hit for hit in _CONCEPT_WORD.finditer(body)
                   if hit.lastgroup in _LEGACY_QUANTITIES and hit[0] != "预算"]
    if len(metrics) != 1:
        raise ValueError("comparison must bind one quantity and one metric")
    metric = metrics[0]
    quantities = _lexical_candidates(body, digest, compose=True)
    if any(item["kind"] != "quantity" for item in quantities):
        raise ValueError("unsupported temporal comparison")
    quantity = quantity_expression(body, 0, quantities, digest)
    if not quantity or quantity["kind"] == "range":
        raise ValueError("ambiguous comparison quantity")
    if (scope := quantity.get("period_scope")) and scope["kind"] != "RECURRENCE":
        raise ValueError("a calendar or relative window needs separate evidence")
    concept = metric.lastgroup
    if concept in METRICS:
        unit = quantity_unit = METRICS[concept][1]
        scale = Fraction(1)
        period = "event" if concept == "duration_session" and quantity["period"] == "event" else None
    else:
        unit, quantity_unit, period, scale = _LEGACY_QUANTITIES[concept]
    if quantity["unit"] != quantity_unit or quantity["period"] != period:
        raise ValueError("unsupported quantity time scope")
    quantity_span = quantity["anchor"]["span"]
    relation = next(COMPARATORS.finditer(body), None)
    if op in _OPERATORS and relation.end() <= quantity_span["start"]:
        comparison_span = relation.span()
    elif op is None and (suffix := _POST_BOUND.fullmatch(body[quantity_span["end"]:])):
        op = ">=" if suffix[1] == "以上" else "<="
        comparison_span = quantity_span["end"], len(body)
    else:
        raise ValueError("unresolved comparison direction")
    spans = [metric.span(), (quantity_span["start"], quantity_span["end"]),
             comparison_span]
    for item in quantities:
        if period:
            scope = item["period_anchor"]["span"]
            edge = scope["start"], scope["end"]
            if edge[0] >= metric.start() and edge[1] <= metric.end():
                continue
            if period == "event":
                raise ValueError("event period must belong to the metric")
            if edge not in spans:
                spans.append(edge)
    scope = period or "current"
    if concept == "income":
        basis = income_basis(body)
        if basis is None:
            raise ValueError("incompatible income bases")
        scope = _income_period(basis)
        spans.extend(match.span() for match in _INCOME_BASIS.finditer(body))
    elif concept == "duration_session":
        scope = "current"  # The metric already denotes a named single activity.
    position = 0
    residue = []
    for left, right in sorted(spans):
        if left < position:
            raise ValueError("overlapping predicate tokens")
        residue.append(body[position:left])
        position = right
    residue.append(body[position:])
    if _GLUE.sub("", " ".join(residue)).replace("实际", "").replace("当前", ""):
        raise ValueError("unsupported scope or predicate")
    return {"operation": "comparison", "key": [aliases[name], concept, unit, scope],
            "operator": op, "threshold": str(Fraction(quantity["lower"]) * scale),
            "anchor": source_anchor(text, start, digest)}


def _income_period(basis):
    return f"month:{basis}" if basis else "month"


def _overlap(first, second):
    left, right = first["span"], second["span"]
    return left["start"] < right["end"] and right["start"] < left["end"]


def compile_conditions(turn, options, *, text=None, reference_pair=None):
    """Compile the native parser's relation anchors once, with turn-local identities."""
    identities = {option["label"]: option["id"] for option in options}
    names = {alias: identities[label] for alias, label in _option_aliases(identities).items()
             if alias not in {"前者", "后者"}}
    digest = turn["raw_sha256"]
    if text is not None and sha256(text.encode()).hexdigest() != digest:
        return []
    relations = turn.get("relations", ())
    attributed = [relation["target"] for relation in relations if relation["kind"] == "attribution"]
    unavailable = [frame for frame in turn.get("frames", ())
                   if frame.get("actor") or frame.get("epistemic") in {"REPORTED", "COUNTERFACTUAL"}
                   or frame.get("scope") == "previous"]
    result = []
    for relation in relations:
        if relation["kind"] != "condition":
            continue
        guard, target = relation["guard"], relation["target"]
        rule = {"guard_anchor": guard, "target_anchor": target, "polarity": relation["polarity"],
                "authority": "NONE"}
        result.append(rule)
        if relation.get("quoted_guard") or relation.get("qualification"):
            rule["reason"] = "UNQUALIFIED_SCOPE"
            continue
        if text is not None:
            if any(text[a["span"]["start"]:a["span"]["end"]] != a["source"] for a in (guard, target)):
                rule["reason"] = "UNQUALIFIED_SCOPE"
                continue
            following = re.split(r"[。！？?!；;\n]", text[target["span"]["end"]:], maxsplit=1)
            end = target["span"]["end"] + len(following[0])
            if text[end:end + 1] in {"?", "？"} or _SCOPE_CONTINUATION.match(text, end):
                rule["reason"] = "UNQUALIFIED_SCOPE"
                continue
        if any(_overlap(anchor, span) for anchor in (guard, target) for span in (*attributed, *unavailable)):
            rule["reason"] = "UNQUALIFIED_SCOPE"
            continue
        guard_prefix = _OPENER.match(guard["source"])
        target_prefix = _TARGET.match(target["source"])
        if (not guard_prefix or relation.get("guard_role") == "NECESSARY"
                or target["source"].startswith(("才", "我才", "本人才能"))):
            rule["reason"] = "UNSUPPORTED_RELATION"
            continue
        if guard_prefix[0].strip() == "假设":
            rule["scope"] = "HYPOTHETICAL"
        pair = (reference_pair_at(turn, guard["span"]["start"]) if "pair_declarations" in turn
                else turn.get("ordered_pair") or reference_pair)
        aliases = names.copy()
        if pair and len(pair) == 2 and pair[0] != pair[1] and all(label in identities for label in pair):
            aliases.update({term: identities[label] for term, label in zip(("前者", "后者"), pair)})
        aliases = dict(sorted(aliases.items(), key=lambda item: (-len(item[0]), item[0])))
        try:
            def parse(anchor, prefix, is_guard):
                offset = prefix.end() if prefix else 0
                return _compile_expression(anchor["source"][offset:], anchor["span"]["start"] + offset,
                                           digest, aliases, is_guard)

            premise = parse(guard, guard_prefix, True)
            effect = parse(target, target_prefix, False)
            if sum(1 for tree in (premise, effect) for _ in _atoms(tree)) > _MAX_ATOMS:
                raise ValueError("too many atoms")
            rule.update(guard=premise, target=effect)
        except ValueError:
            rule["reason"] = "UNSUPPORTED_EXPRESSION"
    unresolved = {(rule["guard_anchor"]["id"], rule["polarity"]) for rule in result if "reason" in rule}
    for rule in result:
        if (rule["guard_anchor"]["id"], rule["polarity"]) in unresolved:
            # A continuation can restrict an earlier consequence. Until the
            # entire branch scope is known, each target stays descriptive.
            rule.setdefault("reason", "UNRESOLVED_BRANCH_SCOPE")
    return result


def _truth(expression, point):
    operation = expression["operation"]
    if operation == "comparison":
        return _OPERATORS[expression["operator"]](point[tuple(expression["key"])], Fraction(expression["threshold"]))
    children = expression["operands"]
    if operation == "not":
        return not _truth(children[0], point)
    values = (_truth(child, point) for child in children)
    return all(values) if operation == "and" else any(values)


def _thresholds(rule):
    thresholds = defaultdict(set)
    for tree in (rule["guard"], rule["target"]):
        for atom in _atoms(tree):
            thresholds[tuple(atom["key"])].add(Fraction(atom["threshold"]))
    return thresholds


def _representatives(thresholds, interval):
    if interval is None:
        cuts = sorted(thresholds)
        cuts = [cuts[0] - 1, *cuts, cuts[-1] + 1]
    else:
        lo, hi = map(Fraction, interval)
        if lo > hi:
            raise ValueError("reversed interval")
        cuts = sorted({lo, hi, *(x for x in thresholds if lo <= x <= hi)})
    return cuts + [(left + right) / 2 for left, right in zip(cuts, cuts[1:])]


def _evaluate(rule, support, *, partial, exact, budget):
    if not rule.get("guard") or not support or not 1 <= budget <= _MAX_REPRESENTATIVES:
        return dict(_UNCONFIRMED)
    thresholds = _thresholds(rule)
    keys = tuple(thresholds)
    partition = []
    count = 0
    try:
        for box in support:
            if not partial and any(box.get(key) is None for key in keys):
                return dict(_UNCONFIRMED)
            grids = [_representatives(thresholds[key], box.get(key)) for key in keys]
            count += prod(map(len, grids))
            if count > budget:
                return dict(_UNCONFIRMED)
            partition.append(grids)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return dict(_UNCONFIRMED)
    active = inactive = violation = satisfaction = False
    negate = rule["polarity"] == "when_false"
    for grids in partition:
        for values in product(*grids):
            point = dict(zip(keys, values))
            triggered = _truth(rule["guard"], point) != negate
            active |= triggered
            inactive |= not triggered
            if triggered and not _truth(rule["target"], point):
                violation = True
            else:
                satisfaction = True
    unresolved = "POSSIBLE" if exact else "UNKNOWN"
    guard_status = unresolved if active and inactive else "TRUE" if active else "FALSE"
    status = ("INACTIVE" if not active else "PASS" if not violation
              else "FAIL" if not satisfaction else unresolved)
    return {"guard_status": guard_status, "status": status, "representatives": count}


def evaluate_rule(rule, support, *, complete, budget=_MAX_REPRESENTATIVES):
    """Evaluate a formula on caller-qualified complete joint support.

    Each box is a product of scoped intervals, and the union preserves the
    dependencies represented by the supplied boxes. Missing support stays unknown.
    """
    return (_evaluate(rule, support, partial=False, exact=True, budget=budget)
            if complete else dict(_UNCONFIRMED))


def _ledger_support(claims, identities):
    qualified = defaultdict(dict)
    blocked = set()
    for claim in claims:
        if (claim["kind"] not in {"measurement", "revision"}
                or claim.get("evidence_kind") != "fact" or claim["subject"] not in identities
                or claim["field"] not in METRICS and claim["field"] not in _LEGACY_QUANTITIES):
            continue
        metadata = claim.get("metadata") or {}
        if any(metadata.get(field) for field in ("observed_at", "scope", "history", "population")):
            continue
        concept = claim["field"]
        identity = identities[claim["subject"]]
        if claim["status"] in {"CONFLICT", "INCOMPARABLE", "UNKNOWN"}:
            blocked.add((identity, concept))
        if claim["status"] == "PROVISIONAL" and claim["kind"] == "revision" and claim.get("prior_ids"):
            blocked.add((identity, concept))
        if claim["status"] not in _CONFIRMED:
            continue
        number = evidence_number(claim)
        bounds = (number, number) if number is not None else _typed_interval(claim)
        if bounds is not None:
            scope = _LEGACY_QUANTITIES.get(concept, (None, None, None))[2] or "current"
            if concept == "income":
                scope = _income_period(income_scope(claim))
            key = (identity, concept, claim["unit"], scope)
            qualified[key][claim["id"]] = bounds
    return {key: (tuple(observations), next(iter(observations.values())))
            for key, observations in qualified.items()
            if key[:2] not in blocked and len(set(observations.values())) == 1}


def evaluate_conditions(turns, claims, options):
    """Derive diagnostics from live ledger evidence and immutable source bindings."""
    options = tuple(options)
    identities = {option["label"]: option["id"] for option in options if option["status"] == "CONFIRMED"}
    support = _ledger_support(claims, identities)
    evaluations = []
    available = _MAX_REPRESENTATIVES
    current_ids = set(identities.values())
    available_ids = {option["id"] for option in options}
    rules = [(turn, rule) for turn in turns for rule in turn.get("condition_rules", ())]
    for turn, rule in rules[-_MAX_CONDITIONS:]:
        result = {**_UNCONFIRMED, "source_revision": turn.get("raw_turn", {}).get("revision"),
                  "guard_id": rule["guard_anchor"]["id"], "target_id": rule["target_anchor"]["id"],
                  "guard_source": rule["guard_anchor"]["source"], "target_source": rule["target_anchor"]["source"],
                  "polarity": rule["polarity"], "authority": "NONE",
                  "evidence_ids": [], "missing_evidence": []}
        evaluations.append(result)
        if "reason" in rule:
            result["reason"] = rule["reason"]
            continue
        keys = tuple(_thresholds(rule))
        if rule.get("scope") == "HYPOTHETICAL":
            result["reason"] = "HYPOTHETICAL_SUPPORT_REQUIRED"
            result["missing_evidence"] = [list(key) for key in keys]
            continue
        if any(key[0] not in current_ids for key in keys):
            result["reason"] = ("UNAVAILABLE_SUBJECT" if any(key[0] not in available_ids for key in keys)
                                else "UNCONFIRMED_SUBJECT")
            result["missing_evidence"] = [list(key) for key in keys if key[0] not in current_ids]
            continue
        box = {key: support[key][1] for key in keys if key in support}
        result["missing_evidence"] = [list(key) for key in keys if key not in box]
        result["evidence_ids"] = sorted({claim_id for key in box for claim_id in support[key][0]})
        # The ledger provides marginals. They suffice for universal proofs, but
        # multiple ranged quantities do not establish a complete joint support.
        exact = len(box) == len(keys) and sum(lo != hi for lo, hi in box.values()) <= 1
        result.update(_evaluate(rule, [box], partial=True, exact=exact, budget=available))
        available -= result["representatives"]
    return evaluations
