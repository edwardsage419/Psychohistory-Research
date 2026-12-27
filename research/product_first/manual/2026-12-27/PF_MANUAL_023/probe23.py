from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from product23 import *
from cases23 import make
from intent23 import evaluate
from probe20 import ts,budget,win,account,request
from probe13 import host,start,turn,B,Q
from native_replay import binding
from gateway22 import Journal,MONTH_OPEN,ADVANCE,SAVE,RESERVE,NEW_SCOPE,port
from decision_history import REPORT,CORRECT,WITHDRAW
HERE=Path(__file__).parent

def st(a):return a['status']
def compact_native(v):
    return dict(question=v.get('summary',{}).get('question'),conclusion=v.get('summary',{}).get('conclusion'),
                calculation=v.get('result',{}).get('layers',{}).get('calculation'),phase=v.get('phase'))
def run():
    rows=[];dev=[]
    def check(name,cond,detail=None):
        rows.append(dict(id=name,pass_=bool(cond),detail=detail))
    for c in make():
        a=evaluate(c['turns']);matches=all(a.get(k)==v for k,v in c['expected'].items())
        # Every retained quantity must be the literal source substring.
        spans=[]
        def traverse(o):
            if isinstance(o,dict):
                if {'surface','turn','span'}<=set(o):
                    u,v=o['span'];spans.append(c['turns'][o['turn']][u:v]==o['surface'])
                for x in o.values():traverse(x)
            elif isinstance(o,list):
                for x in o:traverse(x)
        traverse(a.get('state'));ok=matches and all(spans)
        dev.append(dict(id=c['id'],domain=c['domain'],pass_=ok,expected=c['expected'],actual=a,evidence_spans=len(spans)))
    base=[]
    for c in json.loads((HERE/'public_cases.json').read_text())['cases']:
        with TemporaryDirectory() as d:
            h=host(d,[clock(ts(1,9))]);a=start(h,c['text']);b=turn(h,a,c['followup']['text'])
            base.append(dict(id=c['id'],first=compact_native(a),followup=compact_native(b)))
    with TemporaryDirectory() as d:
        t=[clock(ts(1))];h=host(d,t);j=Journal(Path(d)/'journal.sqlite')
        o='fixture';tok=j.grant(o,True);other=j.grant('other',True);owners={}
        g=ProductHistory(h,j,owns_session=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w)
        def snap():return j.view(o,tok)
        def act(q,method,action,owner=o,token=tok,digest=None):
            if 'challenge' not in q:return q
            return getattr(g,method)(owner,token,q['challenge'],digest or q['digest'],action)
        b=budget(cash=90000,time=240);ac=account(100000,0,'opening')
        w=win('jan-window',ts(1),ts(3,23),ac,[[ts(1,10),ts(1,15)]])
        a=act(g.month_review(o,tok,'open20',dict(budget=b,window=w)),'month_accept',MONTH_OPEN)
        check('open_month',st(a)=='MONTH_OPENED_RESEARCH_ONLY',a);assert st(a)=='MONTH_OPENED_RESEARCH_ONLY',a
        t[0]=clock(ts(1,9));a=act(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE)
        check('fresh_resource_basis',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        def save(rec,choice):
            v=start(h,B+Q);bb=binding(v);owners[bb['session_id'],bb['session_instance']]=o
            q=g.select_review(o,tok,rec,0,bb,choice,SAVE);a=act(q,'select_accept',SAVE)
            assert st(a)=='SAVED_FORECAST_ONLY',(q,a)
        save('a','甲');save('b','乙')
        def ent(r,name,k):return dict(record=r,revision=1,tasks={name:k},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
        sa=[ent('a','阅读','read')];sb=[ent('b','写作','write')]
        opts=[dict(id='读书',selection=sa),dict(id='写作',selection=sb),dict(id='一起',selection=sa+sb),dict(id='不存在',selection=[ent('missing','阅读','x')])]
        before=snap();v=g.compare_saved(o,tok,opts)
        check('native_option_groups_read_only',snap()==before and st(v)=='COMPARISON_ONLY' and v['selected'] is None,v)
        statuses=[r['status'] for r in v.get('rows',[])]
        check('native_individual_vs_joint',statuses==['FEASIBLE','FEASIBLE','INFEASIBLE','UNKNOWN'],statuses)
        assert len(statuses)==4,v
        joint=v['rows'][2];check('native_joint_time_shortfall',joint.get('caps',{}).get('time_shortfall')==60,joint)
        check('native_wrong_owner_denied',st(g.compare_saved('other',tok,opts))=='UNKNOWN' and snap()==before)
        view=g.progress(o,tok);check('read_only_resource_overview',st(view)=='PROGRESS_ONLY' and snap()==before,view)
        # Reserve only on a separate explicit action. No automatic selection.
        q=g.portfolio_review(o,tok,'reading',sa)
        check('native_reservation_preview_no_write',st(q)=='REVIEW_REQUIRED' and snap()==before,q.get('review'))
        a=act(q,'portfolio_accept',RESERVE);check('native_user_selected_reservation',st(a)=='RESEARCH_RESERVED_ONLY',a)
        assert st(a)=='RESEARCH_RESERVED_ONLY',a
        frozen=snap()['state']['records']['a']['versions'][0]['forecast_hash']
        # Native feedback independent of ledger reconciliation.
        t[0]=clock(ts(1,13))
        def feedback(prior,kind,values):
            return g.feedback_review(o,tok,'a',1,prior,kind,'report-a',values,ts(1,13),'synthetic self-report')
        vals=dict(minor=35000,minutes=150,score=None,score_metric=None)
        before=snap();q=feedback(0,'add',vals);a=act(q,'feedback_accept',REPORT)
        check('native_reported_feedback',st(a)=='SAVED_REPORTED_FEEDBACK_ONLY' and a['comparison']['cost_delta_minor']==-5000 and a['comparison']['time_delta_minutes']==-30 and a['comparison']['causal_effect'] is None,a)
        check('native_feedback_preserves_resources',before['state']['portfolio']==snap()['state']['portfolio'])
        vals['minutes']=160;a=act(feedback(1,'correct',vals),'feedback_accept',CORRECT)
        check('native_feedback_correction',st(a)=='SAVED_REPORTED_FEEDBACK_ONLY' and a['comparison']['time_delta_minutes']==-20,a)
        a=act(feedback(2,'withdraw',None),'feedback_accept',WITHDRAW)
        check('native_feedback_withdrawal',st(a)=='SAVED_REPORTED_FEEDBACK_ONLY' and a['comparison']['time_delta_minutes'] is None and snap()['state']['records']['a']['versions'][0]['forecast_hash']==frozen,a)
        # Natural-language retrospective permission, mismatch, owner and replay.
        f=json.loads((HERE/'public_cases.json').read_text())['cases'][2]['text']
        valid=[f,'允许保存上周记录，任务完成量仍未知。'];wrong=[f,'允许保存这周记录，任务完成量仍未知。']
        before=snap();a=g.ask(o,tok,[f]);check('natural_feedback_read_only',a['status']=='REVIEW_READY' and a['delta_minutes']==-120 and snap()==before,a)
        check('natural_feedback_no_implicit_save',st(g.retro_review(o,tok,'retro-unconsented',[f]))=='UNKNOWN' and snap()==before)
        check('natural_feedback_wrong_period_denied',st(g.retro_review(o,tok,'retro-wrong',wrong))=='UNKNOWN' and snap()==before)
        q=g.retro_review(o,tok,'retro-a',valid);check('natural_feedback_review_no_write',st(q)=='REVIEW_REQUIRED' and snap()==before,q.get('review'))
        check('natural_feedback_other_owner_denied',st(act(q,'retro_accept',SAVE_RETRO,'other',other))=='UNKNOWN' and snap()==before)
        check('natural_feedback_wrong_action_denied',st(act(q,'retro_accept','别的操作'))=='UNKNOWN' and snap()==before)
        a=act(q,'retro_accept',SAVE_RETRO);check('natural_feedback_authorized_save',st(a)=='SAVED_RETROSPECTIVE_ONLY' and a['result']['delta_minutes']==-120 and a['result']['prospectively_frozen'] is False and a['result']['learning_outcome'] is None,a)
        check('natural_feedback_ledger_unchanged',before['state']['portfolio']==snap()['state']['portfolio'])
        check('natural_feedback_replay_denied',st(act(q,'retro_accept',SAVE_RETRO))=='UNKNOWN')
        records=g.retrospective_records(o,tok);check('natural_feedback_readback',st(records)=='RECORDS_ONLY' and len(records['records'])==1 and 'ephemeral_turns' not in records['records']['retro-a']['value'],records)
        check('local_restart_readback',Journal(Path(d)/'journal.sqlite').view(o,tok)==snap())
        # A stale basis cannot be made current by comparing.
        stale=g.compare_saved(o,tok,[dict(id='写作',selection=sb)])
        check('stale_comparison_no_fake_success',st(stale)=='COMPARISON_ONLY' and stale['rows'][0]['status']=='UNKNOWN',stale)
    out=dict(public_development=dev,native_baseline=base,integration=rows)
    (HERE/'results23.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
    for domain in ('resources','planning','feedback'):
        r=[x for x in dev if x['domain']==domain];print(domain,sum(x['pass_'] for x in r),'/',len(r))
    print('integration',sum(x['pass_'] for x in rows),'/',len(rows))
    for r in rows:
        if not r['pass_']:print('FAIL',r['id'],str(r['detail'])[:1500])
    print('baseline',json.dumps(base,ensure_ascii=False,default=str)[:2400])
    assert all(x['pass_'] for x in dev+rows)
if __name__=='__main__':run()
