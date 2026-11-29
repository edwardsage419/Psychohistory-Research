"""Compile explicitly stated day windows, tasks and cash scope for a read-back."""
from decimal import Decimal
from hashlib import sha256
import re

from .decision_joint_schedule import MAX_GOALS, MAX_HORIZON, MAX_MODES_PER_TASK, MAX_TASKS
from .decision_language import _lexical_candidates, _parts, _qualified_number
from .decision_quantities import quantity_expression

_NUM = r"[0-9零〇一二两兩三四五六七八九十]{1,3}"
_NAME = r"[\w· -]{1,32}?"
_HEAD = re.compile(rf"(?:接下来|未来|往后)(?P<days>{_NUM})天(?:可以|可供|用于|用来)?(?:安排|排程)")
_FIXED = re.compile(rf"第(?P<day>{_NUM})天(?:已占用|已有安排|已有预约)")
_TASK = re.compile(
    rf"(?P<name>{_NAME})(?P<alternate>也)?(?:可以|可)?在第(?P<start>{_NUM})(?:到|至)第?(?P<end>{_NUM})天安排"
    rf"[，,](?:耗时|需要|用时)(?P<duration>{_NUM})天[，,](?:花费|费用|需付)(?P<cost>[^，,]{{1,28}})"
    r"(?:[，,](?:需要|必须)?先完成(?P<prior>[^，,]{1,100}))?"
)
_GOALS = re.compile(r"(?:必须完成|目标是完成|要求完成)(?P<names>.{1,100})")
_OTHER = re.compile(r"(?:另有|还有)未入账承诺支出(?P<cost>.{1,28})")
_NO_OTHER = {"没有其他未入账承诺支出", "没有另计的未入账承诺支出"}


def _integer(value):
    normalized = _qualified_number(value)
    return int(normalized) if normalized is not None and normalized.isdecimal() else 0


def _cash_minor(source):
    digest = sha256(source.encode()).hexdigest()
    expression = quantity_expression(source, 0, _lexical_candidates(source, digest, compose=True), digest)
    if (expression and expression["anchor"]["source"] == source and expression["unit"] == "CNY"
            and expression["kind"] == "scalar" and expression["period"] is None):
        value = Decimal(expression["lower"]).scaleb(2)
        if 0 <= value <= 10**12 and value == value.to_integral_value():
            return int(value)
    raise ValueError("请用精确到分的人民币金额写明任务费用和未入账承诺。")


def _names(text):
    values = [value.strip() for value in re.split("和|与|、", text)]
    if not all(values) or len(values) != len(set(values)):
        raise ValueError("请为任务、目标及前置任务使用唯一名称。")
    return values


def compile_schedule(text):
    """Return an inspectable schedule request with exact source spans."""
    horizon = None
    committed_minor = None
    fixed = set()
    goals = []
    tasks = {}
    anchors = []
    for sentence, start in _parts(text, "。；;！？!?\n"):
        if text[start + len(sentence):].lstrip().startswith(("？", "?")):
            raise ValueError("请先将排程中的疑问核对为明确条件。")
        if match := _HEAD.fullmatch(sentence):
            if horizon is not None:
                raise ValueError("请核对唯一的排程天数。")
            horizon = _integer(match["days"])
            role = "horizon"
        elif match := _FIXED.fullmatch(sentence):
            fixed.add(_integer(match["day"]) - 1)
            role = "fixed"
        elif match := _TASK.fullmatch(sentence):
            name = match["name"].strip()
            if not name or bool(match["alternate"]) != (name in tasks):
                raise ValueError("同名任务的替代方式请用“也可以”明确引出。")
            task = tasks.setdefault(name, {"id": f"task_{len(tasks) + 1}", "modes": [], "predecessors": []})
            prior = _names(match["prior"]) if match["prior"] else []
            if task["modes"] and task["predecessors"] != prior:
                raise ValueError("同一任务的不同方式应沿用相同前置任务。")
            task["predecessors"] = prior
            task["modes"].append({"id": f"mode_{len(task['modes']) + 1}", "release": _integer(match["start"]) - 1,
                "deadline": _integer(match["end"]), "duration": _integer(match["duration"]),
                "cost": _cash_minor(match["cost"])})
            role = task["id"]
        elif match := _GOALS.fullmatch(sentence):
            if goals:
                raise ValueError("请一次列出所有必须完成的目标任务。")
            goals = _names(match["names"])
            role = "goals"
        elif (match := _OTHER.fullmatch(sentence)) or sentence in _NO_OTHER:
            if committed_minor is not None:
                raise ValueError("请一次核对未入账承诺支出的总额。")
            committed_minor = _cash_minor(match["cost"]) if match else 0
            role = "commitments"
        else:
            raise ValueError(f"排程尚无法解释「{sentence[:80]}」。")
        anchors.append({"role": role, "source": sentence, "start": start, "end": start + len(sentence)})

    if (horizon is None or not 1 <= horizon <= MAX_HORIZON or not 1 <= len(tasks) <= MAX_TASKS
            or not 1 <= len(goals) <= MAX_GOALS or committed_minor is None):
        raise ValueError("请补充排程天数、任务、必须完成的目标和未入账承诺。")
    if any(not 0 <= day < horizon for day in fixed) or not set(goals) <= tasks.keys():
        raise ValueError("请核对已占用的天数和目标任务名称。")
    goal_bits = {name: 1 << i for i, name in enumerate(goals)}
    labels = {task["id"]: name for name, task in tasks.items()}
    for name, task in tasks.items():
        if not set(task["predecessors"]) <= tasks.keys() or len(task["modes"]) > MAX_MODES_PER_TASK:
            raise ValueError("请核对前置任务名称和替代方式。")
        task["predecessors"] = [tasks[prior]["id"] for prior in task["predecessors"]]
        for mode in task["modes"]:
            if not 0 <= mode["release"] < mode["deadline"] <= horizon or not 1 <= mode["duration"] <= horizon:
                raise ValueError("请核对任务日期和连续耗时。")
            mode["goals"] = goal_bits.get(name, 0)
    request = {"horizon": horizon, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": committed_minor,
               "required_goals": (1 << len(goals)) - 1, "fixed_slots": sorted(fixed), "tasks": list(tasks.values())}
    return request, anchors, labels
