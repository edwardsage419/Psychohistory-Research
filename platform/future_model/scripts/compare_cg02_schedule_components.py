"""Compare exact schedule components on ledger-shaped calendar revisions."""

import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

from psychohistory.decision_joint_schedule import (
    ScheduleMode, ScheduleProblem, ScheduleTask, ScheduleWitness, _ordered_tasks, _validate, solve_joint_schedule,
)
from reproduce_v13_dependencies import enumerate_schedules


EMPTY = ScheduleWitness(0, 0, ())


def possible_slots(task):
    occupied = 0
    for mode in task.modes:
        for start in range(mode.release, mode.deadline - mode.duration + 1):
            occupied |= ((1 << mode.duration) - 1) << start
    return occupied


def independent_components(problem):
    supports = {task.task_id: possible_slots(task) for task in problem.tasks}
    dependencies = {task.task_id: task.predecessors for task in problem.tasks}
    groups = []
    for task in problem.tasks:
        key = task.task_id
        touches = [group for group in groups if any(
            supports[key] & supports[prior] or prior in task.predecessors or key in dependencies[prior]
            for prior in group
        )]
        groups = [group for group in groups if group not in touches]
        groups.append(set.union({key}, *touches))
    return [tuple(task for task in problem.tasks if task.task_id in group) for group in groups]


def front_key(problem, tasks):
    possible = 0
    for task in tasks:
        possible |= possible_slots(task)
    fixed = tuple(sorted({slot for slot in problem.fixed_slots if possible & (1 << slot)}))
    cap = sum(max(mode.cost for mode in task.modes) for task in tasks)
    return ScheduleProblem(problem.horizon, cap, 0, tasks, fixed)


def local_front(key, stats):
    goals = 0
    for task in key.tasks:
        for mode in task.modes:
            goals |= mode.goals
    witnesses = {0: EMPTY}
    needed = goals
    while needed:
        stats["local_optimizations"] += 1
        candidate = solve_joint_schedule(replace(key, required_goals=needed))
        if candidate:
            prior = witnesses.get(candidate.covered_goals)
            if prior is None or candidate.cost < prior.cost:
                witnesses[candidate.covered_goals] = candidate
        needed = (needed - 1) & goals
    return tuple(witnesses.values())


def solve_components(problem, cache, stats):
    _validate(problem)
    _ordered_tasks(problem.tasks)
    if not problem.required_goals:
        return EMPTY
    groups = independent_components(problem)
    stats["maximum_components"] = max(stats["maximum_components"], len(groups))
    if len(groups) == 1:
        stats["native_fallbacks"] += 1
        return solve_joint_schedule(problem)
    rows = {0: EMPTY}
    for group in groups:
        key = front_key(problem, group)
        if key not in cache:
            stats["computed_components"] += 1
            cache[key] = local_front(key, stats)
        else:
            stats["reused_components"] += 1
        expanded = {}
        for prefix in rows.values():
            for suffix in cache[key]:
                cost = prefix.cost + suffix.cost
                goals = prefix.covered_goals | suffix.covered_goals
                identity = goals & problem.required_goals
                previous = expanded.get(identity)
                if cost <= problem.budget and (previous is None or cost < previous.cost):
                    expanded[identity] = ScheduleWitness(cost, goals, prefix.placements + suffix.placements)
        rows = expanded
    return rows.get(problem.required_goals)


def scenarios(costs):
    a, b, c = costs
    tasks = (
        ScheduleTask("prepare", (ScheduleMode("cheap", 0, 3, 2, a, 0),
                                 ScheduleMode("quick", 0, 3, 1, a + 1, 0))),
        ScheduleTask("submit", (ScheduleMode("office", 1, 4, 1, b, 1),
                                ScheduleMode("courier", 1, 4, 1, b + 1, 3)), ("prepare",)),
        ScheduleTask("assemble", (ScheduleMode("standard", 4, 7, 2, c, 2),
                                  ScheduleMode("quick", 4, 7, 1, c + 1, 2))),
        ScheduleTask("deliver", (ScheduleMode("counter", 6, 8, 1, 1, 4),), ("assemble",)),
    )
    base = ScheduleProblem(8, 0, 0, tasks)
    yield "initial", base
    yield "first_group_slot", replace(base, fixed_slots=(0,))
    linked = (*tasks[:3], replace(tasks[-1], predecessors=("assemble", "submit")))
    yield "new_predecessor", replace(base, tasks=linked)
    widen = replace(tasks[2], modes=(replace(tasks[2].modes[0], release=3), tasks[2].modes[1]))
    yield "new_shared_slot", replace(base, tasks=(*tasks[:2], widen, tasks[3]))
    yield "restore_identical_inputs", base


def placement_key(witness):
    return {item.task_id: (item.mode_id, item.start, item.end) for item in witness.placements}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    variants = {}
    timings = Counter()
    start = perf_counter()
    for costs in product(range(3), repeat=3):
        cache = {}
        for phase, problem in scenarios(costs):
            row = variants.setdefault(phase, Counter())
            reference = list(enumerate_schedules(problem))
            local_stats = Counter()
            for budget, goals in product(range(10), range(1, 8)):
                query = replace(problem, budget=budget, required_goals=goals)
                begin = perf_counter()
                native = solve_joint_schedule(query)
                timings["native"] += perf_counter() - begin
                begin = perf_counter()
                actual = solve_components(query, cache, local_stats)
                timings["components"] += perf_counter() - begin
                allowed = [entry for entry in reference if entry[0] <= budget and entry[1] & goals == goals]
                expected = min((entry[0] for entry in allowed), default=None)
                assert (native.cost if native else None) == (actual.cost if actual else None) == expected
                row["queries"] += 1
                if actual:
                    assert (actual.cost, actual.covered_goals, placement_key(actual)) in allowed
                    row["verified_witnesses"] += 1
                    row["different_equal_cost_witnesses"] += placement_key(native) != placement_key(actual)
            row["maximum_components"] = max(row["maximum_components"], local_stats.pop("maximum_components"))
            row.update(local_stats)
    counts = {name: dict(values) for name, values in variants.items()}
    evidence = json.dumps(counts, sort_keys=True, separators=(",", ":")).encode()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = {"scope": "SYNTHETIC_EXACT_COMPONENT_COMPARISON", "variants": counts,
              "counts_sha256": sha256(evidence).hexdigest(),
              "solver_seconds": {key: round(value, 6) for key, value in timings.items()},
              "wall_seconds": round(perf_counter() - start, 3),
              "peak_rss_kib": peak // 1024 if sys.platform == "darwin" else peak}
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
