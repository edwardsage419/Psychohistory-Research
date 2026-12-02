"""Project confirmed, co-scoped time commitments from the conversation ledger."""

from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import re
from unicodedata import normalize

from .decision_feasibility import GATE_ID, check_constraint
from .decision_language import _lexical_candidates, _parts
from .decision_quantities import quantity_edges, quantity_expression
from .decision_resources import JointResourceInput, ResourceState, evaluate_joint_resources
from .decision_semantics import reported_complement_spans
from .decision_state import Constraint, Quantity


VERSION = "1.0.0"
CAPACITY = "resource_time_capacity:"
DEMAND = "resource_time_demand:"
JOIN = "resource_time_joint:"
UNIT = "minute"
_WEEK = r"每(?:一)?周|每(?:个)?星期|每(?:个)?礼拜"
_PERIOD = rf"{_WEEK}|[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}"
_LABEL = r"[\w·-]{1,32}"
_VERB = r"需要|占用|耗费|要用|用掉|要|用|占"
_CAPACITY = re.compile(
    rf"(?:我|本人)?\s*(?:在)?(?P<period>{_PERIOD})\s*(?:可用时间|可支配时间|时间预算|时间上限)"
    r"\s*(?:是|为|有|最多|不超过)?[：:]?\s*(?P<amount>.+)"
)
_CAPACITY_AMOUNT_FIRST = re.compile(
    rf"(?:我|本人)?\s*(?:在)?(?P<period>{_PERIOD})\s*(?:最多|总共)?(?:有|可用|可支配|能腾出|能拿出)"
    r"\s*(?P<amount>.+?)(?:的)?(?:可用时间|可支配时间|空闲时间)?"
)
_DEMAND = re.compile(
    rf"(?P<label>{_LABEL}?)(?:在)?\s*(?P<period>{_PERIOD})\s*(?:{_VERB})\s*"
    r"(?P<amount>.+?)(?P<segments>可分段|可拆分)?"
)
_RESERVE = re.compile(
    rf"(?P<period>{_PERIOD})\s*(?:给|为)(?P<label>{_LABEL}?)(?:预留|保留|留出|留)"
    r"\s*(?P<amount>.+?)(?P<segments>可分段|可拆分)?"
)
_REVISION = re.compile(
    rf"(?P<label>{_LABEL}?)(?:的)?(?:在)?\s*(?P<period>{_PERIOD})?(?:的)?\s*"
    r"(?:占用时间|用时|占用|所需时间|时长)(?:改为|改成|更正为|调整为)"
    r"\s*(?P<amount>.+?)(?P<segments>可分段|可拆分)?"
)
_JOIN_AFTER = re.compile(rf"(?:(?P<period>{_PERIOD})\s*)?(?P<plans>.+?)(?:一起|同时)(?:安排|做|进行|开展|执行)(?:是否可行|能行吗|可以吗)?")
_JOIN_BEFORE = re.compile(rf"(?:(?P<period>{_PERIOD})\s*)?(?:我想|能否|能不能|可以)?(?:一起|同时)(?:安排|做|进行|开展|执行)(?P<plans>.+?)")
_CONJUNCTION = re.compile(r"\s*(?:、|以及|和|与|及)\s*")
_INACTIVE = {"WITHDRAWN", "SUPERSEDED", "DISMISSED"}
_QUALIFIED = {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}
_WORK_FIELDS = {"hours", "hours_min", "hours_max"}


def _period(text):
    if text is None:
        return None
    return "week" if re.fullmatch(_WEEK, text) else date.fromisoformat(text).isoformat()


def _candidate(clause):
    # Require the entire clause to fit one role and leave qualifiers explicit.
    for field, pattern in (
        (CAPACITY, _CAPACITY), (CAPACITY, _CAPACITY_AMOUNT_FIRST),
        (DEMAND, _DEMAND), (DEMAND, _RESERVE), (DEMAND, _REVISION),
        (JOIN, _JOIN_AFTER), (JOIN, _JOIN_BEFORE),
    ):
        if match := pattern.fullmatch(clause):
            return field, match, pattern is _REVISION
    return None


