"""Synthetic development evaluation for the bounded joint scheduler.

From platform/future_model, run with PYTHONPATH=src and the project Python.
"""

import json
from dataclasses import replace
from itertools import product

from psychohistory.decision_joint_schedule import (
    ScheduleMode,
    ScheduleProblem,
    ScheduleTask,
    solve_joint_schedule,
)


def _oracle(problem):
    """Enumerate complete choices over all modes and calendar starts."""
    choices = [
        [None] + list(product(task.modes, range(problem.horizon)))
        for task in problem.tasks
    ]
    rows = []
    for selection in product(*choices):
        occupied = set(problem.fixed_slots)
        cost = covered = duration = 0
        for choice in selection:
            if choice is None:
                continue
            mode, start = choice
            end = start + mode.duration
            if not mode.release <= start < end <= mode.deadline:
                break
            slots = set(range(start, end))
            if occupied.intersection(slots):
                break
            occupied.update(slots)
            cost += mode.cost
            covered |= mode.goals
            duration += mode.duration
        else:
            rows.append((cost, covered, duration))
    return rows


def _check_witness(problem, witness):
    modes = {task.task_id: {mode.mode_id: mode for mode in task.modes} for task in problem.tasks}
    seen = set()
    slots = set(problem.fixed_slots)
    cost = goals = 0
    for item in witness.placements:
        mode = modes[item.task_id][item.mode_id]
        used = set(range(item.start, item.end))
        if (
            item.task_id in seen
            or not mode.release <= item.start < item.end <= mode.deadline
            or len(used) != mode.duration
            or slots.intersection(used)
        ):
            raise AssertionError((problem, witness))
        seen.add(item.task_id)
        slots.update(used)
        cost += mode.cost
        goals |= mode.goals
    if (
        witness.cost != cost
        or cost > problem.budget
        or witness.covered_goals != goals
        or goals & problem.required_goals != problem.required_goals
    ):
        raise AssertionError((problem, witness))


def evaluate():
    stats = dict(models=0, queries=0, feasible=0, witness_checks=0,
                 weak_false_passes=0, ignore_fixed_false_passes=0)
    windows = ((0, 2), (1, 3), (2, 5), (0, 5))
    for variants in product(range(len(windows)), repeat=3):
        tasks = tuple(
            ScheduleTask(str(i), (
                ScheduleMode("slow", *windows[variant], 2, i, 1 << i),
                ScheduleMode("fast", *windows[(variant + i) % len(windows)],
                             1, i + 2, (1 << i) | (1 << ((i + variant) % 3))),
            ))
            for i, variant in enumerate(variants)
        )
        no_fixed = _oracle(ScheduleProblem(5, 0, 0, tasks))
        for fixed in ((), (1,), (2,), (1, 3)):
            base = ScheduleProblem(5, 0, 0, tasks, fixed)
            exact = _oracle(base)
            stats["models"] += 1
            for goals in range(8):
                optimum = min((cost for cost, mask, _ in exact if mask & goals == goals), default=None)
                without_fixed = [(cost, duration) for cost, mask, duration in no_fixed if mask & goals == goals]
                for budget in range(9):
                    stats["queries"] += 1
                    problem = replace(base, budget=budget, required_goals=goals)
                    result = solve_joint_schedule(problem)
                    expected = optimum if optimum is not None and optimum <= budget else None
                    if (None if result is None else result.cost) != expected:
                        raise AssertionError((problem, result, expected))
                    if result is not None:
                        stats["feasible"] += 1
                        _check_witness(problem, result)
                        stats["witness_checks"] += 1
                    elif any(cost <= budget for cost, _ in without_fixed):
                        stats["ignore_fixed_false_passes"] += 1
                        if any(cost <= budget and duration <= 5 - len(fixed) for cost, duration in without_fixed):
                            stats["weak_false_passes"] += 1
    return stats


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
