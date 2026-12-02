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

from psychohistory.decision_joint_schedule import ScheduleMode, ScheduleProblem, ScheduleTask, solve_joint_schedule
from psychohistory.decision_schedule_components import ComponentScheduleSolver
from reproduce_v13_dependencies import enumerate_schedules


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
        solver = ComponentScheduleSolver()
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
                actual = solver.solve(query, local_stats)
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
