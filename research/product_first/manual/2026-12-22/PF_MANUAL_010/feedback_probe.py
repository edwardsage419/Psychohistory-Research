"""Public authored frozen forecast and reported actual comparison tests.
Synthetic structured freeze is performed outside the language bridge.
"""
from native_replay import *
from readback import Gateway,hashval
from probe import J,R,trial,start,turn,check,run
from handoff_probe import construct
from copy import deepcopy
from canonical_plan import digest
def main():
    rows=[]
    def ctl(name,ok,detail=None):rows.append(dict(name=name,match=bool(ok),detail=detail))
    with tempfile.TemporaryDirectory() as d:
        path=Path(d);rec=DecisionRecords(path/'native');h=ConversationHub(records=rec,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,22,2,tzinfo=UTC))
        g=Gateway(h);p,token=construct(path/'forecast.sqlite');owner='ownerA'
        # Explicit synthetic structured commit, before actual text enters host; no language commit.
        offer=p.preview(owner,token,'both',0,{'learning':1,'careerplan':1})
        p.commit(owner,token,offer,True);before=p.view(owner,token);frozen=deepcopy(before['state']['bundles']['both']['history'][0])
        v=start(h,J);v=turn(h,v,'学习最后花了45人民币，实际用了2小时')
        t=trial(g,v);b=binding(v)
        m={'tasks':{'学习':'learn'},'bundle':'both','forecast_revision':1,'basis':'basisA','account':'cashA','calendar':'calA',
           'scope':'COMPARE_REPORTED_ACTUAL_ONLY','evidence':'fictional explicit link to archived forecast'}
        def review(mapping=m,p=p,tok=token,b=b,t=t):return check(g.feedback_review(b,t['trial'],t['readback_sha256'],p,owner,tok,deepcopy(mapping)))
        def accept(r,p=p,tok=token,action=None,hash_=None,b=b):
            return check(g.feedback_accept(b,r['challenge'],r['readback_sha256'],hash_ or r['feedback_sha256'],action or r['action'],p,owner,tok))
        a=review();ctl('archived_record_exact_match',a['status']=='FEEDBACK_REVIEW_REQUIRED')
        ctl('expected_delta_cash_and_time',[x['difference'] for x in a['preview']['rows']]==[500,60])
        ctl('no_claim_observation_time_verified',a['preview']['actual_occurrence_timing_verified'] is False and a['preview']['archive_frozen'] is True)
        ctl('outcome_unknown',a['preview']['outcome']=='UNKNOWN')
        ctl('reject_settle_action',accept(a,action='确认已经支付')['status']=='UNKNOWN')
        ctl('reject_wrong_digest',accept(a,hash_='wrong')['status']=='UNKNOWN')
        for name,update in [
            ('no_task_mapping',{'tasks':{}}),('wrong_task_same_label',{'tasks':{'学习':'career'}}),
            ('wrong_forecast_revision',{'forecast_revision':2}),('wrong_bundle',{'bundle':'none'}),
            ('wrong_basis',{'basis':'other'}),('wrong_scope',{'scope':'SETTLE'}),
            ('wrong_account',{'account':'cashB'}),('wrong_calendar',{'calendar':'calB'}),('missing_evidence',{'evidence':''})]:
            z=review({**m,**update});ctl(name,z['status']=='UNKNOWN',z.get('reason'))
        a['preview']['rows'][0]['reported_actual']=99999
        ctl('client_cannot_replace_observation',accept(a,hash_=hashval({'mapping':a['mapping'],'preview':a['preview']}))['status']=='UNKNOWN')
        accepted=accept(a)
        ctl('approved_comparison_only',accepted['status']=='ARCHIVED_FORECAST_COMPARISON_ONLY' and [x['reported_actual'] for x in accepted['preview']['rows']]==[4500,120])
        ctl('feedback_challenge_single_use',accept(a)['status']=='UNKNOWN')
        ctl('no_actual_written',p.view(owner,token)==before and not before['state']['actuals'] and not rec.root.exists())
        # Earlier trial plan duration differs from archived record; never align by label.
        wrong=run(h,[R,'学习最后花了45人民币，实际用了3小时']);tw=trial(g,wrong)
        ctl('mismatched_planned_amount_or_duration',review(b=binding(wrong),t=tw)['status']=='UNKNOWN')
        retro=run(h,['我上周计划学习1小时，实际学习2小时，但没记录效果，帮我复盘一下']);tr=trial(g,retro)
        ctl('retrospective_not_prospective_record',review(b=binding(retro),t=tr)['status']=='UNKNOWN')
        a=review()
        # Separate structured resource change invalidates readback; no change by feedback bridge.
        p.advance(owner,token,before['generation'],4,True)
        ctl('resource_generation_invalidates_feedback',accept(a)['status']=='UNKNOWN')
        # Settle shared first and learning next by explicit research-only operations.
        now=p.view(owner,token);shared=now['state']['bundles']['both']['items']['shared']['forecast']
        p.settle(owner,token,now['generation'],'both',1,'shared',2500,{str(i):60 for i in range(shared['start'],shared['end'])},shared['start'],shared['end'],['fixture','prepare'],'prepare_seen','fictional separate actual',True,True)
        now=p.view(owner,token);learn=now['state']['bundles']['both']['items']['learn']['forecast']
        # Distinguish forecast bundle revision from later revision at settlement. Reconciliation required.
        p.settle(owner,token,now['generation'],'both',2,'learn',4100,{str(i):60 for i in range(learn['start'],learn['end'])},learn['start'],learn['end'],['fixture','learn'],'learn_seen','fictional separate actual',True,True)
        now=p.view(owner,token)
        a=review()
        ctl('stored_actual_requires_reconciliation',a['status']=='FEEDBACK_REVIEW_REQUIRED' and all(x['requires_reconciliation'] for x in a['preview']['rows']))
        valid=accept(a)
        ctl('feedback_does_not_overwrite_actual',valid['status']=='ARCHIVED_FORECAST_COMPARISON_ONLY' and p.view(owner,token)==now and now['state']['actuals']['learn']['amount']==4100)
        ctl('frozen_forecast_unchanged',now['state']['bundles']['both']['history'][0]==frozen and digest(frozen['binding'])==frozen['readback'])
        a=review();ctl('feedback_trial_revoke',g.revoke(b,t['trial'],t['readback_sha256']) and accept(a)['status']=='UNKNOWN')
    result=dict(classification='PUBLIC_AUTHOR_CONTROLS',count=len(rows),matches=sum(x['match'] for x in rows),rows=rows)
    Path(__file__).with_name('feedback_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
