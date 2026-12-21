"""Public developer annotations and independently coded finite arithmetic reference.
No held-out cases, no user data, no API/device tests. Run with Python 3.12.
"""
from dataclasses import replace
from itertools import product
from pathlib import Path
from time import perf_counter
import json
from pf_contract import Anchor, Pool, Fact, Snapshot, FrozenPlan, Observation, evaluate, compare, consensus, feedback

CASH=Pool('self','fictional_cash','yuan_local:public_case','cash')
TIME=Pool('self','fictional_time','min','time')


def field(id,role,pool,bucket,low,high=None,*,plan=None,received=False,text=None,literal=None,unknown=False):
    high=None if unknown else low if high is None else high
    text=text if text is not None else f'{id} {role} {pool.unit} {bucket} [{low},{high}]'
    literal=literal if literal is not None else text
    return Fact(id,role,pool,bucket,low,high,Anchor.make(text,literal),plan=plan,verified_after_opening=received)


def assert_raises(fn):
    try: fn()
    except ValueError: return True
    return False


def public_cases():
    cases={p['id']:p for p in json.loads(Path(__file__).with_name('public_cases.json').read_text())['cases']}
    out={}
    t=cases['PF-R1']['text']; r=Snapshot((field('cash','opening',CASH,0,1000,text=t,literal='1000元可支配现金'),
       field('necessary','committed',CASH,0,300,text=t,literal='300元必要支出'),
       field('course','demand',CASH,0,450,plan='course',text=t,literal='450元的课程'),
       field('tool','demand',CASH,0,350,plan='tool',text=t,literal='350元的工具'),
       field('refund','pending',CASH,0,100,text=t,literal='100元退款没到账')),1)
    first=evaluate(r,['course','tool']); old=r.fingerprint
    new=replace(r.facts[3],low=250,high=250,version=1,anchor=Anchor.make(cases['PF-R1']['followup']['text'],'250元'))
    r2=r.change(old,'tool',new); second=evaluate(r2,['course','tool'])
    assert first['status']=='INSUFFICIENT' and first['rows'][0]['slack']==[-100,-100]
    assert second['status']=='FEASIBLE' and second['rows'][0]['slack']==[0,0]
    assert first['rows'][0]['excluded']==['refund'] and r.fingerprint==old and r2.fingerprint!=old
    out['PF-R1']={'initial':first,'alternatives':compare(r)['maximal_guaranteed_feasible'],'revision':second,'old_receipt_invalidated':first['fingerprint']!=r2.fingerprint}
    t=cases['PF-P1']['text']; p=Snapshot((field('week','capacity',TIME,0,600,text=t,literal='10小时'),
        field('existing','committed',TIME,0,180,text=t,literal='3小时'),
        field('program','demand',TIME,0,240,plan='program',text=t,literal='4小时'),
        field('english','demand',TIME,0,300,plan='english',text=t,literal='5小时')),1)
    f=evaluate(p,['program','english']); p2=p.change(p.fingerprint,'week',replace(p.facts[0],low=480,high=480,version=1,anchor=Anchor.make(cases['PF-P1']['followup']['text'],'8小时')))
    s=evaluate(p2,['program','english'])
    assert f['status']==s['status']=='INSUFFICIENT' and f['rows'][0]['slack']==[-120,-120] and s['rows'][0]['slack']==[-240,-240]
    out['PF-P1']={'initial':f,'alternatives':compare(p)['maximal_guaranteed_feasible'],'revision':s,'priority':'UNKNOWN'}
    t=cases['PF-F1']['text']; plan=FrozenPlan('program','last_week',360,Anchor.make(t,'6小时')); obs=Observation('program','last_week',240,Anchor.make(t,'4小时'))
    f=feedback(plan,obs)
    assert f['difference_minutes']==-120 and f['learning_outcome']=='UNKNOWN' and not f['ledger_write']
    out['PF-F1']={'feedback':f,'authorization_followup':'UNKNOWN_SCOPE: original observation last week; authorization says this week. No save; ask which record is authorized.', 'real_frozen_prediction_verified':False,'note':'retrospective user-reported plan; cannot count as prospective prediction'}
    return out,r,r2,p,p2


