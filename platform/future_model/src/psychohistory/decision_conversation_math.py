"""Translate confirmed conversational facts to the existing v0.5 math contract."""
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
from unicodedata import normalize

from pydantic import TypeAdapter, ValidationError

from .decision_cognition import EXACT_DURATION_METRICS, METRICS, exact_duration_field, same_metric_unit
from .decision_feasibility import GATE_ID, METHOD as FEASIBILITY_METHOD, check_constraint, inconsistent_measurements, metric_key
from .decision_language import interpret, is_projectable_quantity, quantity_scope_issue
from .decision_semantics import bound_operator, income_basis, monetary_scope, native_numeric_bound
from .decision_state import Number
from .decision_v05 import DecisionStateV05

BOUNDS = {
    "cost_max": ("cost", "费用", "元", "<="),
    "cost_min": ("cost", "费用", "元", ">="),
    "income_min": ("income", "收入", "元/月", ">="),
    "income_max": ("income", "收入", "元/月", "<="),
    "hours_max": ("hours", "每周工时", "小时/周", "<="),
    "hours_min": ("hours", "每周工时", "小时/周", ">="),
    "onsite_max": ("onsite", "每周到岗", "天/周", "<="),
    "onsite_min": ("onsite", "每周到岗", "天/周", ">="),
    "move_allowed": ("move_required", "搬家要求", "逻辑值", "<="),
    "rent_parking_max": ("rent_parking", "房租和停车费合计", "元/月", "<="),
    "night_shift_max": ("night_shift_required", "当前实际排班含夜班", "是否包含", "<="),
}
MEASURES = {
    "cost": ("费用", "元", "min", "yuan"),
    "income": ("收入", "元/月", "max", "yuan/month"),
    "hours": ("每周工时", "小时/周", "min", "hours/week"),
    "onsite": ("每周到岗", "天/周", "min", "days/week"),
    "move_required": ("搬家要求", "逻辑值", "min", ""),
}
TYPED = {"rent_monthly": "yuan/month", "parking_monthly": "yuan/month", "rent_parking": "yuan/month",
         "night_shift_required": "presence"}
for field, (label, unit, display_unit, _) in METRICS.items():
    TYPED[field] = unit
    BOUNDS[field + "_max"] = (field, label, display_unit, "<=")
    BOUNDS[field + "_min"] = (field, label, display_unit, ">=")
JOINT_FORMULA_VERSION = "cny-monthly-rent-parking/1"
NIGHT_HORIZON = "当前实际排班"
_STATE_NUMBER = TypeAdapter(Number)
_ELAPSED_UNITS = {
    **{name: "秒" for name in ("秒", "秒钟", "s", "sec", "second", "seconds")},
    **{name: "分钟" for name in ("分钟", "min", "minute", "minutes")},
}
JOINT_HORIZON = "每月"


def income_scope(item):
    binding = (item.get("metadata") or {}).get("revision_binding") or {}
    basis = income_basis(item["source"])
    return binding["income_basis"] or "" if binding and basis == "" else basis


