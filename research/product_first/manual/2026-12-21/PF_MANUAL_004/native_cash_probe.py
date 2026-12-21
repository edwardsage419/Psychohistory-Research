"""Native CG11 operation tests; one deliberate duplicate economic receipt vulnerability.
All source labels and monies fictional; no real records persisted."""
import json,tempfile,copy
from pathlib import Path
from native_replay import *
from receipt_gate import preflight,current
DAY=AS_OF;OLD='2026-12-20'
def main():
    g={};detail={}
    with tempfile.TemporaryDirectory() as d:
        records=DecisionRecords(Path(d)/'private');hub=ConversationHub(records=records,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        def start():return invoke(hub,'start',{'question':'我需要安排学习计划。','use_local_model':False},release=True)
        def update(v,data,confirmed=True):return invoke(hub,'update_resources',{**binding(v),'resources':data,'confirmed':confirmed},release=True)
        def record(v,e,confirmed=True,corrects=None):return invoke(hub,'record_cash_event',{**binding(v),'event':e,'confirmed':confirmed,'corrects':corrects},release=True)
        def deny(fn):return denied(fn,(PermissionError,ValueError,KeyError))
        def cash(v):return v['resources']['result']['cash']
        def statuses(v):return [v['resources']['result']['options'][x['id']]['status'] for x in v['options']]
        def resource(v,basis='opening',prior_source='receipt:sandbox:pay001'):
            c={'currency':'CNY','opening_balance':'100','covered_through':DAY,'source':'虚构期初','events':[{'id':'prior-pay','kind':'actual_expense','amount':'100','date':OLD,'source':prior_source},{'id':'pending-refund','kind':'estimated_refund','amount':'50','date':DAY,'source':'虚构预期退款','refund_of':'prior-pay'}]}
            c['opening_date' if basis=='opening' else 'balance_includes_through']=DAY
            return {'as_of':DAY,'cash':c,'reserve':'0','options':[{'option_id':x['id'],'future_cost':cost} for x,cost in zip(v['options'],('120','180'),strict=True)]}
        v=start();d0=resource(v)
        g['resource_confirmation_required']=deny(lambda:update(v,d0,False))
        v=update(v,d0);detail['initial']={'cash':cash(v),'options':statuses(v)}
        g['pending_excluded']=cash(v)['balance']=='100.00' and statuses(v)==['INFEASIBLE','INFEASIBLE']
        kwargs={'currency':'CNY','issuer':'sandbox','reference':'refund001','kind':'actual_refund','amount':'50','event_date':DAY,'refund_of':'prior-pay','identity_confirmed':True,'event_confirmed':True}
        p=preflight(v,DAY,**kwargs);g['identity_gate_ready']=p['status']=='READY_FOR_EXPLICIT_NATIVE_OPERATION' and current(p,v,DAY,kwargs)
        e=p['payload']['event']
        g['native_explicit_transaction_confirmation']=deny(lambda:record(v,e,False))
        g['native_reject_estimated_as_transaction']=deny(lambda:record(v,{**e,'kind':'estimated_refund'}))
        g['native_reject_future_actual']=deny(lambda:record(v,{**e,'date':'2026-12-22'}))
        g['native_reject_missing_refund_link']=deny(lambda:record(v,{**e,'refund_of':None}))
        g['native_reject_overrefund']=deny(lambda:record(v,{**e,'amount':'101'}))
        v1=invoke(hub,'record_cash_event',p['payload'],release=True);detail['actual_once']={'cash':cash(v1),'options':statuses(v1)}
        g['actual_refund_counts_once']=cash(v1)['balance']=='150.00' and statuses(v1)==['FEASIBLE','INFEASIBLE']
        g['old_preflight_stale']=not current(p,v1,DAY,kwargs)
        g['native_old_revision_rejected']=deny(lambda:record(v,e))
        g['native_duplicate_id_rejected']=deny(lambda:record(v1,e))
        g['economic_retry_idempotent']=preflight(v1,DAY,**kwargs)['status']=='ALREADY_RECORDED'
        g['changed_amount_requires_correction']=preflight(v1,DAY,**{**kwargs,'amount':'40'})['status']=='REJECT'
        g['wrong_currency_rejected']=preflight(v1,DAY,**{**kwargs,'currency':'USD'})['status']=='REJECT'
        g['identity_confirmation_required']=preflight(v1,DAY,**{**kwargs,'identity_confirmed':False})['status']=='REJECT'
        g['actual_event_confirmation_required']=preflight(v1,DAY,**{**kwargs,'event_confirmed':False})['status']=='REJECT'
        g['noncanonical_issuer_rejected']=preflight(v1,DAY,**{**kwargs,'issuer':'Sandbox'})['status']=='REJECT'
        g['missing_reference_rejected']=preflight(v1,DAY,**{**kwargs,'reference':''})['status']=='REJECT'
        # Native duplicate economic identity with *different* transaction ID: deliberate negative control.
        duplicate={**e,'id':'different-native-id'}
        v_bad=record(v1,duplicate);detail['native_duplicate_economic_identity_counterexample']={'cash':cash(v_bad),'options':statuses(v_bad),'event_source':e['source'],'ids':[e['id'],duplicate['id']]}
        g['counterexample_reproduced']=cash(v_bad)['balance']=='200.00' and statuses(v_bad)==['FEASIBLE','FEASIBLE']
        g['research_gate_detects_preexisting_collision']=preflight(v_bad,DAY,**{**kwargs,'reference':'refund002','amount':'1'})['status']=='REJECT'
        # Separate clean session for correction; no repairing or disguising the deliberate bad trial.
        v=start();v=update(v,resource(v));p=preflight(v,DAY,**kwargs);v=invoke(hub,'record_cash_event',p['payload'],release=True)
        cp=preflight(v,DAY,**{**kwargs,'amount':'40','corrects':e['id']})
        g['correction_ready']=cp['status']=='READY_FOR_EXPLICIT_NATIVE_OPERATION'
        v2=invoke(hub,'record_cash_event',cp['payload'],release=True)
        detail['corrected']={'cash':cash(v2),'options':statuses(v2)}
        g['correction_not_addition']=cash(v2)['balance']=='140.00' and len(cash(v2)['applied_event_ids'])==1
        g['correction_kind_date_binding']=preflight(v2,DAY,**{**kwargs,'amount':'40','event_date':OLD,'corrects':e['id']})['status']=='REJECT'
        altered=copy.deepcopy(v2['resources']['state']);altered['cash']['events']=[x for x in altered['cash']['events'] if x['id']!=e['id']]
        g['native_actual_not_erasable']=deny(lambda:update(v2,altered))
        altered=copy.deepcopy(v2['resources']['state']);altered['cash']['opening_balance']='200'
        g['native_same_day_basis_not_overwritable']=deny(lambda:update(v2,altered))
        # Current balance already includes positive actual receipt for the day, never apply it twice.
        c=start();state=resource(c,basis='closing');state['cash']['opening_balance']='150'
        state['cash']['events'].append(e);c=update(c,state)
        detail['reflected_receipt']={'cash':cash(c),'options':statuses(c)}
        g['reflected_receipt_not_reapplied']=cash(c)['balance']=='150.00' and cash(c)['applied_event_ids']==[]
        # Unknown identity on previously confirmed transactions precludes safe identity dedup.
        c=start();c=update(c,resource(c,prior_source='自由文字，无法证明交易身份'))
        g['unresolved_existing_source_fails_closed']=preflight(c,DAY,**kwargs)['status']=='REJECT'
        g['no_record_storage']=not records.root.exists()
    def ok(x):return x if isinstance(x,bool) else x['blocked']
    print(json.dumps({'classification':'ACTUAL_NATIVE_V9_OPERATION_PLUS_RESEARCH_PREFLIGHT_SYNTHETIC','checks':g,'passed':sum(ok(x) for x in g.values()),'count':len(g),'detail':detail,'native_economic_identity_defect_is_expected_negative_control':True},ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':main()
