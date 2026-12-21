"""Generated public development vectors; independent question-impact arithmetic.
Every vector starts through native v9. No hidden data, no action or save.
"""
from native_replay import *
from native_intent import analyze
import random,time
from collections import Counter

def main():
    rng=random.Random(2026122108);rows=[];t0=time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        h=ConversationHub(records=DecisionRecords(Path(d)/'native'),release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        for kind in ('missing_time','missing_currency','approximate_cost','ambiguous_edit'):
            for i in range(32):
                money=rng.randint(30,140);minutes=rng.randint(30,240);c1=rng.randint(10,70);c2=rng.randint(10,70);t1=rng.randint(30,90);t2=rng.randint(30,90)
                unit='元' if kind=='missing_currency' else '人民币'
                val1=('约' if kind=='approximate_cost' else '')+str(c1)+unit
                tail=f'{c2}{unit}'+('' if kind=='missing_time' else f'和{t2}分钟')
                q=f'这周我有{money}{unit}和{minutes}分钟，学习要{val1}和{t1}分钟，求职要{tail}，这些事能不能一起做？'
                v=invoke(h,'start',{'question':q,'use_local_model':False},release=True)
                expected=None;expected_outcomes=None;need_question=True;expected_field=None
                if kind=='missing_time':
                    failed=c1+c2>money or t1>minutes;expected='INSUFFICIENT' if failed else 'NEEDS_CLARIFICATION';expected_field='time';need_question=not failed
                elif kind=='missing_currency':
                    failed=t1+t2>minutes;expected='INSUFFICIENT' if failed else 'NEEDS_CLARIFICATION';expected_field='cash';need_question=not failed
                elif kind=='approximate_cost':
                    failed=c2>money or t1+t2>minutes;expected='INSUFFICIENT' if failed else 'NEEDS_CLARIFICATION';expected_field='cash';need_question=not failed
                else:
                    replace=rng.randint(5,120);v=invoke(h,'turn',{**binding(v),'text':f'更正它费用{replace}人民币','use_local_model':False},release=True)
                    totals={'学习':[replace+c2,t1+t2],'求职':[replace+c1,t1+t2]}
                    expected_outcomes={n:'FAIL' if x[0]>money or x[1]>minutes else 'PASS' for n,x in totals.items()}
                    same=len(set(expected_outcomes.values()))==1;expected='CONDITIONAL_INVARIANT' if same else 'NEEDS_CLARIFICATION';need_question=not same
                a=analyze(v);match=a['status']==expected and bool(a['question'])==need_question and not a['handoff_eligible'] and not a['ledger_write'] and not a['execution']
                if expected_outcomes is not None:match=match and {x['subject']:x['joint'] for x in a.get('candidate_outcomes',[])}==expected_outcomes
                elif need_question:match=match and len(a['question_fields'])==1 and a['question_fields'][0]['dimension']==expected_field
                rows.append({'kind':kind,'id':i,'expected':expected,'actual':a['status'],'expected_question':need_question,'actual_question':bool(a.get('question')),'match':match,'reason':a.get('reason')})
                invoke(h,'end',binding(v),release=True)
    counts={}
    for r in rows:
        n=counts.setdefault(r['kind'],{'count':0,'match':0,'question':0,'no_question':0});n['count']+=1;n['match']+=r['match'];n['question']+=r['expected_question'];n['no_question']+=not r['expected_question']
    print(json.dumps({'classification':'PUBLIC_GENERATED_DECISION_IMPACT_ARITHMETIC','seed':2026122108,'count':len(rows),'matches':sum(x['match'] for x in rows),'counts':counts,'elapsed_seconds':round(time.perf_counter()-t0,3),'rows':rows},ensure_ascii=False,indent=2))
    assert all(x['match'] for x in rows)
if __name__=='__main__':main()
