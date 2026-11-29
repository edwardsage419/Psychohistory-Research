"""Bounded synthetic replication for precedence and start-time cash."""
from itertools import product
import json


HORIZON = 5
WINDOWS = ((0, 3), (1, 5), (0, 5))
FUNDING = ((0, 0, 0, 0, 0), (0, 0, 2, 0, 0), (0, 1, 0, 0, 2))
DEPENDENCIES = ((0, 0, 0), (0, 1, 2), (0, 0, 3), (0, 1, 1))


def schedule_layers(windows, modes, fixed, prerequisites, credits, initial,
                    *, start_at=0, stop_at=HORIZON, seed=None):
    """Run transitions from free decision times in [start_at, stop_at)."""
    if seed is None:
        layers = [{} for _ in range(HORIZON + 1)]
        layers[0][0] = (0, ())
    else:
        layers = [layer.copy() for layer in seed]
    available = []
    cash = initial
    for credit in credits:
        cash += credit
        available.append(cash)

    def retain(time, mask, debit, witness):
        old = layers[time].get(mask)
        if old is None or debit < old[0]:
            layers[time][mask] = (debit, witness)

    for start in range(start_at, stop_at):
        for completed, (spent, witness) in layers[start].items():
            retain(start + 1, completed, spent, witness)
            for job, (release, deadline) in enumerate(windows):
                bit = 1 << job
                required = prerequisites[job]
                if completed & bit or required & completed != required or start < release:
                    continue
                for mode, (duration, cost) in enumerate(modes[job]):
                    end = start + duration
                    occupied = ((1 << duration) - 1) << start
                    if end <= deadline and not occupied & fixed and spent + cost <= available[start]:
                        retain(end, completed | bit, spent + cost, witness + ((job, start, mode),))
    return layers


def frontier(windows, modes, fixed, prerequisites, credits, initial):
    """Map each reachable completed-job mask to a minimum-spend witness."""
    return schedule_layers(windows, modes, fixed, prerequisites, credits, initial)[-1]


def inspect(witness, windows, modes, fixed, prerequisites, credits):
    """Validate the complete assignment and return mask, spend, minimum opening cash."""
    if len({job for job, _, _ in witness}) != len(witness):
        return None
    occupied = {t for t in range(HORIZON) if fixed & (1 << t)}
    intervals = {}
    debits = [0] * HORIZON
    for job, start, mode in witness:
        release, deadline = windows[job]
        duration, cost = modes[job][mode]
        end = start + duration
        slots = set(range(start, end))
        if start < release or end > deadline or slots.intersection(occupied):
            return None
        occupied.update(slots)
        intervals[job] = (start, end)
        debits[start] += cost
    for job, (start, _) in intervals.items():
        for predecessor in range(len(windows)):
            if prerequisites[job] & (1 << predecessor):
                if predecessor not in intervals or intervals[predecessor][1] > start:
                    return None
    deficit = required_cash = spending = 0
    for debit, credit in zip(debits, credits):
        deficit += debit - credit
        required_cash = max(required_cash, deficit)
        spending += debit
    return sum(1 << job for job in intervals), spending, required_cash


def oracle(windows, modes, fixed, prerequisites, credits):
    """Enumerate skip or (start, mode) per job, including infeasible assignments."""
    options = (None,) + tuple(product(range(HORIZON), range(2)))
    thresholds = {}
    for assignment in product(options, repeat=len(windows)):
        witness = tuple(
            (job, *choice) for job, choice in enumerate(assignment) if choice is not None
        )
        result = inspect(witness, windows, modes, fixed, prerequisites, credits)
        if result is not None:
            mask, _, cash = result
            thresholds[mask] = min(cash, thresholds.get(mask, cash))
    return thresholds


def qualifying(rows, goal):
    return any(mask & goal == goal for mask in rows)