def independent_exact():
    """Direct cash prefix and time bucket reference; compare all selected plans.
    Fixed 2 buckets; one cash pool and one time pool; independently generated exact integers.
    Baseline checks cash at horizon end only and each selected plan separately.
    """
    total=0; errors=[]; baseline_false_safe=0; jointly_infeasible_individually_feasible=0; dist={}
    for opening,inflow,commit,a,b,tcap in product(range(3),range(3),range(2),range(3),range(3),range(3)):
        fs=(field('cash','opening',CASH,0,opening),field('later','received',CASH,1,inflow,received=True),
            field('commit','committed',CASH,0,commit),field('a_cash','demand',CASH,0,a,plan='A'),
            field('b_cash','demand',CASH,1,b,plan='B'),field('time','capacity',TIME,0,tcap),
            field('a_time','demand',TIME,0,a,plan='A'),field('b_time','demand',TIME,0,b,plan='B'))
        st=Snapshot(fs,2)
        for select in [('A',),('B',),('A','B')]:
            A=a if 'A' in select else 0; B=b if 'B' in select else 0
            # Direct independently written prefix equations (supply within bucket is usable).
            ok=(opening>=commit+A and opening+inflow>=commit+A+B and tcap>=A+B)
            exp='FEASIBLE' if ok else 'INSUFFICIENT'; got=evaluate(st,select)['status'];total+=1
            dist[got]=dist.get(got,0)+1
            if got!=exp: errors.append([opening,inflow,commit,a,b,tcap,select,got,exp])
            naive=all(opening+inflow>=commit+x and tcap>=x for x in ([a] if select==('A',) else [b] if select==('B',) else [a,b]))
            if naive and not ok: baseline_false_safe+=1
            if select==('A','B') and not ok and (opening>=commit+a and opening+inflow>=commit+a and tcap>=a) and (opening>=commit and opening+inflow>=commit+b and tcap>=b): jointly_infeasible_individually_feasible+=1
    return {'cases':total,'mismatches':errors,'distribution':dist,'naive_final_cash_and_separate_plan_false_safe':baseline_false_safe,
            'jointly_infeasible_both_individually_feasible':jointly_infeasible_individually_feasible}


def independent_intervals():
    """Brute force all integer realized amounts in small independent intervals.
    Candidate bound calculation classified against every joint realization.
    """
    intervals=((0,0),(0,1),(0,2),(1,1),(1,2),(2,2)); count=0; realizations=0; dist={}; errors=[]
    for A,B,C,D in product(intervals,repeat=4):
        opening,receipt,demand0,demand1=A,B,C,D
        s=Snapshot((field('cash','opening',CASH,0,*opening),field('later','received',CASH,1,*receipt,received=True),
            field('x','demand',CASH,0,*demand0,plan='X'),field('y','demand',CASH,1,*demand1,plan='Y')),2)
        verdicts=[x>=z and x+y>=z+w for x,y,z,w in product(*(range(lo,hi+1) for lo,hi in (A,B,C,D)))]
        exp='FEASIBLE' if all(verdicts) else 'INSUFFICIENT' if not any(verdicts) else 'UNKNOWN'
        actual=evaluate(s,['X','Y'])['status'];count+=1;realizations+=len(verdicts);dist[actual]=dist.get(actual,0)+1
        if actual!=exp: errors.append([A,B,C,D,actual,exp])
    return {'cases':count,'realizations':realizations,'mismatches':errors,'distribution':dist}


