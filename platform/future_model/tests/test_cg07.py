"""Author regression. No real users, external services or action rights."""
from itertools import product
from types import SimpleNamespace
import pytest

from psychohistory.decision_conversation import _current_dialogue_sources, _verified_proposal_replacements
from psychohistory.decision_conversation_api import create_conversation_root
from psychohistory.decision_query import CONFIRM, RawTurn, replay, replay_archive
from test_decision_query_cg03 import identity, operation

Q = '本周预算100美元，时间3小时，练琴要30美元和2小时，够吗'
TWO = Q.replace('够吗','排练要50美元和1小时，够吗')


def trial(*texts, generation=0):
    rows = [RawTurn(t, 'a'*32, i+1, i, generation) for i,t in enumerate(texts)]
    return replay(rows, revision=len(rows))


def test_sources(monkeypatch):
    raw = RawTurn(Q, 'a'*32, 1, 0, 0)
    row = SimpleNamespace(instance=raw.session_instance, release=True, authority_generation=0,
                          semantic_turns=[dict(raw_turn=raw.describe())], dialogue=[dict(role='user',text=Q)])
    assert _current_dialogue_sources(row,1)
    monkeypatch.setattr('psychohistory.decision_conversation._provisional_revision_pairs',lambda _: [(None,None)])
    row.semantic_turns *= 2
    row.dialogue *= 2
    assert _current_dialogue_sources(row,1) is None
    with pytest.raises(ValueError,match='来源'):
        _verified_proposal_replacements(row,[])


def test_edits():
    for x,y,z in product((0,30,100), (0,1,2), (0,60,80)):
        r = trial(TWO, f'更正练琴费用为{x}美元', f'更正它耗时为{y}小时', f'更正另一个费用为{z}美元')
        assert r['totals'] == [x+z,60*y+60]
        assert r['semantic_ir']['frame']['costs'] == {'练琴':[x,60*y],'排练':[z,60]}
        assert r['outcomes']['@joint'] == ('PASS' if x+z <= 100 else 'FAIL')
    assert trial(TWO,'更正它费用为0美元')['status'] == 'UNKNOWN'
    assert trial(TWO,'假设时间为1小时','假设预算为0美元','返回父情景')['deficit'] == [0,120]
    assert trial(TWO,'假设时间为1小时','假设预算为0美元','退出全部假设')['deficit'] == [0,0]


def test_binding():
    a = trial(Q)
    for r in (trial(Q,generation=1), trial(Q,'更正练琴费用为30美元')):
        assert a['binding_sha256'] != r['binding_sha256']
        assert r['authority'] == 'NONE' and a['outcomes'] == r['outcomes']
    assert a['checks'][0]['unit'] == 'USD'
    assert a['checks'][0]['total'] == ['30','30']
    assert a['derivations'][0]['method']['units'][0] == 'USD'
    generic = Q.replace('美元','元')
    assert trial(generic)['local'] == {'time':'PASS'}
    assert trial(generic,'不知道').get('question') is None
    assert trial(generic,'币种是人民币')['status'] == 'INVARIANT'
    assert trial(Q.replace('30美元','30元'))['status'] == 'UNKNOWN'
    assert trial(Q, *['够吗，'*15]*5)['semantic_ir']['unexplored_from']


def test_cold_history(tmp_path):
    hub = create_conversation_root(tmp_path)
    epoch = hub.records.grant()['epoch']
    def save(question):
        view = operation(hub,'start',dict(question=question))
        assert view['semantic']['decision_query']['status'] == 'INVARIANT'
        payload = dict(**identity(view),epoch=epoch,save_confirmed=True)
        saved = operation(hub,'save',payload)
        assert replay_archive(saved['decision_query_audit'],question)['authority'] == 'NONE'
        return saved['decision_id']

    a = save(Q.replace('够吗','练琴编号PLAY，练琴服务学习，够吗'))
    b = save(Q.replace('本周','下月').replace('够吗','练琴编号PLAY，练琴服务演出，实际练琴费用为40美元，够吗'))
    backup = hub.records.export(epoch)
    hub.records._records.unlink()
    cold = create_conversation_root(tmp_path)
    assert cold.records.restore(epoch, backup, confirm=True)['mode'] == 'restored'
    params = dict(epoch=epoch,decision_id=a,revision=1,other_id=b,other_revision=1,confirmed=True)
    result = operation(cold,'compare_plan_history',params)
    assert result['authority'] == 'NONE'
    entry, = result['shared']
    assert entry['before']['period'] == '本周' and entry['after']['period'] == '下月'
    assert entry['before']['goals'] == ['目标:学习']
    assert entry['after']['observations'][0]['error'] == 10
    for bad in (dict(confirmed=False), dict(revision=2), dict(epoch=epoch+'0')):
        with pytest.raises((ValueError,PermissionError)):
            cold.records.compare_plans(**(params | bad))
    cold.records.delete(epoch,b)
    assert not cold.records.restore(epoch,backup)['eligible']


def test_unresolved_worlds():
    r = trial(TWO,'更正它费用为60美元')
    assert r['local'] == {'money':'UNKNOWN','time':'PASS'}
    assert len(r['semantic_ir']['alternatives']) == 2 and r['status'] == 'UNKNOWN'
    assert trial(Q,'更正练琴费用为120美元','撤回更正')['totals'] == [30,120]
    worlds = trial(Q,'如果加班且非休息则时间为1小时')['worlds']
    assert [w['facts'] for w in worlds if w['status']=='FAIL'] == [{'加班':True,'休息':False}]
    assert trial(Q,'如果加班则时间为1小时','如果加班则时间为2小时')['worlds'][1]['status'] == 'CONFLICT'
    assert trial(Q.replace('本周','2028-02-29'))['outcomes']['@joint'] == 'PASS'
    assert trial(Q.replace('本周','2027-02-29'))['status'] == 'UNKNOWN'


def test_time_pools():
    r = trial(Q.replace('，够吗','；') + Q.replace('本周','下周').replace('30美元','120美元'))
    assert r['local'] == {'本周':'PASS','下周':'FAIL'}
    left,right = r['semantic_ir']['windows']
    assert left['objects'][0]['id'] != right['objects'][0]['id']
    assert r['status'] == 'UNKNOWN'


def test_schedule_without_prefix():
    from psychohistory.decision_query import query_entry,archive_query
    text = ('预算最多300人民币。未来5天安排。第3天已占用。'
            '资料准备在第1到第2天安排，耗时2天，花费120人民币。'
            '面试在第3到第5天安排，耗时2天，花费105.50人民币，必须先完成资料准备。'
            '必须完成面试。另有未入账承诺支出20人民币。')
    assert query_entry(text)
    assert trial(text,CONFIRM)['schedule']['minimum_budget_minor'] == 24550
    audit = archive_query([RawTurn(t,'a'*32,i+1,i,0) for i,t in enumerate((text,CONFIRM))],2)
    assert replay_archive(audit,text)['status'] == 'REPRODUCED'
