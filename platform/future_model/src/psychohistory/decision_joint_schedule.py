"""Exact bounded scheduling on one discrete calendar.

Inputs are a qualified snapshot. Fixed slots are occupied and the budget is
already net of commitments. Each optional task may run in at most one mode,
in contiguous slots within its half-open window. Goal masks combine by OR.
The method extends the repository's joint-resource and window-occupancy
studies of 2026-11-29 and uses only the Python standard library.
"""

from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter

MAX_HORIZON = 12
MAX_TASKS = 12
MAX_MODES_PER_TASK = 4
MAX_GOALS = 6
_MAX_GOAL_MASK = (1 << MAX_GOALS) - 1


@dataclass(frozen=True)
class ScheduleMode:
    mode_id: str
    release: int
    deadline: int
    duration: int
    cost: int
    goals: int


@dataclass(frozen=True)
class ScheduleTask:
    task_id: str
    modes: tuple[ScheduleMode, ...]
    predecessors: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScheduleProblem:
    horizon: int
    budget: int
    required_goals: int
    tasks: tuple[ScheduleTask, ...]
    fixed_slots: tuple[int, ...] = ()


@dataclass(frozen=True)
class SchedulePlacement:
    task_id: str
    mode_id: str
    start: int
    end: int


@dataclass(frozen=True)
class ScheduleWitness:
    cost: int
    covered_goals: int
    placements: tuple[SchedulePlacement, ...]


def _validate_int(value: int, name: str, minimum: int, maximum: int | None = None) -> None:
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{name} must be an integer in the supported range")


def _validate_id(value: str, seen: set[str], name: str) -> None:
    if not isinstance(value, str) or not value.strip() or value in seen:
        raise ValueError(f"{name} must be a unique nonblank string")
    seen.add(value)


def _validate(problem: ScheduleProblem) -> int:
    _validate_int(problem.horizon, "horizon", 0, MAX_HORIZON)
    _validate_int(problem.budget, "budget", 0)
    _validate_int(problem.required_goals, "required_goals", 0, _MAX_GOAL_MASK)
    if not isinstance(problem.fixed_slots, tuple):
        raise ValueError("fixed_slots must be a tuple of occupied slots")
    occupied = 0
    for slot in problem.fixed_slots:
        _validate_int(slot, "fixed slot", 0, problem.horizon - 1)
        occupied |= 1 << slot

    if not isinstance(problem.tasks, tuple) or len(problem.tasks) > MAX_TASKS:
        raise ValueError(f"tasks must be a tuple of at most {MAX_TASKS} tasks")
    task_ids: set[str] = set()
    for task in problem.tasks:
        if not isinstance(task, ScheduleTask):
            raise ValueError("tasks must contain ScheduleTask values")
        _validate_id(task.task_id, task_ids, "task_id")
        if not isinstance(task.modes, tuple) or not 1 <= len(task.modes) <= MAX_MODES_PER_TASK:
            raise ValueError(f"modes must be a tuple of 1 to {MAX_MODES_PER_TASK} modes")
        mode_ids: set[str] = set()
        for mode in task.modes:
            if not isinstance(mode, ScheduleMode):
                raise ValueError("modes must contain ScheduleMode values")
            _validate_id(mode.mode_id, mode_ids, "mode_id")
            _validate_int(mode.release, "release", 0, problem.horizon)
            _validate_int(mode.deadline, "deadline", mode.release, problem.horizon)
            _validate_int(mode.duration, "duration", 1)
            _validate_int(mode.cost, "cost", 0)
            _validate_int(mode.goals, "goals", 0, _MAX_GOAL_MASK)
    return occupied


class ScheduleSearchLimit(Exception):
    """The exact search stopped before it could classify feasibility."""


def _ordered_tasks(tasks):
    by_id = {task.task_id: task for task in tasks}
    graph = {}
    for task in tasks:
        predecessors = task.predecessors
        if (not isinstance(predecessors, tuple) or any(not isinstance(key, str) for key in predecessors)
                or len(set(predecessors)) != len(predecessors) or not set(predecessors) <= by_id.keys()):
            raise ValueError("Unknown or duplicate schedule predecessor")
        graph[task.task_id] = predecessors
    if not any(graph.values()):
        return tasks
    try:
        return tuple(by_id[key] for key in TopologicalSorter(graph).static_order())
    except CycleError as error:
        raise ValueError("Schedule dependency cycle") from error


def solve_joint_schedule(problem: ScheduleProblem) -> ScheduleWitness | None:
    """Return a minimum-cost witness, or None for bounded infeasibility.

    Equal-cost ties use deterministic traversal. Occupancy, covered goals
    and the finish times of predecessors still needed determine every
    future continuation. A zero finish time marks a skipped predecessor.
    The cheapest prefix per state preserves the minimum feasible cost.
    """
    fixed = _validate(problem)
    tasks = _ordered_tasks(problem.tasks)
    last_consumer = {key: index for index, task in enumerate(tasks) for key in task.predecessors}
    positions = {key: index for index, key in enumerate(last_consumer)}
    required = problem.required_goals
    if not required:
        return ScheduleWitness(0, 0, ())

    rows = {(fixed, 0, (0,) * len(positions)): ScheduleWitness(0, 0, ())}
    work = 0
    for index, task in enumerate(tasks):
        requirements = tuple(positions[key] for key in task.predecessors)
        expired = {positions[key] for key in task.predecessors if last_consumer[key] == index}
        position = positions.get(task.task_id)
        options = []
        for mode in task.modes:
            for start in range(mode.release, mode.deadline - mode.duration + 1):
                mask = ((1 << mode.duration) - 1) << start
                if not (mask & fixed):
                    placement = SchedulePlacement(task.task_id, mode.mode_id, start, start + mode.duration)
                    options.append((mask, mode, placement))

        # Bound the extra predecessor search without classifying unfinished work.
        work += len(rows) * (1 + len(options))
        if positions and work > 2_000_000:
            raise ScheduleSearchLimit
        next_rows = rows.copy()  # Skipping the task.
        if expired:
            next_rows = {}
            for (occupied, goals, finishes), witness in rows.items():
                future = tuple(0 if i in expired else value for i, value in enumerate(finishes))
                key = (occupied, goals, future)
                if key not in next_rows or witness.cost < next_rows[key].cost:
                    next_rows[key] = witness
        for (occupied, goals, finishes), witness in rows.items():
            earliest = max((finishes[i] for i in requirements), default=0)
            if any(finishes[i] == 0 for i in requirements):
                continue
            future = list(finishes)
            for i in expired:
                future[i] = 0
            for mask, mode, placement in options:
                cost = witness.cost + mode.cost
                if occupied & mask or cost > problem.budget or placement.start < earliest:
                    continue
                covered = goals | mode.goals
                if position is not None:
                    future[position] = placement.end
                key = (occupied | mask, covered, tuple(future))
                previous = next_rows.get(key)
                if previous is None or cost < previous.cost:
                    next_rows[key] = ScheduleWitness(cost, covered, witness.placements + (placement,))
        rows = next_rows

    return min(
        (witness for witness in rows.values() if witness.covered_goals & required == required),
        key=lambda witness: witness.cost,
        default=None,
    )
