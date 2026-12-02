"""Backward evidence planning for supported decision goal candidates."""
from functools import lru_cache
from hashlib import sha256

from .contracts import canonical
from .decision_feasibility import GATE_ID
from .decision_method_goals import GOALS, method_goals
from .decision_v05 import v05_registry

TASKS = {
    "scope": ("USER_CONFIRM", "确认分析目标和当前可采取的行动。", ()),
    "reviewSources": ("RESEARCH_REVIEW", "复审登记方法所用来源的版本和适用边界。", ()),
    "confirmConstraints": ("USER_CONFIRM", "确认每条底线、口径和阈值，或明确确认没有底线。", ("scope",)),
    "measurements": (
        "QUALIFIED_EVIDENCE", "按方案核对底线指标的实际值或可信区间、来源、主体、单位和周期。",
        ("confirmConstraints",),
    ),
    "gateReceipt": (
        "INTERNAL_NATIVE_GATE", "在当前版本计算硬约束，并保留未知和不合格方案。", ("measurements",),
    ),
    "objectives": ("USER_CONFIRM", "确认要比较的维度、方向、单位和时间口径。", ("scope",)),
    "scores": (
        "QUALIFIED_EVIDENCE", "核对通过底线的方案在各维度的可比较观测值或区间。", ("gateReceipt", "objectives"),
    ),
    "pointScores": ("QUALIFIED_EVIDENCE", "核对同一尺度上有依据的点值得分。", ("scores",)),
    "scale": ("USER_CONFIRM", "确认跨目标共同效用标尺及其可比性。", ("objectives",)),
    "weights": ("USER_CONFIRM", "由使用者提供各目标权重及拟考察的取值。", ("scale",)),
    "scenarios": ("SCENARIO_DEFINITION_AND_EVIDENCE", "定义待比较情景，注明各情景的证据或假设。", ("scope",)),
    "regretBasis": ("USER_CONFIRM", "确认跨方案、跨情景的共同效用与后悔值口径。", ("scope",)),
    "utilities": (
        "QUALIFIED_EVIDENCE", "核对每个合格方案在每种情景下的同量纲效用点值或明确的情景假设。",
        ("gateReceipt", "scenarios", "regretBasis"),
    ),
    "intervalUtilities": (
        "QUALIFIED_EVIDENCE", "核对每个合格方案在各情景下可比较的效用点值或闭区间。",
        ("gateReceipt", "scenarios", "regretBasis"),
    ),
    "timing": (
        "QUALIFIED_EVIDENCE", "核对共同起点、截止和可执行窗口，以及实际换转成本和各情景的延迟损失。",
        ("scope", "reviewSources"),
    ),
}
REQUIREMENTS = {
    "c028_interval_feasibility@1.0.0": ("scope", "confirmConstraints", "measurements"),
    "pareto@1.0.0": ("scope", "confirmConstraints", "measurements", "gateReceipt", "objectives", "scores"),
    "weight_sensitivity@1.0.0": (
        "scope", "confirmConstraints", "measurements", "gateReceipt", "objectives", "scores",
        "pointScores", "scale", "weights",
    ),
    "C029@1.0.0": (
        "scope", "confirmConstraints", "measurements", "gateReceipt", "scenarios", "regretBasis", "utilities",
    ),
    "C030@1.0.0": (
        "scope", "confirmConstraints", "measurements", "gateReceipt", "scenarios", "regretBasis", "intervalUtilities",
    ),
    "timing_actions@1.0.0": (
        "reviewSources", "scope", "confirmConstraints", "measurements", "gateReceipt", "scenarios",
        "regretBasis", "utilities", "timing",
    ),
}


@lru_cache(maxsize=1)
def _methods():
    return {method.key: method for method in v05_registry().methods()}


def _task(task_id):
    category, description, dependencies = TASKS[task_id]
    result = {"id": task_id, "category": category, "description": description, "after": list(dependencies)}
    if task_id == "measurements":
        result["condition"] = "仅在存在已确认底线时需要测量。"
    return result


