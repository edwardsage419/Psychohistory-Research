from hashlib import sha1
from itertools import permutations
from pathlib import Path
from types import SimpleNamespace

from psychohistory.cognition import tracked_trial
from psychohistory.cognitive_rules import CARDS, infer, retrieve
from psychohistory.decision_conversation_api import create_conversation_root
from psychohistory.decision_query import CONFIRM, query_entry, replay_archive
from test_decision_query_cg03 import identity, operation, run_query

JOINT = '面试和搬家能一起做吗？面试费用200人民币，搬家费用300人民币，本月预算最多500人民币'


def test_source_and_recovery(tmp_path):
    hub = create_conversation_root(tmp_path)
    view = operation(hub, 'start', {'question': JOINT})
    assert view['semantic']['decision_query']['status'] == 'NEEDS_CONFIRMATION'
    view = operation(hub, 'turn', {**identity(view), 'text': CONFIRM})
    query = view['semantic']['decision_query']
    assert query['outcomes']['@joint'] == 'PASS'
    assert query['derivations'][-1]['rules'][0]['proof']['status'] == 'PROVED'
    assert not hub.records.root.exists()
    epoch = hub.records.grant()['epoch']
    saved = operation(hub, 'save', {**identity(view), 'epoch': epoch, 'save_confirmed': True})
    assert replay_archive(saved['decision_query_audit'], JOINT)['status'] == 'REPRODUCED'
    cold = create_conversation_root(tmp_path)
    audit = operation(cold, "audit_decision_query", dict(epoch=epoch, decision_id=saved["decision_id"],
                                                        revision=saved["revision"]))
    assert audit["outcomes"] == query["outcomes"] and audit["authority"] == "NONE"


def test_integer_reference():
    for limit in (59, 60, 61):
        for other in (0, 1, 30):
            for op in ('少于', '最多', '至少', '超过'):
                parts = ['甲需要1小时', f'乙耗时{other}分钟', f'本周时间{op}{limit}分钟']
                amount = 60 + other
                passes = {'少于': amount < limit, '最多': amount <= limit,
                          '至少': amount >= limit, '超过': amount > limit}[op]
                for seq in permutations(parts):
                    result = run_query('甲和乙能一起做吗？' + '，'.join(seq), CONFIRM)
                    assert result['outcomes']['@joint'] == ('PASS' if passes else 'FAIL')
                    assert result['candidates'][0]['checks']['@joint'][0]['total'] == [str(amount)] * 2


def test_uncertainty():
    for value in ('没有花200人民币', '花200元', '可能需要200人民币', '费用200人民币？', '费用200人民币，下月'):
        text = JOINT.replace('费用200人民币', value)
        assert not query_entry(text) or not run_query(text, CONFIRM).get('outcomes')
    assert run_query(JOINT, '暂不回答', CONFIRM)['status'] == 'UNKNOWN'
    assert run_query(JOINT, '撤回试算')['status'] == 'WITHDRAWN'
    result = run_query(JOINT.replace('200人民币', '200美元'), CONFIRM)
    assert result['outcomes'] == {'面试': 'UNKNOWN', '搬家': 'PASS', '@joint': 'UNKNOWN'}
    assert not result['derivations'][-1]['rules'][0]['method']


def test_cards():
    for card in CARDS:
        data = (Path(__file__).resolve().parents[3] / card.source).read_bytes()
        assert sha1(b'blob %d\0' % len(data) + data).hexdigest() == card.version
    assert retrieve(['硬约束', '耗时'])[0].key == 'C028'
    facts = [('closed', True, 'trial'), ('same_period', True, 'week'), ('same_unit', True, 'CNY')]
    assert infer(facts, mode='direct')['status'] == 'UNKNOWN'
    assert infer(facts, mode='forward') == infer(facts)
    assert infer(facts)['status'] == 'PROVED'
    assert infer(facts[:-1])['status'] == 'UNKNOWN'
    assert infer(facts, limit=1)['truncated']
    no = [('same_unit', False, 'USD')]
    assert infer(no, 'same_unit')['status'] == 'REFUTED'
    assert infer(facts + no, 'same_unit')['status'] == 'CONFLICT'
    assert infer(facts + no)['status'] == 'UNKNOWN'


def test_homonyms():
    tracked = SimpleNamespace(request=SimpleNamespace(tasks=[SimpleNamespace(id=k) for k in ('a', 'b')]),
                              funding_dependencies=(), proposal={'task_labels': {'a': '报名', 'b': '报名'}},
                              latest={'dependency_sha256': 'snapshot'})
    result, expense = tracked_trial('报名，假设另有支出5人民币', tracked)
    assert result['candidates'] == [['a', 'b']] and expense is None


def test_equivalence():
    from psychohistory.cognitive_rules import meaning
    left = '学习耗时2小时，学习是否可行？本周时间最多150分钟'
    right = '学习是否可行？本周时间最多150分钟，学习需要120分钟'
    def key(text):
        return meaning(run_query(text, CONFIRM)['semantic_ir'])
    assert key(left) == key(right)
    assert key(left) != key(right.replace('最多', '至少'))
    assert key(left) != key(right.replace('本周', '下周'))
