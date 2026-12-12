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
    backup = hub.records.export(epoch)
    hub.records._records.unlink()
    cold = create_conversation_root(tmp_path)
    assert cold.records.restore(epoch, backup, confirm=True)["mode"] == "restored"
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
    assert not cold.records.restore(epoch, backup)["eligible"]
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


def test_guard_overlaps_and_uncertainty():
    q = run_query(BASE + '如果批准且非下雨则预算120元，如果下雨或加班则预算90元', CONFIRM)
    assert q['status'] == 'UNKNOWN' and len(q['worlds']) == 8
    assert {w['status'] for w in q['worlds']} == {'PASS', 'FAIL', 'CONFLICT'}
    for w in q['worlds']:
        f = w['facts']
        if f['批准'] and not f['下雨']:
            assert w['status'] == ('CONFLICT' if f['加班'] else 'PASS')
        else:
            assert w['status'] == 'FAIL'


def test_qualification():
    for text in ('撤回预算120元', '本周已到账10元，已到账010元', '更正甲费用为10美元',
                 '撤回乙费用，更正乙费用为0元', '听说甲的费用是0元', '甲通勤1元'):
        assert run_query(BASE+text, CONFIRM)['status'] == 'UNKNOWN'
    q = run_query(BASE.replace('甲费用60元', '甲的花费是60元').replace('耗时', '用时')+'备注甲的颜色为蓝', CONFIRM)
    assert q['totals'] == [110, 300]
    assert q['semantic_ir']['events'][-1]['use'] == 'display'


def test_dependent_invalidation():
    parts = [BASE+'乙依赖甲，乙服务学习']
    before = run_query(*parts, CONFIRM)
    after = run_query(*parts, '撤回乙依赖甲', CONFIRM)
    assert len(before['bundles']) == 1 and len(after['bundles']) == 2
    for q, expected in ((before, True), (after, False)):
        assert any(r.get('atom') == ['supports', '甲', '目标:学习'] for r in q['derivations']) == expected


def test_late_correction(monkeypatch):
    from psychohistory import joint_plan
    original = joint_plan.view_at
    seen = []

    def observe(stream, session, effective, known, receipts):
        for when, by in [(1, 1), (1, 3), (2, 2)]:
            seen.append(original(stream, session, when, by, receipts)['active']['乙|费用'])
        return original(stream, session, effective, known, receipts)

    monkeypatch.setattr(joint_plan, 'view_at', observe)
    q = run_query(BASE, '追溯第1轮更正乙费用为40元', CONFIRM)
    assert seen == ['event/4', 'event/6', 'event/6']
    assert q['outcomes']['@joint'] == 'PASS' and q['totals'] == [100, 300]


def test_goal_policy():
    from fractions import Fraction as Q
    from psychohistory.goal_stop import policy
    rows = [(Q(9, 10), 0, Q(1, 20), Q(1, 20))]*2 + [(0, Q(9, 10), Q(1, 20), Q(1, 20))]*2
    questions = [('category', Q(2, 5), rows)]
    for goal, horizon, expected in [('AABB', 1, Q(3, 5)), ('AABB', 2, Q(23, 50)), ('ABCD', 2, 2)]:
        assert policy([Q(1, 4)]*4, goal, questions, 10, 2, horizon)[0] == expected


def test_catalog_rollback_preserves_revocations():
    from hashlib import sha256
    from psychohistory.decision_query import RawTurn
    from psychohistory.joint_plan import evaluate
    from psychohistory.plan_rules import Catalog, package_bytes, METHODS

    turns = [RawTurn(text, 'b'*32, i+1, i, 0) for i, text in enumerate([BASE, CONFIRM])]
    def status(cat, tick):
        return evaluate(turns, CONFIRM, catalog=cat, as_of=tick)['status']

    original = package_bytes()
    subset = package_bytes(METHODS[:2])
    def apply(cat, data, n, revoke=()):
        return cat.update(data, sha256(data).hexdigest(), n, now=n, expires=10, revoke=revoke)

    initial = Catalog()
    missing = apply(initial, subset, 1)
    restored = apply(missing, original, 2)
    revoked = apply(restored, original, 3, ('gap/1',))
    assert status(missing, 1) == 'UNKNOWN'
    assert status(restored, 2) == 'INVARIANT'
    assert status(restored, 10) == 'UNKNOWN'
    assert status(apply(revoked, original, 4), 4) == 'UNKNOWN'
    with pytest.raises(ValueError):
        apply(initial, original.replace(b'max(', b'bad('), 1)
    with pytest.raises(ValueError):
        apply(restored, original, 1)


def test_opportunity():
    baseline = BASE+'甲可加价值3分，乙可加价值9分'
    q = run_query(baseline, CONFIRM)
    assert q['opportunity'] == dict(best=9, witnesses=[['乙']], losses={'甲': 6, '乙': 0})
    q = run_query(baseline, '更正甲可加价值10分', CONFIRM)
    assert q['opportunity']['losses'] == {'甲': 0, '乙': 1}
    assert run_query(baseline, '乙依赖甲', CONFIRM)['opportunity']['losses']['乙'] is None
    assert 'opportunity' not in run_query(BASE, CONFIRM)
    assert run_query(BASE+'甲可加价值3分', CONFIRM)['status'] == 'UNKNOWN'


def test_first_edit_and_bounds():
    q = run_query(BASE, '更正甲费用为30元', '更正乙费用为80元', '更正第一个修改的任务费用为20元', CONFIRM)
    assert q['totals'] == [100, 300]
    for invalid in ('如果甲且乙且丙且丁且戊则预算120元', '甲又名乙', '预计甲费用30元'):
        assert run_query(BASE+invalid, CONFIRM)['outcomes']['@joint'] == 'UNKNOWN'
    assert run_query(BASE, CONFIRM, '撤回试算', CONFIRM)['status'] == 'WITHDRAWN'


def test_opportunity_reference():
    from psychohistory.plan_rules import calculate
    for maximum, minutes, a, b in product(range(5), range(4), range(3), range(3)):
        inputs = dict(scores={'a':a, 'b':b}, costs={'a':[2, 1], 'b':[1, 2]},
                      limits=[maximum, minutes], closure=derive({}, []))
        actual = calculate(inputs, ['opportunity'])[0]['opportunity']
        valid = [(i, j, a*i+b*j) for i, j in product(range(2), repeat=2)
                 if 2*i+j <= maximum and i+2*j <= minutes]
        best = max(z for _, _, z in valid)
        for k, name in enumerate('ab'):
            forced = [row[2] for row in valid if row[k]]
            assert actual['losses'][name] == (best-max(forced) if forced else None)
