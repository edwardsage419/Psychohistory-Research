"""Actual native CG11 host and pure blocker seam; synthetic confirmation only."""
import json,copy,tempfile
from pathlib import Path
from native_replay import *
from obligation_contract import offer,accept
from cross_week import project
R=Path(__file__).parent
def main():
    text=json.loads((R/'cases.json').read_text())['cases'][0]['texts'][0];g={};detail={}
    with tempfile.TemporaryDirectory() as d:
        records=DecisionRecords(Path(d)/'private');h=ConversationHub(records=records,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        def start(s):return invoke(h,'start',{'question':s,'use_local_model':False},release=True)
        def turn(v,s):return invoke(h,'turn',{**binding(v),'text':s,'use_local_model':False},release=True)
        v=start(text);p=offer(v,AS_OF);ids=[x['confirmation_id'] for x in p['items']];sig=p['offer_sha256']
        g['two_exact_bindings']=p['status']=='RESEARCH_CONFIRMATION_REQUIRED' and len(ids)==2
        g['distinct_periods']=p['items'][0]['period']!=p['items'][1]['period']
        g['source_values']={x['minutes'] for x in p['items']}=={120,180}
        g['consent_required']=accept(v,AS_OF,sig,ids,False)['status']=='REJECT'
        g['partial_confirmation_rejected']=accept(v,AS_OF,sig,ids[:1],True)['status']=='REJECT'
        g['duplicate_confirmation_rejected']=accept(v,AS_OF,sig,[ids[0],ids[0]],True)['status']=='REJECT'
        g['forged_offer_rejected']=accept(v,AS_OF,'0'*64,ids,True)['status']=='REJECT'
        g['different_session_rejected']=accept(start(text),AS_OF,sig,ids,True)['status']=='REJECT'
        g['midweek_scope_rejected']=offer(v,'2026-12-22')['status']=='UNAVAILABLE'
        g['different_week_rejected']=accept(v,'2026-12-28',sig,ids,True)['status']=='REJECT'
        a=accept(v,AS_OF,sig,ids,True);detail['mapping']=a
        g['exact_pure_native_mapping']=a['status']=='RESEARCH_MAPPING_VERIFIED' and len(a['native_before'])==2 and a['pure_native_after']==[]
        g['no_native_mutation']=a['native_host_mutated'] is False and a['ledger_write'] is False and len(v['semantic']['blocking_obligations'])==2 and v['analysis'] is None
        # Native confirmation cannot produce facts for the two generic unknown obligations.
        v1=invoke(h,'confirm',{**binding(v),'claim_ids':[],'option_ids':[x['id'] for x in v['options']],'accept_context':True},release=True)
        detail['native_confirmation']={'analysis':v1['analysis'],'confirmed':v1['state']['confirmed'],'blockers':v1['semantic']['blocking_obligations']}
        g['actual_host_still_blocked']=v1['analysis'] is None and not v1['state']['confirmed'] and len(v1['semantic']['blocking_obligations'])==2
        g['old_offer_after_native_confirm_stale']=accept(v1,AS_OF,sig,ids,True)['status']=='REJECT'
        epoch=records.grant()['epoch'];g['actual_native_save_rejected']=denied(lambda:invoke(h,'save',{**binding(v1),'epoch':epoch,'save_confirmed':True},release=True),(ValueError,PermissionError,KeyError))['blocked']
        g['no_record']=records.list(epoch)==[]
        v2=turn(v1,'工具下周价格改成150人民币。');g['revision_invalidates_offer']=accept(v2,AS_OF,sig,ids,True)['status']=='REJECT'
        p2=offer(v2,AS_OF);g['new_offer_recomputes']=p2['status']=='RESEARCH_CONFIRMATION_REQUIRED' and p2['offer_sha256']!=sig and project(v2,AS_OF)['status']=='FEASIBLE'
        g['extra_hard_obligation_rejected']=offer(start(text+'工具必须周二完成。'),AS_OF)['status']=='UNAVAILABLE'
        for name,change in [('tampered_source',lambda x:x['dialogue'][0].update(text=text+'还有未知底线')),('tampered_hard_reason',lambda x:x['semantic']['blocking_obligations'][0].update(reason='VERIFY_BOUND')),('tampered_quantity',lambda x:x['semantic']['proposals']['nodes'][0]['fields'][0].update(value='99999'))]:
            x=copy.deepcopy(v);change(x);g[name]=accept(x,AS_OF,sig,ids,True)['status']=='REJECT'
        v3=turn(v2,'撤回本次临时分析的授权。');g['withdrawal_invalidates']=offer(v3,AS_OF)['status']=='UNAVAILABLE'
        records.revoke(epoch)
    print(json.dumps({'classification':'SYNTHETIC_NATIVE_PURE_BLOCKER_SEAM_NOT_ENGINE_INTEGRATION','checks':g,'passed':sum(g.values()),'count':len(g),'detail':detail},ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':main()
