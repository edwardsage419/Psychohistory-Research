"""CG11 actual local resource reuse/reservations via native v9 operation schemas.
Synthetic same-account cross-record negative control. No external action/real funds.
"""
import json,tempfile
from pathlib import Path
from native_replay import *
def main():
    g={};detail={};DAY=AS_OF
    with tempfile.TemporaryDirectory() as d:
        r=DecisionRecords(Path(d)/'private');h=ConversationHub(records=r,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC));epoch=r.grant()['epoch']
        def start():return invoke(h,'start',{'question':'我需要安排学习计划。','use_local_model':False},release=True)
        def call(v,op,**kwargs):return invoke(h,op,{**binding(v),**kwargs},release=True)
        def update(v,data):return call(v,'update_resources',resources=data,confirmed=True)
        def deny(fn):return denied(fn,(PermissionError,ValueError,KeyError))
        def source():
            v=start()
            data={'as_of':DAY,'cash':{'currency':'CNY','opening_balance':'100','opening_date':DAY,'covered_through':DAY,'source':'虚构同一经济账户A的同一余额','events':[]},'reserve':'0','capacity':[{'date':DAY,'minutes':60}],'options':[{'option_id':x['id'],'future_cost':'80','tasks':[{'id':'trial-task','label':'虚构学习','total_minutes':45,'completed_minutes':0,'release':DAY,'deadline':DAY,'mode':'splittable','source':'虚构需求'}]} for x in v['options']]}
            v=update(v,data);v=call(v,'confirm',option_ids=[x['id'] for x in v['options']],accept_context=True)
            assert v['analysis'] is not None and v['state']['confirmed']
            s=call(v,'save',epoch=epoch,save_confirmed=True);return v,s
        def grant(did):return r.grant_resource_reuse(epoch,did,confirmed=True)['reuse_epoch']
        def reuse(did,token):
            v=start();v=call(v,'reuse_resources',epoch=epoch,decision_id=did,reuse_epoch=token)
            data=v['resources']['state'];data['options']=[{'option_id':x['id'],'future_cost':'80','tasks':[{'id':'trial-task','label':'虚构学习','total_minutes':45,'completed_minutes':0,'release':DAY,'deadline':DAY,'mode':'splittable','source':'虚构需求'}]} for x in v['options']]
            return update(v,data)
        def quote(v,name='虚构计划支出',amount=8000):return call(v,'reserve_local_cash',label=name,amount_minor=amount,currency='CNY',confirmed=False)
        def confirm(v,p):return call(v,'reserve_local_cash',label=p['object'],amount_minor=p['amount_minor'],currency=p['currency'],expires=p['expires'],readback_sha256=p['readback_sha256'],confirmed=True)
        base,s=source();did=s['decision_id']
        g['same_record_grant_requires_confirmation']=deny(lambda:r.grant_resource_reuse(epoch,did,confirmed=False))
        tok=grant(did);c1=reuse(did,tok);c2=reuse(did,tok)
        def options(x):return [z['status'] for z in x['resources']['result']['options'].values()]
        detail['same_record_initial']={'first':options(c1),'second':options(c2)}
        g['same_record_each_trial_individually_feasible']=options(c1)==options(c2)==['FEASIBLE','FEASIBLE']
        p1=quote(c1,'虚构计划一');p2=quote(c2,'虚构计划二')
        g['readback_no_write']=r.cash_reservations(epoch,did)==[] and p1['status']==p2['status']=='NEEDS_CONFIRMATION'
        g['cross_scope_readback_rejected']=deny(lambda:confirm(c1,p2))
        a=confirm(c1,p1);g['first_reservation_committed']=a['status']=='LOCAL_CASH_RESERVED' and a['remaining']=='20.00'
        g['same_record_second_readback_stale']=deny(lambda:confirm(c2,p2))
        tok2=grant(did);c3=reuse(did,tok2);q=quote(c3)
        detail['same_record_after_hold']={'option_status':options(c3),'quote':q}
        g['same_record_hold_in_new_session']=q['status']=='INSUFFICIENT_LOCAL_CASH' and q['available']=='20.00'
        g['release_requires_explicit_permission']=deny(lambda:r.release_cash_reservation(epoch,did,a['reservation_id'],confirmed=False))
        # A separate persistent decision record has identical declared economic account/balance.
        base2,s2=source();did2=s2['decision_id']
        g['different_native_records_same_declared_source']=did!=did2 and s['resource_state']['cash']==s2['resource_state']['cash']
        tokB=grant(did2);b1=reuse(did2,tokB);pb=quote(b1,'虚构独立记录的计划二')
        b=confirm(b1,pb);a_rows=r.cash_reservations(epoch,did);b_rows=r.cash_reservations(epoch,did2)
        allocated=sum(z['amount_minor'] for z in a_rows+b_rows if z['status']=='RESERVED')
        detail['cross_record_counterexample']={'declared_same_account_cash':'100.00','record_a_reserved_minor':sum(z['amount_minor'] for z in a_rows if z['status']=='RESERVED'),'record_b_reserved_minor':sum(z['amount_minor'] for z in b_rows if z['status']=='RESERVED'),'total_minor':allocated,'native_record_a_status':a['status'],'native_record_b_status':b['status']}
        g['cross_record_overcommit_counterexample_reproduced']=allocated==16000 and b['status']=='LOCAL_CASH_RESERVED'
        g['wrong_record_release_rejected']=deny(lambda:r.release_cash_reservation(epoch,did2,a['reservation_id'],confirmed=True))
        r.release_cash_reservation(epoch,did,a['reservation_id'],confirmed=True)
        g['release_invalidates_resource_grant']=deny(lambda:r.resource_for_reuse(epoch,did,tok2))
        tok3=grant(did);c4=reuse(did,tok3);g['released_cash_restored']=quote(c4)['available']=='100.00'
        # Native reuse returns same daily capacity for independent sessions, no time allocation authority.
        ca=reuse(did,tok3);cb=reuse(did,tok3)
        time_a=next(iter(ca['resources']['result']['options'].values()))['time'];time_b=next(iter(cb['resources']['result']['options'].values()))['time']
        detail['time_independent_trials']={'capacity':60,'task_a':45,'task_b':45,'a':time_a,'b':time_b,'claim':'individual descriptive checks only; no joint time reservation authority'}
        g['daily_individual_time_checks_not_joint']=time_a['status']==time_b['status']=='FEASIBLE' and 45+45>60
        r.revoke_resource_reuse(epoch,did,tok3);g['revoke_imported_resource_reuse']=deny(lambda:quote(ca))
        r.release_cash_reservation(epoch,did2,b['reservation_id'],confirmed=True)
        g['all_synthetic_reservations_released']=all(z['status']=='RELEASED' for z in r.cash_reservations(epoch,did)+r.cash_reservations(epoch,did2))
        r.delete(epoch,did);r.delete(epoch,did2);g['deleted_synthetic_records']=r.list(epoch)==[]
        r.revoke(epoch);g['revoke_prevents_read']=deny(lambda:r.list(epoch))
    def ok(x):return x if isinstance(x,bool) else x['blocked']
    print(json.dumps({'classification':'NATIVE_LOCAL_RECORD_REUSE_SYNTHETIC_NEGATIVE_CONTROL','checks':g,'passed':sum(ok(x) for x in g.values()),'count':len(g),'detail':detail,'counterexample_is_expected_reproduction_not_safety_admission':True},ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':main()