def experiment():
    stats = dict(models=0, budgets=0, queries=0, matches=0, feasible=0,
                 witnesses=0, no_precedence_false_passes=0, early_cash_false_passes=0)
    examples = {}
    for windows, fixed, prerequisites, prices, credits in product(
        product(WINDOWS, repeat=3), (0, 2, 10), DEPENDENCIES,
        product((1, 2), repeat=3), FUNDING,
    ):
        stats["models"] += 1
        modes = tuple(((1, price + 1), (2, price - 1)) for price in prices)
        reference = oracle(windows, modes, fixed, prerequisites, credits)
        for initial in range(7):
            stats["budgets"] += 1
            exact = frontier(windows, modes, fixed, prerequisites, credits, initial)
            relaxed = {
                "no_precedence": frontier(windows, modes, fixed, (0, 0, 0), credits, initial),
                "early_cash": frontier(windows, modes, fixed, prerequisites,
                                       (sum(credits), 0, 0, 0, 0), initial),
            }
            if set(exact) != {mask for mask, cash in reference.items() if cash <= initial}:
                raise AssertionError(("reachable masks", windows, fixed, prerequisites, credits, initial))
            for mask, (spent, witness) in exact.items():
                result = inspect(witness, windows, modes, fixed, prerequisites, credits)
                if result is None or result[:2] != (mask, spent) or result[2] > initial:
                    raise AssertionError(("invalid witness", witness, result, initial))
                stats["witnesses"] += 1
            for goal in range(1, 8):
                stats["queries"] += 1
                expected = any(mask & goal == goal and cash <= initial
                               for mask, cash in reference.items())
                actual = qualifying(exact, goal)
                if actual != expected:
                    raise AssertionError(("goal", goal, reference, initial))
                stats["matches"] += 1
                stats["feasible"] += actual
                for name, baseline in relaxed.items():
                    passes = qualifying(baseline, goal)
                    if actual and not passes:
                        raise AssertionError(("relaxation lost a witness", name, goal))
                    if passes and not actual:
                        stats[name + "_false_passes"] += 1
                        if name not in examples:
                            _, witness = next(row for mask, row in baseline.items() if mask & goal == goal)
                            examples[name] = dict(windows=windows, modes=modes, fixed=fixed,
                                                  prerequisites=prerequisites, credits=credits,
                                                  initial=initial, goal=goal, witness=witness)
    if stats["models"] != 7776 or stats["queries"] != 381024 or len(examples) != 2:
        raise AssertionError(stats)
    return dict(stats=stats, first_counterexamples=examples)


def revision_experiment():
    stats = {key: dict(cases=0, exact=0, witnesses=0, reused_start_layers=0,
                       stale_result_mismatches=0) for key in ("occupancy", "precedence", "cash")}
    controls = dict(naive_occupancy_cut_mismatches=0)
    modes = (((1, 2), (2, 0)), ((1, 3), (2, 1)), ((1, 2), (2, 0)))
    max_duration = max(duration for job in modes for duration, _ in job)
    for windows, fixed, prerequisites, credits, initial in product(
        product(WINDOWS, repeat=3), (0, 2, 10), DEPENDENCIES, FUNDING, range(7)
    ):
        previous = (windows, modes, fixed, prerequisites, credits, initial)
        old = frontier(*previous)
        # Toggle slot 2. Starts at slot 1 can already cross it.
        occupancy_time = 2
        new_fixed = fixed ^ (1 << occupancy_time)
        # Toggle job 1 as a prerequisite of job 2. This preserves a DAG.
        new_prereqs = (*prerequisites[:2], prerequisites[2] ^ 2)
        # Add a dated inflow. Leave earlier slots exactly as they were.
        credit_time = 2
        new_credits = (*credits[:credit_time], credits[credit_time] + 1, *credits[credit_time + 1:])
        revisions = (
            ("occupancy", occupancy_time - max_duration + 1, new_fixed, prerequisites, credits),
            ("precedence", windows[2][0], fixed, new_prereqs, credits),
            ("cash", credit_time, fixed, prerequisites, new_credits),
        )
        for name, cut, current_fixed, current_prereqs, current_credits in revisions:
            current = (windows, modes, current_fixed, current_prereqs, current_credits, initial)
            expected = frontier(*current)
            expected_costs = {mask: row[0] for mask, row in expected.items()}
            prefix = schedule_layers(*previous, stop_at=cut)
            resumed = schedule_layers(*current, start_at=cut, seed=prefix)[-1]
            # Same deterministic traversal and tie-breaking must preserve full witnesses.
            if resumed != expected:
                raise AssertionError(("revision", name, cut, previous, current))
            row = stats[name]
            row["cases"] += 1
            row["exact"] += 1
            row["reused_start_layers"] += cut
            row["stale_result_mismatches"] += {mask: r[0] for mask, r in old.items()} != expected_costs
            for mask, (spent, witness) in resumed.items():
                result = inspect(witness, windows, modes, current_fixed, current_prereqs, current_credits)
                if result is None or result[:2] != (mask, spent) or result[2] > initial:
                    raise AssertionError(("resumed witness", name, witness, result))
                row["witnesses"] += 1
            if name == "occupancy":
                prefix = schedule_layers(*previous, stop_at=occupancy_time)
                naive = schedule_layers(*current, start_at=occupancy_time, seed=prefix)[-1]
                controls["naive_occupancy_cut_mismatches"] += (
                    {mask: r[0] for mask, r in naive.items()} != expected_costs
                )
    if any(row["cases"] != 6804 or not row["stale_result_mismatches"] for row in stats.values()):
        raise AssertionError(stats)
    if not controls["naive_occupancy_cut_mismatches"]:
        raise AssertionError(controls)
    return dict(revision_stats=stats, revision_controls=controls)


if __name__ == "__main__":
    print(json.dumps({**experiment(), **revision_experiment()}, indent=2))
