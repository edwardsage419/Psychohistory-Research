"""Immutable local knowledge cards. Retrieval confers no fact authority."""
from dataclasses import asdict, dataclass
from functools import lru_cache
from collections import defaultdict
from .decision_feasibility import METHOD


@dataclass(frozen=True)
class Card:
    key: str
    concepts: tuple
    relation: str
    statement: str
    formula: str | None
    source: str
    version: str
    requires: tuple
    counterexample: str
    category: str
    uncertainty: str
    validity: str = 'pinned_snapshot_only'


CARDS = (
    Card('C028', ('费用', '耗时', '硬约束'), 'requires', '同单位同周期才可比较闭区间',
         '[l,u] <= b: u<=b PASS, l>b FAIL, else UNKNOWN',
         'research/decision_methods/C028_INTERVAL_HARD_CONSTRAINT_FEASIBILITY_2026-11-20.md',
         '7cb8d5e3631dd17c0650cec06139d88b5bfcc700', ('closed', 'aligned'),
         '不同币种', 'analytic', 'deterministic_bounds'),
    Card('delay', ('耗时', '机会成本'), 'depends_on', '延迟会改变可行动集合时需重新求最优值',
         'sum_z max_a sum_s p(s,z)u(a,s,d)-c-max_a sum_s p(s)u(a,s,0)',
         'research/decision_methods/VOI_DELAY_DEADLINE_OPPORTUNITY_COST_2026-11-21.md',
         'c5214371527e058eec64049522b605150d7c496d', ('joint_probability', 'utility', 'available_actions'),
         '无退出选项且行动集合为空', 'candidate', 'not_personal_evidence'),
    Card('forecast', ('耗时', '工期'), 'distinct_from', '期望期限不能充当实际工期', None,
         'research/decision_methods/BUEHLER_GRIFFIN_ROSS_1994_PLANNING_TIME_BASE_RATE_BOUNDARY_2026-11-23.md',
         '563c0dd92d7a09578e420507a12802c1f839767c', ('comparable_history',),
         '只有目标日期', 'statistical_review', 'original_not_reverified'),
)
INDEX = {term: tuple(c for c in CARDS if term in c.concepts) for card in CARDS for term in card.concepts}


def retrieve(terms):
    terms = set(terms)
    candidates = {c for term in terms for c in INDEX.get(term, ())}
    return sorted(candidates, key=lambda c: (-len(terms.intersection(c.concepts)), c.key))


# Ordered Horn strata. No rule may refer to a later stratum or to itself.
RULES = (('aligned', ('same_unit', 'same_period')), ('eligible', CARDS[0].requires))


def infer(facts, goal='eligible', mode='goal', limit=16):
    """Ground facts are (atom, polarity, source). Rebuild per snapshot on withdrawal."""
    evidence = defaultdict(lambda: defaultdict(list))
    for atom, polarity, source in facts:
        if source and type(polarity) is bool:
            evidence[atom][polarity].append(source)

    def status(atom):
        values = evidence.get(atom, {})
        if len(values) == 2:
            return 'CONFLICT'
        return 'PROVED' if True in values else 'REFUTED' if False in values else 'UNKNOWN'

    needed = {goal}
    for head, body in reversed(RULES):
        if head in needed:
            needed.update(body)
    steps = []
    for head, body in RULES:
        if mode == 'direct' or mode == 'goal' and head not in needed:
            continue
        if len(steps) >= limit:
            return dict(status='UNKNOWN', truncated=True, steps=steps)
        states = {key: status(key) for key in body}
        proof = dict(rule='C028.' + head, version=CARDS[0].version, conditions=states,
                     sources={key: dict(evidence.get(key, {})) for key in body})
        steps.append(proof)
        if all(v == 'PROVED' for v in states.values()):
            evidence[head][True].append(proof['rule'])
    return dict(status=status(goal), truncated=False, steps=steps)


@lru_cache(maxsize=64)
def discover(metric, intent):
    return tuple(c for c in retrieve((metric, '硬约束')) if c.category == 'analytic'
                 and metric in c.concepts and intent in ('single', 'joint', 'compare'))


def dispatch(world, group, limits, period, intent, confirmation):
    from .decision_query import _evaluate
    results, traces = [], []
    for metric, op, bound in limits:
        cards = discover(metric, intent)
        inputs = [world.values.get((n, metric)) for n in group]
        facts = [('closed', True, confirmation), ('same_period', True, period)]
        for name, value in zip(group, inputs):
            if value:
                facts.append(('same_unit', value.unit == bound.unit, [name, value.source.receipt(), bound.source.receipt()]))
        if not all(inputs):
            facts = [f for f in facts if f[0] != 'same_unit']
        proof = infer(facts)
        allowed = bool(cards) and proof['status'] == 'PROVED'
        if allowed:
            _, [check] = _evaluate(world, group, [(metric, op, bound)], period)
        else:
            check = dict(metric=metric, operator=op, unit=bound.unit, boundary=str(bound.low),
                         limits=bound.receipt(), measurements=[v.receipt() if v else None for v in inputs],
                         status='UNKNOWN', total=None)
        results.append(check)
        traces.append(dict(metric=metric, candidates=[c.key for c in retrieve((metric, '硬约束'))],
                           method=METHOD.model_id if allowed else None, version=METHOD.version,
                           proof=proof, result=check['status']))
    statuses = {c['status'] for c in results}
    outcome = 'FAIL' if 'CERTAIN_FAIL' in statuses else 'PASS' if statuses == {'CERTAIN_PASS'} else 'UNKNOWN'
    return outcome, results, traces


def representation(reading, worlds, limits, names, kind, period, closed, query, guards, preferences):
    from .decision_query import COST, JOINT
    intent = 'joint' if kind in JOINT else 'compare' if kind in COST or kind == '哪个更省时间' else 'single'
    return dict(schema='cg05/1', method_card=METHOD.describe(), scope='hypothetical', horizon=period, anchor=reading.anchor.receipt(),
                qualification='confirmed_for_trial' if closed else 'unconfirmed',
                intent=intent, predicate=kind, arguments=list(names), source=query.receipt(),
                conjunction='and', conditions=[s.receipt() for s in guards], soft=preferences,
                hard=[dict(attribute=m, operator=op, bound=v.receipt()) for m, op, v in limits],
                alternatives=[[dict(entity=n, attribute=m, quantity=v.receipt())
                               for (n, m), v in sorted(w.values.items())] for w in worlds],
                knowledge=[asdict(c) for c in retrieve(['硬约束', *(m for m, _, _ in limits)])])


def meaning(ir):
    """Compare fully specified base trials only. Never equate missing or scoped inputs."""
    from decimal import Decimal
    if ir['conditions'] or ir['soft'] or len(ir['alternatives']) != 1:
        return None

    def quantity(value):
        return (value['unit'], Decimal(value['lower']), Decimal(value['upper']))

    values = {(v['entity'], v['attribute']): quantity(v['quantity']) for v in ir['alternatives'][0]}
    bounds = sorted((b['attribute'], b['operator'], quantity(b['bound'])) for b in ir['hard'])
    if any((name, metric) not in values for name in ir['arguments'] for metric, _, _ in bounds):
        return None
    return (ir['scope'], ir['horizon'], ir['qualification'], ir['predicate'], tuple(ir['arguments']),
            tuple(bounds), tuple(sorted(values.items())))
