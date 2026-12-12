"""Compare retrieval with two bounded proof strategies on the same snapshots."""
import json
from time import perf_counter
import tracemalloc
from psychohistory.cognitive_rules import infer


def measure(mode):
    facts = [('closed', True, 'readback'), ('same_period', True, 'week'), ('same_unit', True, 'minute')]
    cases = [(facts, 'eligible', 'PROVED'), (facts, 'aligned', 'PROVED'),
             (facts[:2], 'eligible', 'UNKNOWN'), (facts + [('same_unit', False, 'day')], 'eligible', 'UNKNOWN')]
    tracemalloc.start()
    start = perf_counter()
    for _ in range(500):
        results = [infer(rows, target, mode=mode) for rows, target, _ in cases]
    elapsed = perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(correct=sum(r['status'] == c[2] for r, c in zip(results, cases)),
                steps=sum(len(r['steps']) for r in results), seconds_2000=elapsed, peak_bytes=peak)


if __name__ == '__main__':
    print(json.dumps({mode: measure(mode) for mode in ('direct', 'forward', 'goal')}))
