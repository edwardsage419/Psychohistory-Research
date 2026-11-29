"""Exact bounded scheduling on one discrete calendar.

Inputs are a qualified snapshot. Fixed slots are occupied and the budget is
already net of commitments. Each optional task may run in at most one mode,
in contiguous slots within its half-open window. Goal masks combine by OR.
The method extends the repository's joint-resource and window-occupancy
studies of 2026-11-29 and uses only the Python standard library.
"""

from dataclasses import dataclass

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


def solve_joint_schedule(problem: ScheduleProblem) -> ScheduleWitness | None:
    """Return a minimum-cost witness, or None for bounded infeasibility.

    Invalid or unsupported input raises ValueError. Equal-cost ties use
    deterministic traversal in input order. After each task, occupancy and
    covered goals determine every future continuation. Keeping only the
    cheapest prefix per state therefore preserves the minimum feasible cost.
    At most 2**(horizon + MAX_GOALS) states are retained per layer.
    """
    fixed = _validate(problem)
    required = problem.required_goals
    if not required:
        return ScheduleWitness(0, 0, ())

    rows = {(fixed, 0): ScheduleWitness(0, 0, ())}
    for task in problem.tasks:
        options = []
        for mode in task.modes:
            for start in range(mode.release, mode.deadline - mode.duration + 1):
                mask = ((1 << mode.duration) - 1) << start
                if not (mask & fixed):
                    placement = SchedulePlacement(task.task_id, mode.mode_id, start, start + mode.duration)
                    options.append((mask, mode, placement))

        next_rows = rows.copy()  # Skipping the task.
        for (occupied, goals), witness in rows.items():
            for mask, mode, placement in options:
                cost = witness.cost + mode.cost
                if occupied & mask or cost > problem.budget:
                    continue
                covered = goals | mode.goals
                key = (occupied | mask, covered)
                previous = next_rows.get(key)
                if previous is None or cost < previous.cost:
                    next_rows[key] = ScheduleWitness(cost, covered, witness.placements + (placement,))
        rows = next_rows

    return min(
        (witness for witness in rows.values() if witness.covered_goals & required == required),
        key=lambda witness: witness.cost,
        default=None,
    )