def evidence_number(item):
    if item["field"] in {"move_allowed", "move_required"}:
        return {"yes": Decimal(1), "no": Decimal(0)}.get(item["value"])
    field = BOUNDS.get(item["field"], (item["field"],))[0]
    if item["field"] == "move_if_onsite_max":
        field = "onsite"
    expected = TYPED.get(field) or MEASURES.get(field, (None,))[-1]
    if expected is None or not same_metric_unit(field, item["unit"], expected):
        return None
    if field in {"rent_monthly", "parking_monthly", "rent_parking", "income", "cost"}:
        metadata = item.get("metadata") or {}
        monthly = field in {"rent_monthly", "parking_monthly", "rent_parking"}
        scope_issue = monetary_scope(item["source"], monthly=monthly)
        if (scope_issue == "VERIFY_CURRENCY" and field == "rent_parking"
                and (binding := metadata.get("numeric_qualification"))):
            unit_source = binding["qualification"]["anchor"]["source"]
            scope_issue = monetary_scope(f"{item['source']} {unit_source}", monthly=monthly)
        contextual_currency = (scope_issue == "VERIFY_CURRENCY" and metadata.get("revision_binding")
                               and field in {"income", "cost"})
        if scope_issue and not contextual_currency:
            return None
    if field == "night_shift_required" and item["field"] == field:
        return {"yes": Decimal(1), "no": Decimal(0)}.get(item["value"])
    if native_numeric_bound(item["field"]) and _operator(item) is None:
        return None
    if field == "income" and income_scope(item) is None:
        return None
    if field not in METRICS and quantity_scope_issue(item["source"], one_time=field == "cost"):
        return None
    try:
        number = Decimal(item["value"])
        if is_projectable_quantity(number) and (field != "accuracy" or number <= 1):
            return number
    except InvalidOperation:
        pass
    return None


def _typed_interval(item):
    spec = METRICS.get(item["field"])
    if not spec or not same_metric_unit(item["field"], item["unit"], spec[1]):
        return None
    parts = item["value"].split("..")
    if len(parts) != 2:
        return None
    try:
        low, high = map(Decimal, parts)
    except InvalidOperation:
        return None
    if (is_projectable_quantity(low) and is_projectable_quantity(high) and low <= high
            and (spec[1] != "ratio" or high <= 1)):
        return low, high
    return None


def _is_estimate(item):
    return item["kind"] == "estimate" or item.get("evidence_kind") == "estimate"


def measure(item, unit, number):
    low, high = (number, number) if isinstance(number, Decimal) else number
    return {"lower": low, "upper": high, "unit": unit,
            "kind": "estimate" if _is_estimate(item) else "fact", "source": item["source"]}


def sourced_key(item):
    return f"{item['field']}:{normalize('NFC', item['subject']).strip()}"


def _current_evidence(item, name):
    if not item or _is_estimate(item) or item["kind"] in {"conditional", "previous"}:
        return None
    number = evidence_number(item)
    if number is None:
        return None
    keys = ("field", "subject", "value", "unit", "source")
    for candidate in interpret(item["source"], known_options=[name])["claims"]:
        if all(item[key] == candidate[key] for key in keys) and candidate["kind"] in {"measurement", "revision"}:
            return number
    return None


def _joint_measurement(active, name, unit):
    rent = active.get(f"rent_monthly:{name}")
    parking = active.get(f"parking_monthly:{name}")
    rent_value = _current_evidence(rent, name)
    parking_value = _current_evidence(parking, name)
    if rent_value is None or parking_value is None:
        return None
    total = rent_value + parking_value
    source = f"{JOINT_FORMULA_VERSION} 房租 + 停车费；{rent['source']}；{parking['source']}"
    # The gate's source has a fixed length. Do not truncate a dependency.
    if len(source) > 400:
        return None
    return {"lower": total, "upper": total, "unit": unit, "kind": "fact",
            "source": source, "horizon": JOINT_HORIZON}


def _scope(item):
    metadata = item.get("metadata") or {}
    return (item["unit"], *(metadata.get(field) or "" for field in ("observed_at", "population", "scope")))


def _active_evidence(claims):
    active = {}
    for item in claims:
        key = sourced_key(item)
        prior = active.get(key)
        if prior and item["field"] in BOUNDS and _operator(prior) in {"<", ">"}:
            continue
        if (prior and _is_estimate(item) and not _is_estimate(prior)
                and prior["kind"] in {"fact", "measurement", "revision"}
                and _scope(prior) == _scope(item)
                and evidence_number(prior) is not None
                and evidence_number(prior) == evidence_number(item)):
            # Both entries survived the trusted ledger's scope and conflict validation.
            continue
        active[key] = item
    return active