def _digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def _gate_arguments(state, outcome):
    constraints = {item.id: _digest(item.model_dump(mode="json")) for item in state.constraints}
    options = {option.id: option.measurements for option in state.options}
    checks = []
    for option in outcome["feasibility"]:
        option_id = option["option_id"]
        for check in option["checks"]:
            constraint_id = check["constraint_id"]
            measurement = options[option_id].get(constraint_id)
            checks.append({"option_id": option_id, "constraint_id": constraint_id,
                           "constraint_sha256": constraints[constraint_id],
                           "measurement_sha256": _digest(measurement.model_dump(mode="json")) if measurement else None,
                           "status": check["status"]})
    return checks


def calculation_evidence(state, analysis, registry, index, *, contexts=None):
    """Describe the code paths and source versions of the actual calculation."""
    methods = []
    for outcome in analysis["methods"]:
        if outcome["status"] != "EXECUTED":
            continue
        model = registry.get(outcome["model_id"], outcome["version"])
        source_status, sources = index.method_sources(model)
        receipt = {"method": model.key, "source_baseline": model.source_baseline, "scope": model.candidate_scope,
                   "source_status": source_status, "sources": sources,
                   "result_sha256": _digest(outcome["result"]), "authority": "NONE"}
        if contexts and (context := contexts.get(model.key)) is not None:
            receipt["arguments"] = context
            receipt["arguments_sha256"] = _digest({"method": model.key, **context})
        if model.model_id == GATE_ID:
            receipt["checks"] = _gate_arguments(state, outcome["result"])
        methods.append(receipt)
    return {"version": "1.1.0" if contexts else "1.0.0", "input_sha256": analysis["input_hash"], "state_revision": state.revision,
            "methods": methods, "authority": "NONE"}


def discover(goal, index, *, limit, semantic=None):
    search = index.search(goal, limit=limit)
    requested = method_goals(goal, semantic)
    bound_support = []
    if semantic:
        for item in semantic.get("obligations", ()):
            if (item["hard"] and item["status"] == "PROVISIONAL" and item["operator"]
                    and not any(item.get(key) for key in ("subject", "reference", "condition", "attribution"))):
                bound_support.append({"id": item["id"], "source": item["source"]})
    gate_key = GOALS["判断方案是否违反底线"]
    if bound_support:
        requested.setdefault(gate_key, None)
    methods = []
    registry = _methods()
    for key, discovery in requested.items():
        method = registry.get(key)
        if method is None:
            methods.append({"method": key, "status": "NATIVE_UNAVAILABLE", "authority": "NONE"})
            continue
        source_status, sources = index.method_sources(method)
        review = source_status == "REVIEW_REQUIRED"
        requirements = list(REQUIREMENTS[key])
        if review and "reviewSources" not in requirements:
            requirements.insert(0, "reviewSources")
        methods.append({
            "method": key, "title": method.title, "registry": method.describe(),
            **({"discovery": discovery} if discovery else {}),
            **({"discovery_basis": bound_support[:12]} if key == gate_key and bound_support else {}),
            "status": "REVIEW_REQUIRED" if review else "NEEDS_SCOPE",
            "source_status": source_status, "sources": sources,
            "reference_cards": index.method_references(sources) if search["status"] != "UNAVAILABLE" else [],
            "frontier": [_task("reviewSources" if review else "scope")],
            "requirements": [_task(task) for task in requirements], "authority": "NONE",
        })
    return {
        "status": "CANDIDATE" if methods else "NO_SUPPORTED_EXPLICIT_GOAL",
        "coverage": "COMPOSITIONAL_GOALS_AND_GROUNDED_BOUNDS" if semantic is not None else "COMPOSITIONAL_GOALS",
        "authority": "NONE", "methods": methods, "search": search,
    }
