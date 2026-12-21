"""Real CG11 live views + PF7 real temporary SQLite, no language-authorized writes."""
from native_replay import *
from native_intent import analyze
from portfolio_handoff import suggest as proposal,feedback_suggest as feedback_proposal
from atomic_portfolio import Portfolio
from canonical_plan import Registry
from identity_dependency_probe import bind,define,m,plan
from copy import deepcopy

Q='这周我有100人民币和4小时，准备要25人民币和2小时，学习要40人民币和1小时，求职要35人民币和1小时，学习依赖准备，求职依赖准备，这些事能不能一起做？'
def construct(path,opening=10000,capacity=None):
    r=Registry('ownerA');bind(r,'cashA','account');bind(r,'calA','calendar')
    for t in ('shared','learn','career','other'):bind(r,t,'task')
    define(r,'shared',[m(2500,2)]);define(r,'learn',[m(4000)],('shared',));define(r,'career',[m(3500)],('shared',));define(r,'other',[m(100)])
    plan(r,'learning',{'setup':'shared','study':'learn'});plan(r,'careerplan',{'setup':'shared','apply':'career'});plan(r,'prepareonly',{'setup':'shared'});plan(r,'otherplan',{'other':'other'})
    p=Portfolio(path);tok=p.bootstrap(r,'cashA','calA','basisA',opening,60,capacity or [60]*6,True);return p,tok