def _operator(item):
    field = item["field"]
    if native_numeric_bound(field):
        return bound_operator(field, item["kind"], item["source"], item.get("operator"))
    return BOUNDS[field][-1]


def _on_seconds_axis(item, value):
    if item["unit"] == "second":
        return value
    with localcontext(prec=32):
        if isinstance(value, Decimal):
            return value * 60
        return tuple(endpoint * 60 for endpoint in value)


def _align_duration_constraints(constraints, options, deadline):
    """Align advanced and conversational bounds of the same elapsed metric and horizon."""
    def scope(item):
        return item["label"].strip(), item.get("horizon") or deadline

    def unit(item):
        return _ELAPSED_UNITS.get(item["unit"].strip().casefold())

    def on_axis(item, value, axis):
        if unit(item) == axis:
            return value
        return _STATE_NUMBER.validate_python(_on_seconds_axis(item, value))

    native_scopes = {scope(item) for key, item in constraints.items()
                     if key.startswith("talk-") and exact_duration_field(key.removeprefix("talk-"))}
    for metric_scope in native_scopes:
        group = [item for item in constraints.values() if scope(item) == metric_scope and unit(item)]
        axis = "秒" if any(unit(item) == "秒" for item in group) else "分钟"
        if all(item["unit"] == axis for item in group):
            continue
        try:
            thresholds = [on_axis(item, item["threshold"], axis) for item in group]
        except ValidationError:
            # The mathematical state schema cannot hold the common axis.
            # Retain the obligations and withhold the incompatible comparisons.
            for option in options:
                for item in group:
                    option["measurements"].pop(item["id"], None)
            continue
        for item, threshold in zip(group, thresholds, strict=True):
            for option in options:
                value = option["measurements"].get(item["id"])
                if value is None:
                    continue
                if unit(value) == unit(item):
                    try:
                        endpoints = {key: on_axis(item, value[key], axis)
                                     for key in ("lower", "upper") if value[key] is not None}
                    except ValidationError:
                        pass
                    else:
                        value.update(endpoints, unit=axis)
                        continue
                option["measurements"].pop(item["id"])
            item.update(threshold=threshold, unit=axis)