def resource_edit_identity(source):
    """Recognize a demand target independently of the proposed amount."""
    match = _REVISION.fullmatch(source)
    if not match:
        return None
    try:
        period = _period(match["period"])
    except ValueError:
        period = None
    return normalize("NFC", match["label"]), period


def _scope_label(period):
    return "每周" if period == "week" else period


def _available_periods(claims, field, subject=None):
    return {item["field"].removeprefix(field) for item in claims
            if item["field"].startswith(field) and item["status"] not in _INACTIVE
            and (subject is None or item["subject"] == subject)}


def _named_plans(text):
    labels = [normalize("NFC", label.strip()) for label in _CONJUNCTION.split(text.strip())]
    if 2 <= len(labels) <= 8 and len(labels) == len(set(labels)) and all(
        re.fullmatch(_LABEL, label) and "或" not in label for label in labels
    ):
        return sorted(labels)
    return None


def _portfolio_period(plans, claims):
    capacity = _available_periods(claims, CAPACITY, "")
    demands = [_available_periods(claims, DEMAND, label) for label in plans]
    common = set.intersection(capacity, *demands)
    candidates = common or set.union(capacity, *demands)
    return next(iter(candidates)) if len(candidates) == 1 else None


def _draft(text, source, offset, candidate, metadata, prior_claims, quantities, digest):
    field, match, revision = candidate
    try:
        period = _period(match["period"])
    except ValueError:
        return None

    role = "revision" if revision else "resource_time"
    subject = normalize("NFC", match.groupdict().get("label", ""))
    scope = None
    if field == JOIN:
        labels = _named_plans(match["plans"])
        if not labels:
            return None
        period = period or _portfolio_period(labels, prior_claims)
        value = json.dumps(labels, ensure_ascii=False, separators=(",", ":"))
        # A join is a scoped query. Its key groups an exact portfolio and period.
        field += sha256(f"{period}:{value}".encode()).hexdigest()[:24]
        scope = period
        unit = "coexecution"
    else:
        if revision and period is None:
            periods = _available_periods(prior_claims, field, subject)
            if len(periods) == 1:
                period = periods.pop()
        if period is None:
            return None
        start, end = (offset + pos for pos in match.span("amount"))
        tokens = [token for token in quantities if token["kind"] == "quantity" and
                  start <= quantity_edges(token)[0] and quantity_edges(token)[1] <= end]
        expression = quantity_expression(text[start:end], start, tokens, digest)
        if not expression or expression["anchor"]["span"] != {"start": start, "end": end}:
            return None
        limit = 7 * 1440 if period == "week" else 1440
        lower, upper = expression["lower"], expression["upper"]
        if expression["unit"] != UNIT or not 0 <= Decimal(lower) <= Decimal(upper) <= limit:
            return None
        value = lower if lower == upper else f"{lower}..{upper}"
        field += period
        if field.startswith(CAPACITY):
            scope = "ceiling" if re.search(r"上限|预算|最多|不超过", source) else None
        elif match.groupdict().get("segments"):
            scope = "splittable"
        elif revision:
            prior_scopes = {(item.get("metadata") or {}).get("scope") for item in prior_claims
                            if item["field"] == field and item["subject"] == subject and item["status"] in _QUALIFIED}
            if len(prior_scopes) == 1:
                scope = prior_scopes.pop()
        unit = UNIT

    return {"field": field, "subject": subject, "value": value, "unit": unit, "source": source,
            "kind": "fact", "role": role, "metadata": {**metadata, "scope": scope}}


