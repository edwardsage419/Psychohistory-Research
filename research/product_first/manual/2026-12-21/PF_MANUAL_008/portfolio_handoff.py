"""Read-only native-intent -> existing PF7 portfolio preview.
Explicit canonical mapping and user-owned resource basis required.
Never exposes raw commit-ready offer. No language-authorized mutation.
"""
from native_intent import analyze
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_query import _digest
from canonical_plan import need,Blocked,digest
from atomic_portfolio import Portfolio,load_registry

def live_check(hub,view):
    need(hub is not None,'live_native_host_required')
    current=invoke(hub,'decision_query',{k:view[k] for k in ('session_id','session_instance','revision')},release=True)
    need(_digest(current)==_digest(view['semantic']['decision_query']),'live_native_result_changed')

def suggest(view,portfolio,owner,token,confirmation,*,hub=None):
    a=analyze(view)
    out={'authority':'NONE','execution':False,'ledger_write':False,'status':'UNKNOWN','proposal':None}
    try:
        need(a['handoff_eligible'],'native_intent_not_ready');live_check(hub,view)
        need(isinstance(confirmation,dict) and confirmation.get('confirmed') is True,'explicit_mapping_confirmation_required')
        need(confirmation['source_binding_sha256']==a['source_binding_sha256'] and confirmation['owner']==owner,'stale_or_wrong_owner_source_binding')
        need(confirmation.get('scope')=='PLAN_MAXIMUM_NEW_OR_VERIFIED_COMPLETED' and isinstance(confirmation.get('evidence'),str) and bool(confirmation['evidence'].strip()),'explicit_demand_scope_required')
        v=portfolio.view(owner,token);s=v['state'];r=load_registry(s['registry'])
        need(v['generation']==confirmation['portfolio_generation'] and s['basis']==confirmation['basis'],'portfolio_changed_since_confirmation')
        need(s['account']==confirmation['account'] and s['calendar']==confirmation['calendar'],'canonical_resource_mismatch')
        need(s['registry']['owner']==owner,'owner_mismatch')
        frame=a['frame'];scale=frame.get('money_scale',1);mapping=confirmation['task_map'];selected=confirmation['selected']
        need(isinstance(mapping,dict) and set(mapping)==set(frame['costs']) and len(set(mapping.values()))==len(mapping),'explicit_unique_task_mapping_required')
        roots=set()
        for pid,rev in selected.items():
            p=r.plans.get(pid);need(p and p['rev']==rev and p['versions']==r.versions(p['options'].values()),'stale_plan_or_dependency')
            roots.update(p['options'].values())
        need(set(r.versions(roots))==set(mapping.values()),'selected_plan_canonical_closure_mismatch')
        for name,ref in mapping.items():
            r.active(ref,'task');t=r.tasks[ref];c,mins=frame['costs'][name]
            need(t['account']==s['account'] and t['calendar']==s['calendar'],'task_resource_mismatch')
            need(c*100%scale==0 and mins%s['block_minutes']==0,'unsupported_amount_or_block_granularity')
            need(all(x['cost']==c*100//scale and x['duration']*s['block_minutes']==mins for x in t['modes']),'native_demand_disagrees_with_confirmed_task')
            preds={mapping[b] for x,b in frame['edges'] if x==name}
            need(set(t['predecessors'])==preds,'native_and_canonical_dependencies_disagree')
        # The original sentence gives an aggregate maximum, not a verified opening balance.
        # All native caps still apply even when a larger confirmed balance exists.
        offer=portfolio.preview(owner,token,confirmation['bundle'],0,selected)
        live_check(hub,view);fresh=portfolio.view(owner,token)
        need(fresh['generation']==v['generation'] and fresh['head']==v['head'],'resource_basis_changed_during_preview')
        if offer['status']!='READY':
            return {**out,'status':offer['status'],'reason':offer.get('reason'),'source_binding':a['source_binding_sha256']}
        body=offer['body'];need(body['generation']==v['generation'] and body['state_hash']==digest(s),'portfolio_preview_binding_mismatch')
        required_minutes=sum((x['forecast']['end']-x['forecast']['start'])*s['block_minutes'] for x in body['items'].values())
        need(body['cash_cost']<=frame['limits'][0]*100//scale and required_minutes<=frame['limits'][1],'native_budget_or_time_cap_violation')
        named={ref:name for name,ref in mapping.items()}
        proposal={'cash_minor':body['cash_cost'],'required_minutes':required_minutes,'placements':[
            {'task':named[ref],**item['forecast']} for ref,item in sorted(body['items'].items())],
            'resource_binding':offer['sha256'],'native_binding':a['source_binding_sha256'],'basis':s['basis'],
            'generation':v['generation'],'already_observed_tasks':[named[ref] for ref in body['completed']]}
        return {**out,'status':'READ_ONLY_PORTFOLIO_PROPOSAL','proposal':proposal,
                'qualification':'DO_NOT_COMMIT_FROM_LANGUAGE_RESEARCH_BRIDGE'}
    except (Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return {**out,'reason':str(e)}

def feedback_suggest(view,portfolio,owner,token,confirmation,*,hub=None):
    """Compare native reported actual to a specific original PF7 frozen forecast.
    No automatic payment, task completion, or actual write, even with matching amount.
    """
    a=analyze(view);out={'status':'UNKNOWN','authority':'NONE','execution':False,'ledger_write':False}
    try:
        need(a['status']=='DESCRIPTIVE_FEEDBACK','no_native_descriptive_observation');live_check(hub,view)
        need(confirmation.get('confirmed') is True and confirmation['owner']==owner and a['source_binding_sha256']==confirmation['source_binding_sha256'],'explicit_current_observation_mapping_required')
        v=portfolio.view(owner,token);s=v['state'];need(v['generation']==confirmation['portfolio_generation'] and s['basis']==confirmation['basis'],'portfolio_changed')
        b=s['bundles'][confirmation['bundle']];history=[h for h in b['history'] if h['rev']==confirmation['forecast_revision']]
        need(len(history)==1,'exact_frozen_forecast_required')
        mapping=confirmation['task_map'];rows=[];seen=set();scale=a['frame'].get('money_scale',1)
        need(a['frame']['currency']=='CNY','unsupported_feedback_currency')
        for obs in a['observations']:
            ref=mapping[obs['subject']];d=obs['dimension'];key=(ref,d);need(key not in seen,'multiple_observations_require_reconciliation');seen.add(key)
            f=history[0]['binding']['items'][ref]['forecast']
            factor=100//scale if d==0 else 1;expected=f['cost'] if d==0 else (f['end']-f['start'])*s['block_minutes']
            need(obs['forecast']*factor==expected,'native_forecast_differs_from_frozen_record')
            actual=obs['observed']*factor;stored=s['actuals'].get(ref);stored_value=(stored['amount'] if d==0 else sum(stored['minutes'].values())) if stored else None
            rows.append({'task':ref,'dimension':'cash_minor' if d==0 else 'min','forecast':expected,'reported_actual':actual,'difference':actual-expected,
                         'stored_actual':stored_value,'requires_reconciliation':stored_value is not None and stored_value!=actual,'source':obs['receipt']})
        live_check(hub,view);need(portfolio.view(owner,token)['generation']==v['generation'],'resource_basis_changed_during_feedback')
        return {**out,'status':'DESCRIPTIVE_MATCH_ONLY','rows':rows,
                'required_before_actual_write':['explicit_receipt_and_observation_identity','verified_actual_time_and_completion_scope','resource_basis_reconciliation','separate_user_authorization_and_fresh_transaction'],
                'qualification':'NO_AUTOMATIC_ACTUAL_OR_COMPLETION'}
    except (Blocked,ValueError,KeyError,PermissionError,TypeError,IndexError) as e:return {**out,'reason':str(e)}