def build_state(base, options, claims, *, ready, overrides=None):
    """Only eligible ledger entries are supplied. Statements remain user-sourced."""
    present = [item for item in options if item["status"] == "CONFIRMED"]
    keys = {item["id"] for item in present}
    names = {normalize("NFC", item["label"]).strip(): item["id"] for item in present}
    active = _active_evidence(claims)
    initial = (overrides or base).model_dump(mode="python")
    initial.update(question=base.question, decision_id=base.decision_id, revision=base.revision,
                   understanding_receipt=base.understanding_receipt)
    raw_options = {item["id"]: item for item in initial["options"]}
    by_option = {
        opt["id"]: {"id": opt["id"], "label": opt["label"], "measurements": {}, "scores": {},
                    **raw_options.get(opt["id"], {})} for opt in present
    }
    for opt in present:
        by_option[opt["id"]]["label"] = opt["label"]
    constraints = {item["id"]: item for item in initial["constraints"]}
    objectives = {item["id"]: item for item in initial["objectives"]}
    # Conversation-defined keys are reserved from the advanced editor.
    constraints = {key: value for key, value in constraints.items() if not key.startswith("talk-")}
    objectives = {key: value for key, value in objectives.items() if not key.startswith("talk-")}
    for opt in by_option.values():
        for group in ("measurements", "scores"):
            opt[group] = {key: val for key, val in opt[group].items() if not key.startswith("talk-")}

    exception = active.get("move_if_onsite_max:")
    exception_limit = evidence_number(exception) if exception else None
    # All bounds and measurements for a metric must share a unit, including
    # when the feasibility engine checks whether its bounds contradict.
    seconds_axes = {BOUNDS.get(item["field"], (item["field"],))[0] for item in active.values()
                    if item["unit"] == "second" and not _is_estimate(item) and item["kind"] != "previous"}
    for field, (measurement, label, unit, operator) in BOUNDS.items():
        item = active.get(f"{field}:")
        if item is None or _is_estimate(item) or item["kind"] == "previous":
            continue
        number = evidence_number(item)
        if number is None or (field == "move_allowed" and number == 1):
            continue
        in_seconds = measurement in EXACT_DURATION_METRICS and measurement in seconds_axes
        if in_seconds:
            unit, number = "秒", _on_seconds_axis(item, number)
        key = f"talk-{field}"
        cutoff_source = item["source"]
        basis = income_scope(item) if measurement == "income" else ""
        if basis:
            label = f"{basis}月收入"
        if field == "move_allowed" and exception_limit is not None:
            label = "需要搬家且不符合到岗例外"
            cutoff_source = f"{cutoff_source}；{exception['source']}"
        operator = _operator(item)
        constraints[key] = {"id": key, "label": label, "unit": unit, "operator": operator,
                            "threshold": number, "source": cutoff_source[:400]}
        if field == "rent_parking_max":
            constraints[key]["horizon"] = JOINT_HORIZON
        elif field == "night_shift_max":
            constraints[key]["horizon"] = NIGHT_HORIZON
        for name, opt_id in names.items():
            if field == "rent_parking_max":
                if result := _joint_measurement(active, name, unit):
                    by_option[opt_id]["measurements"][key] = result
                continue
            value = active.get(f"{measurement}:{name}")
            if value and measurement == "income" and income_scope(value) != basis:
                continue
            measured = _current_evidence(value, name) if field == "night_shift_max" else (
                evidence_number(value) if value else None
            )
            if measured is None and value:
                measured = _typed_interval(value)
            if measured is None or _is_estimate(value):
                continue
            if in_seconds:
                measured = _on_seconds_axis(value, measured)
            result = measure(value, unit, measured)
            if field == "night_shift_max":
                result["horizon"] = NIGHT_HORIZON
            if field == "move_allowed" and exception_limit is not None and measured == 1:
                attendance = active.get(f"onsite:{name}")
                attendance_number = evidence_number(attendance) if attendance else None
                if attendance_number is None or _is_estimate(attendance):
                    continue
                result = measure(value, unit, Decimal(attendance_number > exception_limit))
                result["source"] = f"{value['source']}；{attendance['source']}；{exception['source']}"[:400]
            by_option[opt_id]["measurements"][key] = result

    income_scopes = {income_scope(item) for name in names
                     if (item := active.get(f"income:{name}")) and evidence_number(item) is not None}
    for field, (label, unit, direction, _) in MEASURES.items():
        if field == "move_required":
            continue
        if field == "income":
            if len(income_scopes) > 1:
                continue
            if basis := next(iter(income_scopes), None):
                label = f"{basis}月收入"
        key = f"talk-{field}"
        for name, opt_id in names.items():
            item = active.get(f"{field}:{name}")
            number = evidence_number(item) if item else None
            if number is not None:
                objectives[key] = {"id": key, "label": label, "unit": unit, "direction": direction}
                by_option[opt_id]["scores"][key] = measure(item, unit, number)
    goal = active.get("goal:")
    if not objectives and ready:
        label = goal["value"] if goal else "比较目前可行的选择"
        objectives["talk-goal"] = {"id": "talk-goal", "label": label[:400], "unit": "待确认", "direction": "max"}

    deadline = active.get("deadline:")
    initial["deadline"] = deadline["value"][:400] if deadline else initial["deadline"] or ("仅比较当前条件" if ready else None)
    _align_duration_constraints(constraints, by_option.values(), initial["deadline"])
    initial["intent"] = goal["value"][:400] if goal else initial["intent"]
    initial["options"] = list(by_option.values())
    initial["constraints"] = list(constraints.values())
    initial["objectives"] = list(objectives.values())
    initial["confirmed"] = ready
    initial["constraints_confirmed"] = ready
    for item in initial["scenarios"]:
        item["utilities"] = {key: v for key, v in item["utilities"].items() if key in keys}
    for field in ("weights", "shared_offsets"):
        initial[field] = {k: v for k, v in initial[field].items() if k in objectives}
    if initial["reference_option_id"] not in keys:
        initial["reference_option_id"] = None
    initial["intended_option_id"] = None
    initial["plan_note"] = None
    for opt in initial["options"]:
        opt["measurements"] = {k: v for k, v in opt["measurements"].items() if k in constraints}
        opt["scores"] = {k: v for k, v in opt["scores"].items() if k in objectives}
    evidence = [item for item in initial["evidence"] if not item["id"].startswith("talk-")][:12]
    for item in claims[-28:]:
        identifier = "talk-" + sha256(item["id"].encode()).hexdigest()[:22]
        kind = "estimate" if _is_estimate(item) else "fact"
        label = f"{item['subject']} {item['value']} {item['unit']}".strip()[:400]
        evidence.append({"id": identifier, "label": label, "kind": kind, "source": item["source"][:400],
                         "verification": "user_confirmed", "scope": "用户确认原文。外部情况待核实。"})
    initial["evidence"] = evidence
    if initial["information"]:
        initial["information"]["verification_source"] = None
    return DecisionStateV05.model_validate(initial)


