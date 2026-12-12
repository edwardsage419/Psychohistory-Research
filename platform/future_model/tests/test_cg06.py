from itertools import product

import pytest

from psychohistory.decision_conversation_api import create_conversation_root
from psychohistory.decision_query import CONFIRM, replay_archive
from psychohistory.plan_rules import derive, portfolios
from test_decision_query_cg03 import identity, operation, run_query

BASE = '联合规划：本周预算100元，时间5小时；甲费用60元，耗时2小时；乙费用50元，耗时3小时；'


def test_compare(tmp_path):
    hub = create_conversation_root(tmp_path)
    epoch = hub.records.grant()['epoch']

    def save(text):
        view = operation(hub, 'start', {'question': text})
        assert view['semantic']['decision_query']['status'] == 'NEEDS_CONFIRMATION'
        view = operation(hub, 'turn', {**identity(view), 'text': CONFIRM})
        saved = operation(hub, 'save', {**identity(view), 'epoch': epoch, 'save_confirmed': True})
        assert replay_archive(saved['decision_query_audit'], text)['authority'] == 'NONE'
        return saved['decision_id']

    a = save(BASE + '甲编号ABC，乙依赖甲，乙服务学习')
    b = save(BASE.replace('甲', '晚课') + '晚课编号ABC，晚课服务就业，实际晚课费用40元')
    cold = create_conversation_root(tmp_path)
    data = dict(epoch=epoch, decision_id=a, revision=1, other_id=b, other_revision=1, confirmed=True)
    q = operation(cold, 'compare_plan_history', data)
    assert len(q['shared']) == 1 and q['authority'] == 'NONE'
    link = q['shared'][0]
    assert link['before']['goals'] == ['目标:学习']
    assert link['after']['observations'][0]['error'] == -20
    for bad in (dict(confirmed=False), dict(revision=2)):
        with pytest.raises(ValueError):
            cold.records.compare_plans(**{**data, **bad})
    cold.records.delete(epoch, b)
    with pytest.raises(KeyError):
        cold.records.compare_plans(**data)


def test_closure():
    nodes = 'abc'
    edges = list(product(nodes, repeat=2))
    for mask in range(512):
        path = {e for i, e in enumerate(edges) if mask >> i & 1}
        facts = [(('depends', *e), True, 'input') for e in path]
        for k in nodes:
            for i, j in edges:
                if (i, k) in path and (k, j) in path:
                    path.add((i, j))
        for target in (None, 'needs'):
            graph = derive(dict.fromkeys(nodes, 'task'), facts, target)
            assert {(x, y) for p, x, y in graph.proof if p == 'needs'} == path


def test_subsets():
    graph = derive(dict.fromkeys('abc', 'task'), [(('depends', 'b', 'a'), True, 'r')])
    for money, minutes in product(range(8), repeat=2):
        result = portfolios({'a': [2, 1], 'b': [1, 4], 'c': [3, 2]}, [money, minutes], graph)
        valid = {frozenset(x for x, use in zip('abc', (a, b, c)) if use)
                 for a, b, c in product((0, 1), repeat=3)
                 if a >= b and 2*a+b+3*c <= money and a+4*b+2*c <= minutes}
        assert {frozenset(b['tasks']) for b in result} == {s for s in valid if not any(s < t for t in valid)}


def test_negative():
    edge = ('depends', 'a', 'b')
    facts = [(edge, True, 's1'), (edge, False, 's2')]
    types = dict.fromkeys('ab', 'task')
    assert derive(types, facts).status(edge) == 'CONFLICT'
    assert derive(types, facts).status(('needs', 'a', 'b')) == 'UNKNOWN'
    assert derive(types, facts[1:]).status(edge) == 'REFUTED'
    assert derive(types, facts[:1]).status(('needs', 'a', 'b')) == 'PROVED'
    assert derive(types, []).status(('needs', 'a', 'b')) == 'UNKNOWN'


def test_world():
    q = run_query(BASE, '假设预算120元', '实际甲费用80元', '返回现实', CONFIRM)
    assert q['totals'] == [130, 300] and q['limits'] == [100, 300]
    for bad in ('如果老板批准则预算200元', '预计到账50元', '甲又名乙', '甲依赖乙，乙依赖甲', '撤回时间'):
        assert run_query(BASE + bad, CONFIRM)['status'] == 'UNKNOWN'
