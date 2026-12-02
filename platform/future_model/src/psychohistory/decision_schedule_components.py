"""Exact schedule component frontiers for a single local tracking scope."""

from collections import Counter
from dataclasses import replace

from .decision_joint_schedule import (
    ScheduleProblem, ScheduleSearchLimit, ScheduleWitness, _ordered_tasks, _validate, solve_joint_schedule,
)


COMPONENT_OPTIMIZER = "component_frontier@1.0.0"
NATIVE_OPTIMIZER = "joint_schedule@1.0.0"
_EMPTY = ScheduleWitness(0, 0, ())
_MAX_COMPONENT_TASKS = 6
_MAX_COMPONENT_GOALS = 3
_MAX_CACHED_COMPONENTS = 24


def _possible_slots(task):
    occupied = 0
    for mode in task.modes:
        for start in range(mode.release, mode.deadline - mode.duration + 1):
            occupied |= ((1 << mode.duration) - 1) << start
    return occupied


def _independent_components(tasks, supports):
    dependencies = {task.task_id: task.predecessors for task in tasks}
    groups = []
    for task in tasks:
        key = task.task_id
        touches = [group for group in groups if any(
            supports[key] & supports[prior] or prior in task.predecessors or key in dependencies[prior]
            for prior in group
        )]
        groups = [group for group in groups if group not in touches]
        groups.append(set.union({key}, *touches))
    return [tuple(task for task in tasks if task.task_id in group) for group in groups]


def _goals(tasks):
    result = 0
    for task in tasks:
        for mode in task.modes:
            result |= mode.goals
    return result


def _local_key(problem, tasks, supports):
    possible = 0
    for task in tasks:
        possible |= supports[task.task_id]
    fixed = tuple(sorted({slot for slot in problem.fixed_slots if possible & (1 << slot)}))
    cap = sum(max(mode.cost for mode in task.modes) for task in tasks)
    return ScheduleProblem(problem.horizon, cap, 0, tasks, fixed)


def _local_front(key, goals, stats):
    witnesses = {0: _EMPTY}
    needed = goals
    while needed:
        stats["local_optimizations"] += 1
        candidate = solve_joint_schedule(replace(key, required_goals=needed))
        if candidate is not None:
            prior = witnesses.get(candidate.covered_goals)
            if prior is None or candidate.cost < prior.cost:
                witnesses[candidate.covered_goals] = candidate
        needed = (needed - 1) & goals
    return tuple(witnesses.values())


class ComponentScheduleSolver:
    """Reuse exact local frontiers while the qualified task inputs match."""

    def __init__(self):
        self.frontiers: dict[ScheduleProblem, tuple[ScheduleWitness, ...]] = {}
        self.optimizer = NATIVE_OPTIMIZER

    def _frontier(self, key, goals, stats):
        if key in self.frontiers:
            stats["reused_components"] += 1
            return self.frontiers[key]
        stats["computed_components"] += 1
        frontier = _local_front(key, goals, stats)
        if len(self.frontiers) >= _MAX_CACHED_COMPONENTS:
            del self.frontiers[next(iter(self.frontiers))]
        self.frontiers[key] = frontier
        return frontier

    def solve(self, problem, stats=None):
        """Minimize additive cost over time-independent component witnesses."""
        if stats is None:
            stats = Counter()
        _validate(problem)
        _ordered_tasks(problem.tasks)
        self.optimizer = NATIVE_OPTIMIZER
        if not problem.required_goals:
            return _EMPTY
        supports = {task.task_id: _possible_slots(task) for task in problem.tasks}
        groups = _independent_components(problem.tasks, supports)
        stats["maximum_components"] = max(stats["maximum_components"], len(groups))
        relevant = [(group, mask) for group in groups if (mask := _goals(group)) & problem.required_goals]
        if len(groups) <= 1 or any(len(group) > _MAX_COMPONENT_TASKS or mask.bit_count() > _MAX_COMPONENT_GOALS
                                  for group, mask in relevant):
            stats["native_fallbacks"] += 1
            return solve_joint_schedule(problem)
        rows = {0: _EMPTY}
        for group, mask in relevant:
            key = _local_key(problem, group, supports)
            try:
                frontier = self._frontier(key, mask, stats)
            except ScheduleSearchLimit:
                stats["native_fallbacks"] += 1
                return solve_joint_schedule(problem)
            expanded = {}
            for prefix in rows.values():
                for suffix in frontier:
                    cost = prefix.cost + suffix.cost
                    covered = prefix.covered_goals | suffix.covered_goals
                    identity = covered & problem.required_goals
                    previous = expanded.get(identity)
                    if cost <= problem.budget and (previous is None or cost < previous.cost):
                        expanded[identity] = ScheduleWitness(cost, covered, prefix.placements + suffix.placements)
            rows = expanded
        self.optimizer = COMPONENT_OPTIMIZER
        return rows.get(problem.required_goals)