def draft_resource_claims(text, *, metadata, prior_claims=(), semantic=None):
    """Read grounded declarations and an explicit simultaneous request only."""
    drafts = []
    quantities = digest = None
    reported = reported_complement_spans(semantic or {})
    inquiry_spans = {(frame["span"]["start"], frame["span"]["end"])
                     for frame in (semantic or {}).get("frames", ()) if frame.get("inquiry_modal")}
    for sentence, sentence_start in _parts(text, "。；;!?！？\n"):
        parts = []
        for source, pos in _parts(sentence, ",，"):
            candidate = _candidate(source)
            start = sentence_start + pos
            if any(first < start + len(source) and start < end for first, end in reported):
                continue
            if (start, start + len(source)) in inquiry_spans and (not candidate or candidate[0] != JOIN):
                continue
            parts.append((source, pos, candidate))
        if not parts or any(candidate is None or len(source) > 400 for source, _, candidate in parts):
            continue
        query = text[sentence_start + len(sentence):].lstrip().startswith(("？", "?"))
        if query and any(candidate[0] != JOIN for _, _, candidate in parts):
            continue
        if quantities is None:
            digest = sha256(text.encode()).hexdigest()
            quantities = semantic["candidates"] if semantic is not None else _lexical_candidates(text, digest, compose=True)
        related = [*prior_claims, *({**row, "status": "PROVISIONAL"} for row in drafts)]
        rows = []
        for source, pos, candidate in parts:
            draft = _draft(text, source, sentence_start + pos, candidate, metadata, related, quantities, digest)
            if draft is None:
                break
            rows.append(draft)
            related.append({**draft, "status": "PROVISIONAL"})
        if len(rows) == len(parts):
            drafts.extend(rows)
    return drafts


def detach_resource_claims(raw, semantic, drafts):
    """Remove a legacy work-hours interpretation of the exact resource quantity."""
    resource_quantities = {
        (claim["source"], Decimal(claim["value"])) for claim in drafts
        if claim["field"].startswith((CAPACITY, DEMAND)) and claim["field"].endswith(":week")
        and ".." not in claim["value"]
    }
    if not resource_quantities:
        return raw

    def misclassified(claim):
        if claim["field"] not in _WORK_FIELDS or claim.get("unit") != "hours/week":
            return False
        try:
            return (claim["source"], 60 * Decimal(claim["value"])) in resource_quantities
        except InvalidOperation:
            return False

    for key in ("obligations", "unknowns"):
        if key in semantic:
            semantic[key] = [item for item in semantic[key] if not item["matches"] or
                             not all(map(misclassified, item["matches"]))]
    if "claim_candidates" in semantic:
        semantic["claim_candidates"] = [item for item in semantic["claim_candidates"] if not misclassified(item)]
    return [item for item in raw if not misclassified(item)]


def _bounds(claim):
    lower, _, upper = claim["value"].partition("..")
    return Decimal(lower), Decimal(upper or lower)


def _details(claim):
    return {"id": claim["id"], "source": claim["source"], "source_revision": claim.get("source_revision")}


def _check_window(rows, period, plans, join, today):
    result = {"plans": plans, "window": period, "dependencies": [_details(join)]}
    if period != "week" and date.fromisoformat(period) < today:
        return {**result, "status": "UNKNOWN", "reason": "PAST_WINDOW", "question": "这一天已经过去。要核对哪一天的安排？"}
    cap = rows.get((CAPACITY + period, ""), ())
    demand = {label: rows.get((DEMAND + period, label), ()) for label in plans}
    if not cap or any(not matches for matches in demand.values()):
        missing = [label for label in plans if not demand[label]]
        question = (f"{_scope_label(period)}能拿出多少时间给这些安排？" if not cap else
                    f"「{missing[0]}」{_scope_label(period)}会占用多少时间？")
        return {**result, "status": "UNKNOWN", "missing_plans": missing, "question": question}
    all_claims = [*cap, *(item for matches in demand.values() for item in matches)]
    result["dependencies"].extend(map(_details, all_claims))
    if any(claim["status"] not in _QUALIFIED for claim in all_claims):
        return {**result, "status": "UNKNOWN", "question": "这组时间依据有更改或冲突，能核对各项时间吗？"}

    capacity = _bounds(cap[-1])
    ceiling = (cap[-1].get("metadata") or {}).get("scope") == "ceiling"
    if ceiling:
        capacity = Decimal(0), capacity[1]
    commitments = {label: _bounds(matches[-1]) for label, matches in demand.items()}
    total_low = sum(limits[0] for limits in commitments.values())
    total_high = sum(limits[1] for limits in commitments.values())
    margin = [capacity[0] - total_high, capacity[1] - total_low]
    measurement = Quantity(lower=margin[0], upper=margin[1], unit=UNIT, kind="fact",
                           source="已核对的共用时间与各项占用", horizon=period)
    limit = Constraint(id="joint-time", label="合计时间余额", unit=UNIT, operator=">=", threshold=0,
                       source=cap[-1]["source"], horizon=period)
    tested, _ = check_constraint(limit, measurement, "")
    status = {"CERTAIN_PASS": "FITS_TIME_BUDGET", "CERTAIN_FAIL": "INFEASIBLE",
              "POSSIBLE": "POSSIBLE", "UNKNOWN": "UNKNOWN"}[tested]
    calculation = {"method": GATE_ID + "@1.0.0", "interval_test": tested,
                   "interval_scope": "OUTER_BOUNDS_NO_DEPENDENCE_ASSUMPTION"}
    result.update(status=status, margin_minutes=[format(value, "f") for value in margin],
                  calculation=calculation, question=None)

    if period == "week" or ceiling or any(lo != hi or lo != int(lo) for lo, hi in (capacity, *commitments.values())):
        return result
    native = _day_schedule(period, cap[-1], {label: matches[-1] for label, matches in demand.items()}, today)
    result["status"] = native["status"]
    calculation["native"] = native
    if native["time"].get("reason") == "TASK_DIVISIBILITY_UNSUPPORTED":
        result["question"] = "这些事项中的时间可以分段安排吗？"
    return result


