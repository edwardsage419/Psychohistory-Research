"""Exhaustive development oracle for cross-plan task dependencies."""
from dataclasses import replace
from itertools import product
import json
from time import perf_counter

from psychohistory.decision_joint_schedule import ScheduleMode, ScheduleProblem, ScheduleTask, solve_joint_schedule


def enumerate_schedules(problem):
    choices = [[None] + [(m, start) for m in t.modes for start in range(m.release, m.deadline - m.duration + 1)]
               for t in problem.tasks]
    for rows in product(*choices):
        chosen = {t.task_id: (t, m, start) for t, entry in zip(problem.tasks, rows)
                  if entry is not None for m, start in [entry]}
        if any(pred not in chosen or chosen[pred][2] + chosen[pred][1].duration > start
               for task, _, start in chosen.values() for pred in task.predecessors):
            continue
        occupied = list(problem.fixed_slots)
        goals = 0
        for _, mode, start in chosen.values():
            goals |= mode.goals
            occupied.extend(range(start, start + mode.duration))
        if len(occupied) == len(set(occupied)):
            yield sum(mode.cost for _, mode, _ in chosen.values()), goals, {
                key: (mode.mode_id, start, start + mode.duration) for key, (_, mode, start) in chosen.items()
            }


def main():
    started = perf_counter()
    counts = {"problems": 0, "queries": 0, "feasible_witnesses": 0, "ignore_precedence_false_pass": 0}
    windows = ((0, 2), (1, 4), (0, 4))
    graphs = (((), (), ("a",)), ((), ("a",), ("b",)), ((), (), ("a", "b")), ((), ("a",), ("a",)))
    for variant, graph, fixed in product(product(range(3), repeat=3), graphs, ((), (0,), (2,))):
        tasks = tuple(ScheduleTask(key, (
            ScheduleMode("low", *windows[window], 1, index + 1, 1 << index),
            ScheduleMode("high", *windows[(window + 1) % 3], 2, index, (1 << index) | (1 << ((index + 1) % 3))),
        ), predecessors) for index, (key, window, predecessors) in enumerate(zip("abc", variant, graph)))
        problem = ScheduleProblem(4, 0, 0, tuple(reversed(tasks)), fixed)
        reference = list(enumerate_schedules(problem))
        unrestricted = list(enumerate_schedules(replace(problem, tasks=tuple(replace(t, predecessors=()) for t in tasks))))
        counts["problems"] += 1
        for budget, goals in product(range(7), range(1, 8)):
            counts["queries"] += 1
            valid = [(cost, mask, placed) for cost, mask, placed in reference if cost <= budget and mask & goals == goals]
            expected = min((cost for cost, _, _ in valid), default=None)
            witness = solve_joint_schedule(replace(problem, budget=budget, required_goals=goals))
            if witness is None:
                if expected is not None:
                    raise AssertionError("Exact search missed a feasible witness")
                counts["ignore_precedence_false_pass"] += any(cost <= budget and mask & goals == goals
                                                             for cost, mask, _ in unrestricted)
                continue
            placements = {p.task_id: (p.mode_id, p.start, p.end) for p in witness.placements}
            if (len(placements) != len(witness.placements) or witness.cost != expected
                    or (witness.cost, witness.covered_goals, placements) not in valid):
                raise AssertionError("Invalid or non-minimal witness")
            counts["feasible_witnesses"] += 1
    print(json.dumps({**counts, "elapsed_seconds": perf_counter() - started}, indent=2))


if __name__ == "__main__":
    main()
