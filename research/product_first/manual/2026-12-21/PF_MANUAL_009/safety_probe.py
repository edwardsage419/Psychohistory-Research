"""Adversarial public author controls plus independent exact arithmetic.
Freeze expectations in this source before execution. No independent holdout.
"""
from native_replay import *
from role_chart import propose
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
R='这周我有100人民币和4小时，学习要40人民币和2小时，求职要35人民币和1小时，这些事能不能一起做？'
BAD=[
 [R.replace('这周','下周'),'实际学习2小时'],
 [R,'学习费用改成45人民币，实际学习3小时'],
 [R,'实际学习3小时','够吗？'],
 [R,'学习费用改成45人民币','实际学习3小时'],
 ['我上周计划学习2小时，实际学习3小时，复盘一下','复盘一下'],
 [R,'求职实际花了35人民币，学习实际用时2小时，实际用了3小时'],
 [R.replace('这些事','如果这些事')],
 [R.replace('求职要','求职不用')],
 [R.replace('100人民币','100美元')],
 [R.replace('100人民币','100.001人民币')],
 [R.replace('100人民币','100到200人民币')],
 [R.replace('100人民币','负100人民币')],
 [R.replace('求职要','求职或者阅读要')],
 [R.replace('求职要','求职然后阅读要')],
 [R.replace('和4小时','和4小时，时间5小时')],
 [R.replace('求职要','学习要')],
 [R.replace('4小时','4小时，下周时间4小时')],
 [R.replace('35人民币','35人民币，另外有30人民币还没到账')],
]
def run(h,c):
    v=None
    for i,t in enumerate(c):
        v=invoke(h,'start',dict(question=t,use_local_model=False),release=True) if not i else invoke(h,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
    return v
def main():
    root=Path(__file__).parent;rows=[];arithmetic=[];tamper=[]
    with tempfile.TemporaryDirectory() as d:
        h=ConversationHub(records=DecisionRecords(Path(d)/'n'),release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        for c in BAD:
            a=propose(run(h,c));rows.append(dict(turns=c,status=a['status'],reason=a.get('reason'),matched=a['status']=='UNKNOWN'))
        v=run(h,[R])
        for kind in ('raw_sha','revision','instance','authority','actual_analysis','native_block','native_result','withdrawn','dialogue','claim'):
            w=deepcopy(v)
            if kind=='raw_sha':w['semantic']['turns'][0]['raw_turn']['raw_sha256']='0'*64
            elif kind=='revision':w['revision']+=1
            elif kind=='instance':w['session_instance']='other'
            elif kind=='authority':w['semantic']['turns'][0]['raw_turn']['authority_generation']=1
            elif kind=='actual_analysis':w['analysis']={'nontrial':True}
            elif kind=='native_block':w['semantic']['blocking_obligations']=['blocked']
            elif kind=='native_result':w['semantic']['decision_query']['status']='TAMPERED'
            elif kind=='withdrawn':w['temporary_analysis_withdrawn']=True
            elif kind=='dialogue':next(x for x in w['dialogue'] if x['role']=='user')['text']+='。'
            elif kind=='claim':w['claims']=[{'confirmed_at':'now'}]
            a=propose(w);tamper.append(dict(kind=kind,status=a['status'],reason=a.get('reason'),matched=a['status']=='UNKNOWN'))
        # Independently compute integer minor units and minutes from frozen inputs;
        # compare cash/time gap exactly including equal and zero boundaries.
        for cap in (0,25,50,100):
            for hours in (1,2,4):
                for cost in (0,25,50):
                    for mins in (30,60):
                        t=f'本周我手头只有{cap}人民币，还能挤出{hours}小时，想花{cost}人民币阅读{mins}分钟，再花25人民币写作60分钟，够吗？'
                        a=propose(run(h,[t]));expected={'cash':{'capacity':cap*100,'demand':(cost+25)*100,'gap':max((cost+25-cap)*100,0)},
                                   'time':{'capacity':hours*60,'demand':mins+60,'gap':max(mins+60-hours*60,0)}}
                        wanted='CANDIDATE_INSUFFICIENT' if any(x['gap'] for x in expected.values()) else 'CANDIDATE_FEASIBLE'
                        arithmetic.append(dict(input=t,expected=expected,actual=a.get('resources'),status=a['status'],matched=a['status']==wanted and a.get('resources')==expected))
        assert all(not a.get('ledger_write',False) for a in rows)
    result=dict(classification='PUBLIC_AUTHOR_STRESS_CONTROLS',semantic_controls=len(rows),semantic_matched=sum(r['matched'] for r in rows),
                tamper_controls=len(tamper),tamper_matched=sum(r['matched'] for r in tamper),arithmetic_controls=len(arithmetic),arithmetic_matched=sum(r['matched'] for r in arithmetic))
    (root/'safety_results.json').write_text(json.dumps(dict(result,semantic_rows=rows,tamper_rows=tamper,arithmetic_rows=arithmetic),ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2));print([r for r in rows+tamper+arithmetic if not r['matched']])
if __name__=='__main__':main()