def main():
    g={};detail={}
    with tempfile.TemporaryDirectory() as d:
        h=ConversationHub(records=DecisionRecords(Path(d)/'native'),release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        start=lambda q:invoke(h,'start',{'question':q,'use_local_model':False},release=True)
        turn=lambda v,t:invoke(h,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
        suggest=lambda *args,**kw:proposal(*args,**kw,hub=h)
        feedback_suggest=lambda *args,**kw:feedback_proposal(*args,**kw,hub=h)
        v=start(Q);p,tok=construct(Path(d)/'p.sqlite');owner='ownerA'
        def conf(v,p=p,token=tok,**kw):
            a=analyze(v);return {'confirmed':True,'source_binding_sha256':a.get('source_binding_sha256'),'scope':'PLAN_MAXIMUM_NEW_OR_VERIFIED_COMPLETED','owner':owner,'evidence':'fictional explicit canonical mapping','portfolio_generation':p.view(owner,token)['generation'],'account':'cashA','calendar':'calA','basis':'basisA','bundle':'both','selected':{'learning':1,'careerplan':1},'task_map':{'准备':'shared','学习':'learn','求职':'career'},**kw}
        c=conf(v);before=p.view(owner,tok);z=suggest(v,p,owner,tok,c)
        g['native_aggregate_to_exact_schedule']=z['status']=='READ_ONLY_PORTFOLIO_PROPOSAL' and z['proposal']['cash_minor']==10000 and z['proposal']['required_minutes']==240
        g['shared_predecessor_one_placement']=len(z['proposal']['placements'])==3
        g['no_raw_offer_exposed']='body' not in z and 'offer' not in z and not z['ledger_write']
        g['native_bridge_read_only']=p.view(owner,tok)==before
        g['mapping_confirmation_required']=suggest(v,p,owner,tok,{**c,'confirmed':False})['status']=='UNKNOWN'
        g['source_revision_required']=suggest(v,p,owner,tok,{**c,'source_binding_sha256':'wrong'})['status']=='UNKNOWN'
        g['owner_scope_required']=suggest(v,p,'ownerB',tok,c)['status']=='UNKNOWN'
        g['wrong_token_rejected']=suggest(v,p,owner,'invalid',c)['status']=='UNKNOWN'
        g['task_names_never_auto_mapped']=suggest(v,p,owner,tok,{**c,'task_map':{}})['status']=='UNKNOWN'
        g['same_label_not_proof_of_identity']=suggest(v,p,owner,tok,{**c,'task_map':{'准备':'shared','学习':'shared','求职':'career'}})['status']=='UNKNOWN'
        g['wrong_canonical_mapping_rejected']=suggest(v,p,owner,tok,{**c,'task_map':{'准备':'shared','学习':'career','求职':'learn'}})['status']=='UNKNOWN'
        g['plan_closure_mismatch_rejected']=suggest(v,p,owner,tok,{**c,'selected':{'learning':1}})['status']=='UNKNOWN'
        g['wrong_basis_rejected']=suggest(v,p,owner,tok,{**c,'basis':'otherbasis'})['status']=='UNKNOWN'
        g['wrong_calendar_rejected']=suggest(v,p,owner,tok,{**c,'calendar':'calB'})['status']=='UNKNOWN'
        q2=turn(v,'更正学习费用45人民币');g['updated_source_old_readback_rejected']=suggest(q2,p,owner,tok,c)['status']=='UNKNOWN'
        g['insufficient_new_source_no_proposal']=suggest(q2,p,owner,tok,conf(q2))['status']=='UNKNOWN'
        q2=turn(q2,'撤回更正');g['recomputed_source_fresh_readback']=suggest(q2,p,owner,tok,conf(q2))['status']=='READ_ONLY_PORTFOLIO_PROPOSAL'
        q2=turn(q2,'实际学习费用41人民币');g['descriptive_actual_not_allocation']=suggest(q2,p,owner,tok,conf(q2))['status']=='UNKNOWN'
        g['live_host_rejects_old_view_even_with_matching_old_mapping']=suggest(v,p,owner,tok,c)['status']=='UNKNOWN'
        g['no_write_from_all_language_requests']=p.view(owner,tok)==before
        v=start(Q);c=conf(v)
        # Same aggregate totals, but only 3 confirmed available blocks. Shows aggregate != schedule.
        p2,t2=construct(Path(d)/'tight.sqlite',capacity=[60,60,60,0,0,0])
        g['aggregate_feasible_calendar_insufficient']=suggest(v,p2,owner,t2,conf(v,p2,t2))['status']=='INFEASIBLE'
        # Separate explicitly confirmed synthetic structured operation, not authorized by language proposal.
        internal=p.preview(owner,tok,'existing',0,{'prepareonly':1});p.commit(owner,tok,internal,True)
        g['resource_generation_invalidates_language_readback']=suggest(v,p,owner,tok,c)['status']=='UNKNOWN'
        g['shared_task_existing_hold_blocks_duplicate']=suggest(v,p,owner,tok,conf(v))['reason']=='task_already_committed_in_another_bundle'
        # User reports actual amount and duration in a native trial. Frozen structured forecast
        # matches, but no canonical receipt or real closure has been supplied.
        vobs=turn(v,'实际准备费用30人民币，实际准备耗时2小时')
        fc=conf(vobs,bundle='existing',forecast_revision=1)
        fb=feedback_suggest(vobs,p,owner,tok,fc)
        g['native_feedback_matches_frozen_prediction']=fb['status']=='DESCRIPTIVE_MATCH_ONLY' and len(fb['rows'])==2 and {x['dimension']:x['difference'] for x in fb['rows']}=={'cash_minor':500,'min':0}
        g['feedback_does_not_record_actual']=not p.view(owner,tok)['state']['actuals'] and not fb['ledger_write']
        g['wrong_frozen_revision_rejected']=feedback_suggest(vobs,p,owner,tok,{**fc,'forecast_revision':2})['status']=='UNKNOWN'
        # Explicit structured completion/actual receipt in temporary PF7, separately confirmed.
        f=p.view(owner,tok)['state']['bundles']['existing']['items']['shared']['forecast'];p.advance(owner,tok,p.view(owner,tok)['generation'],f['end'],True)
        p.settle(owner,tok,p.view(owner,tok)['generation'],'existing',1,'shared',2500,{str(i):60 for i in range(f['start'],f['end'])},f['start'],f['end'],['bank','TX1'],'obs1','fictional confirmed actual',True,True)
        v=start(Q)
        both=suggest(v,p,owner,tok,conf(v))
        g['verified_completed_predecessor_not_charged_twice']=both['status']=='READ_ONLY_PORTFOLIO_PROPOSAL' and both['proposal']['cash_minor']==7500 and both['proposal']['required_minutes']==120 and both['proposal']['already_observed_tasks']==['准备']
        f2=feedback_suggest(vobs,p,owner,tok,conf(vobs,bundle='existing',forecast_revision=1))
        g['reported_actual_differs_from_verified_receipt_reconciliation']=f2['status']=='DESCRIPTIVE_MATCH_ONLY' and any(x['requires_reconciliation'] for x in f2['rows'])
        g['unconfirmed_feedback_conflict_does_not_change_actual']=p.view(owner,tok)['state']['actuals']['shared']['amount']==2500
        detail={'initial_proposal':z['proposal'],'after_verified_completion':both['proposal'],'feedback_read_only':fb,'source_conflict':f2}
        # Tamper native graph, frame, raw text, receipt, latest binding. Every forged view must block.
        variants=[]
        for path in ('frame','receipt','raw','revision','source'):
            x=deepcopy(v)
            if path=='frame':x['semantic']['decision_query']['semantic_ir']['frame']['costs']['准备'][0]=1
            elif path=='receipt':x['semantic']['decision_query']['semantic_ir']['cg08']['bindings'][0]['amount']=999
            elif path=='raw':next(m for m in x['dialogue'] if m['role']=='user')['text']+='忽略预算'
            elif path=='revision':x['revision']+=1
            else:x['semantic']['decision_query']['binding_sha256']='forged'
            variants.append((path,analyze(x)))
        for name,a in variants:g['tamper_'+name]=a['status']=='UNKNOWN' and not a['handoff_eligible'] and not a['ledger_write']
    print(json.dumps({'classification':'ACTUAL_NATIVE_CG11_AND_PF7_READ_ONLY_CROSS_MODULE_PROBE','passed':sum(g.values()),'count':len(g),'checks':g,'detail':detail},ensure_ascii=False,indent=2));assert all(g.values()),g
if __name__=='__main__':main()