def guards(r,r2,p,p2):
    checks={}
    def ck(name,cond): checks[name]=bool(cond)
    ck('stale_revision_blocked',assert_raises(lambda:r2.change(r.fingerprint,'tool',replace(r2.facts[3],version=2))))
    ck('role_change_blocked',assert_raises(lambda:r.change(r.fingerprint,'tool',replace(r.facts[3],role='committed',plan=None,version=1))))
    ck('duplicate_identity_blocked',assert_raises(lambda:Snapshot(r.facts+(r.facts[1],),1)))
    ck('duplicate_opening_blocked',assert_raises(lambda:Snapshot(r.facts+(replace(r.facts[0],id='other'),),1)))
    ck('tamper_anchor_blocked',assert_raises(lambda:replace(r.facts[0],anchor=replace(r.facts[0].anchor,literal='other'))))
    ck('negative_amount_blocked',assert_raises(lambda:replace(r.facts[0],low=-1)))
    ck('boolean_amount_blocked',assert_raises(lambda:replace(r.facts[0],low=True)))
    ck('inverted_bounds_blocked',assert_raises(lambda:replace(r.facts[0],high=1)))
    ck('unknown_plan_blocked',assert_raises(lambda:evaluate(r,['nonexistent'])))
    ck('hypothesis_isolated',r.hypothetical().fingerprint!=r.fingerprint and evaluate(r.hypothetical(),['course'])['context']=='hypothesis' and not evaluate(r.hypothetical(),['course'])['ledger_write'])
    ck('world_empty_not_vacuous',consensus([],['course'])['status']=='CONFLICT')
    ck('different_interpretations_prompt',consensus([r,r2],['course','tool'])['status']=='UNKNOWN' and consensus([r,r2],['course','tool'])['clarification'] is not None)
    ck('same_result_no_prompt',consensus([p,p2],['program','english'])['status']=='INSUFFICIENT' and consensus([p,p2],['program','english'])['clarification'] is None)
    ck('no_invented_priority',compare(p)['chosen'] is None)
    ck('proper_subset_options',compare(p)['maximal_guaranteed_feasible']==[['english'],['program']])
    no_base=Snapshot((field('x','demand',CASH,0,50,plan='X'),),1)
    ck('missing_opening_unknown',evaluate(no_base,['X'])['status']=='UNKNOWN')
    USD=Pool('self','fictional_other','USD','cash'); separate=Snapshot((field('usd','opening',USD,0,100),field('yuan','demand',CASH,0,50,plan='Y')),1)
    ck('no_implicit_currency_conversion',evaluate(separate,['Y'])['status']=='UNKNOWN')
    other=Pool('other','fictional_cash',CASH.unit,'cash'); separate=Snapshot((field('foreign','opening',other,0,100),field('own','demand',CASH,0,50,plan='Y')),1)
    ck('no_cross_owner_pool',evaluate(separate,['Y'])['status']=='UNKNOWN')
    late=Snapshot((field('opening','opening',CASH,0,0),field('future','received',CASH,1,100,received=True),field('early','demand',CASH,0,100,plan='E')),2)
    ck('later_receipt_cannot_repair_past_shortfall',evaluate(late,['E'])['status']=='INSUFFICIENT')
    uncertain=Snapshot((field('opening','opening',CASH,0,0),field('uncertain','received',CASH,0,100),field('need','demand',CASH,0,50,plan='N')),1)
    ck('unverified_receipt_excluded',evaluate(uncertain,['N'])['status']=='INSUFFICIENT')
    later_time=Snapshot((field('cap','capacity',TIME,0,60),field('cap2','capacity',TIME,1,10),field('need','demand',TIME,1,20,plan='N')),2)
    ck('time_does_not_carry',evaluate(later_time,['N'])['status']=='INSUFFICIENT')
    unlimited=Snapshot((field('cap','capacity',TIME,0,0,unknown=True),field('need','demand',TIME,0,10,plan='N')),1)
    ck('unknown_upper_not_zero',evaluate(unlimited,['N'])['status']=='UNKNOWN')
    plan=FrozenPlan('X','w1',60,Anchor.make('计划60分钟','60分钟')); obs=Observation('X','w2',30,Anchor.make('实际30分钟','30分钟'))
    ck('feedback_period_mismatch',assert_raises(lambda:feedback(plan,obs)))
    fb=feedback(plan,replace(obs,period='w1'))
    ck('feedback_preserves_plan_unknown_outcomes',fb['planned_minutes']==60 and fb['difference_minutes']==-30 and fb['learning_outcome']=='UNKNOWN' and fb['causal_improvement']=='UNKNOWN' and fb['completed'] is None)
    ck('feedback_no_permission',fb['ledger_write'] is False and fb['authorization_required'] is True)
    ck('revision_does_not_write',evaluate(r2,['course','tool'])['ledger_write'] is False)
    return {'cases':len(checks),'pass':sum(checks.values()),'checks':checks}


if __name__=='__main__':
    start=perf_counter(); p,r,r2,t,t2=public_cases(); e=independent_exact(); i=independent_intervals(); g=guards(r,r2,t,t2)
    out={'classification':'PUBLIC_SYNTHETIC_MANUAL_ANNOTATION_MECHANISM_ONLY','public_cases':p,'exact':e,'interval':i,'guards':g,'elapsed_seconds':round(perf_counter()-start,4)}
    print(json.dumps(out,ensure_ascii=False,indent=2))
    assert not e['mismatches'] and not i['mismatches'] and g['pass']==g['cases']