def _day_schedule(period, cap, demands, today):
    options = []
    for label, claim in demands.items():
        plan_id = "p-" + sha256(label.encode()).hexdigest()[:20]
        options.append({"option_id": plan_id, "tasks": [{
            "id": plan_id, "label": label, "source": claim["source"], "total_minutes": int(Decimal(claim["value"])),
            "completed_minutes": 0, "release": period, "deadline": period,
            "mode": (claim.get("metadata") or {}).get("scope") or "unknown",
        }]})
    state = ResourceState(as_of=today, capacity=[{"date": period, "minutes": int(Decimal(cap["value"]))}], options=options)
    request = JointResourceInput(confirmed=True, option_ids=[item["option_id"] for item in options])
    return evaluate_joint_resources(state, request, current_date=today)


def evaluate_resource_language(claims, *, as_of, context_confirmed=True):
    """Recompute the requested coexecution scopes from current ledger evidence."""
    rows = {}
    joins = {}
    for item in claims:
        field = item["field"]
        if item["status"] in _INACTIVE:
            continue
        if field.startswith((CAPACITY, DEMAND)):
            rows.setdefault((field, item["subject"]), []).append(item)
        elif field.startswith(JOIN):
            joins.setdefault(field, []).append(item)
    if not rows and not joins:
        return None
    results = []
    clarified = {}
    for matching_joins in joins.values():
        join = matching_joins[-1]
        if (join.get("metadata") or {}).get("scope") and all(
            item["status"] in _QUALIFIED for item in matching_joins
        ):
            clarified[join["value"]] = max(clarified.get(join["value"], 0), join.get("source_revision") or 0)
    for matching_joins in joins.values():
        join = matching_joins[-1]
        plans = json.loads(join["value"])
        period = (join.get("metadata") or {}).get("scope")
        if period is None and clarified.get(join["value"], 0) > (join.get("source_revision") or 0):
            continue
        if any(item["status"] not in _QUALIFIED for item in matching_joins):
            results.append({"plans": plans, "window": period, "status": "UNKNOWN",
                            "dependencies": [_details(join)], "question": "请核对这几项是否要放在同一时段一起安排。"})
            continue
        if not context_confirmed:
            results.append({"plans": plans, "window": period, "status": "UNKNOWN",
                            "dependencies": [_details(join)], "question": "本轮更新后，这组安排的共同时间和范围还能沿用吗？"})
            continue
        if period is None:
            results.append({"plans": plans, "window": None, "status": "UNKNOWN",
                            "dependencies": [_details(join)], "question": "这些事项共用的是哪一日或每周的时间？"})
        else:
            results.append(_check_window(rows, period, plans, join, as_of))
    return {"version": VERSION, "authority": "NONE", "scope": "SHARED_TIME_ONLY", "results": results}