def descriptive_analysis(state, *, context_confirmed: bool):
    """Publish isolated grounded calculations without feasibility or decision authority."""
    if not context_confirmed:
        return None

    checks = []
    for option in state.options:
        inconsistent = inconsistent_measurements(state, option)
        for constraint in state.constraints:
            measurement = option.measurements.get(constraint.id)
            if (not constraint.id.startswith("talk-") or measurement is None or measurement.kind != "fact"
                    or metric_key(constraint, state.deadline) in inconsistent):
                continue
            status, _ = check_constraint(constraint, measurement, state.deadline)
            if status != "CERTAIN_FAIL":
                continue
            checks.append({
                "option_id": option.id, "option_label": option.label, "constraint_id": constraint.id,
                "constraint_label": constraint.label, "status": "CONDITIONAL_VIOLATION",
                "method": GATE_ID, "method_version": FEASIBILITY_METHOD.version,
                "unit": constraint.unit, "horizon": constraint.horizon or state.deadline,
                "operator": constraint.operator, "threshold": format(constraint.threshold, "f"),
                "lower": format(measurement.lower, "f"), "upper": format(measurement.upper, "f"),
                "dependencies": [constraint.source, measurement.source],
            })

    differences = []
    if len(state.options) == 2:
        left, right = state.options
        for objective in state.objectives:
            if not objective.id.startswith("talk-"):
                continue
            a, b = left.scores.get(objective.id), right.scores.get(objective.id)
            if (not a or not b or a.lower is None or b.lower is None or a.lower != a.upper
                    or b.lower != b.upper or a.lower == b.lower or not a.source.strip() or not b.source.strip()
                    or a.unit != objective.unit or b.unit != objective.unit
                    or (a.horizon or state.deadline) != (b.horizon or state.deadline)
                    or a.kind != "fact" or b.kind != "fact"):
                continue
            high, low = (left, right) if a.lower > b.lower else (right, left)
            differences.append({
                "objective_id": objective.id, "label": objective.label,
                "higher_option_id": high.id, "higher_option_label": high.label,
                "lower_option_id": low.id, "lower_option_label": low.label,
                "amount": format(abs(a.lower - b.lower), "f"),
                "unit": objective.unit, "horizon": a.horizon or state.deadline,
                "dependencies": [a.source, b.source],
            })

    if not checks and not differences:
        return None
    return {"version": "1.0.0", "authority": "NONE", "status": "DESCRIPTIVE_ONLY",
            "checks": checks, "differences": differences}
