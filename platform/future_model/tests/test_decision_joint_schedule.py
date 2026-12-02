from collections import Counter
from dataclasses import replace

import pytest

from psychohistory.decision_joint_schedule import (
    ScheduleMode,
    ScheduleProblem,
    ScheduleTask,
    solve_joint_schedule,
)
from psychohistory.decision_schedule_components import ComponentScheduleSolver
from scripts.reproduce_decision_joint_schedule import evaluate


def test_joint_constraints_require_the_fast_mode():
    problem = ScheduleProblem(
        horizon=5,
        budget=4,
        required_goals=3,
        fixed_slots=(1, 4),
        tasks=(
            ScheduleTask("a", (
                ScheduleMode("slow", 0, 3, 2, 1, 1),
                ScheduleMode("fast", 0, 2, 1, 3, 1),
            )),
            ScheduleTask("b", (ScheduleMode("only", 2, 4, 2, 1, 2),)),
        ),
    )
    result = solve_joint_schedule(problem)
    assert result is not None
    assert result.cost == 4
    assert result.covered_goals == 3
    assert [(item.task_id, item.mode_id, item.start, item.end) for item in result.placements] == [
        ("a", "fast", 0, 1),
        ("b", "only", 2, 4),
    ]
    assert solve_joint_schedule(replace(problem, budget=3)) is None
    assert solve_joint_schedule(replace(problem, fixed_slots=(0, 1, 4))) is None


def test_mutually_exclusive_modes_cannot_be_combined_for_goal_coverage():
    problem = ScheduleProblem(
        2, 0, 3,
        (ScheduleTask("a", (
            ScheduleMode("left", 0, 1, 1, 0, 1),
            ScheduleMode("right", 1, 2, 1, 0, 2),
        )),),
    )
    assert solve_joint_schedule(problem) is None
    assert solve_joint_schedule(replace(problem, required_goals=0)).placements == ()


def test_component_frontier_only_builds_tables_that_can_contribute_requested_goals():
    problem = ScheduleProblem(3, 1, 4, (
        ScheduleTask("unused", (ScheduleMode("only", 0, 2, 1, 1000, 3),)),
        ScheduleTask("requested", (ScheduleMode("only", 2, 3, 1, 1, 4),)),
    ))
    stats = Counter()
    result = ComponentScheduleSolver().solve(problem, stats)
    assert result == solve_joint_schedule(problem)
    assert stats["maximum_components"] == 2
    assert stats["computed_components"] == stats["local_optimizations"] == 1


@pytest.mark.parametrize("field, value", [
    ("horizon", 13), ("horizon", True), ("budget", -1),
    ("required_goals", 64), ("fixed_slots", (2,)), ("fixed_slots", None),
])
def test_invalid_or_unsupported_inputs_are_distinct_from_infeasible(field, value):
    problem = ScheduleProblem(2, 0, 0, ())
    with pytest.raises(ValueError):
        solve_joint_schedule(replace(problem, **{field: value}))


def test_exhaustive_synthetic_oracle():
    stats = evaluate()
    assert stats["models"] == 256
    assert stats["queries"] == 18432
    assert stats["feasible"] == stats["witness_checks"]
    assert stats["weak_false_passes"] > 0
    assert stats["ignore_fixed_false_passes"] > 0
