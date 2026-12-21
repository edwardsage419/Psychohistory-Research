"""Native CG11 revision-CAS race with explicit synthetic receipt gate.
Threads share one server-owned conversation, independent trials. No durable writes.
"""
from native_replay import *
from receipt_gate import preflight
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json,random,time
def main():
    rows=[];rng=random.Random(41222)
    for kind in ('same_receipt','distinct_receipts'):
        for run in range(12):
            h=ConversationHub(release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
            v=invoke(h,'start',{'question':'我需要安排学习计划。','use_local_model':False},release=True)
            data={'as_of':AS_OF,'cash':{'currency':'CNY','opening_balance':'100','opening_date':AS_OF,'covered_through':AS_OF,'source':'fictional opening','events':[{'id':'prior-pay','kind':'actual_expense','amount':'100','date':'2026-12-20','source':'receipt:sandbox:pay001'}]},'reserve':'0','options':[{'option_id':x['id'],'future_cost':'180'} for x in v['options']]}
            v=invoke(h,'update_resources',{**binding(v),'resources':data,'confirmed':True},release=True)
            kwargs={'currency':'CNY','issuer':'sandbox','reference':'refund001','kind':'actual_refund','amount':'40','event_date':AS_OF,'refund_of':'prior-pay','identity_confirmed':True,'event_confirmed':True}
            kw=[kwargs,{**kwargs,'reference':'refund002' if kind=='distinct_receipts' else 'refund001'}]
            offers=[preflight(v,AS_OF,**x) for x in kw];assert all(p['status']=='READY_FOR_EXPLICIT_NATIVE_OPERATION' for p in offers)
            barrier=Barrier(2);delays=[rng.uniform(0,0.003),rng.uniform(0,0.003)]
            def worker(i):
                barrier.wait();time.sleep(delays[i])
                try:return i,invoke(h,'record_cash_event',offers[i]['payload'],release=True),None
                except (ValueError,PermissionError,KeyError) as e:return i,None,str(e)
            with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(worker,(0,1)))
            winners=[(i,x) for i,x,error in out if x is not None];losers=[i for i,x,error in out if x is None]
            if len(winners)==1:
                win,latest=winners[0];lose=losers[0];retry=preflight(latest,AS_OF,**kw[lose]);before=latest['resources']['result']['cash']['balance']
                if kind=='same_receipt':final=latest;ok=retry['status']=='ALREADY_RECORDED' and before=='140.00'
                else:
                    final=invoke(h,'record_cash_event',retry['payload'],release=True) if retry['status']=='READY_FOR_EXPLICIT_NATIVE_OPERATION' else latest
                    ok=retry['status']=='READY_FOR_EXPLICIT_NATIVE_OPERATION' and before=='140.00' and final['resources']['result']['cash']['balance']=='180.00'
                rows.append({'kind':kind,'run':run,'winner':win,'loser':lose,'retry':retry['status'],'balance_before_retry':before,'final_balance':final['resources']['result']['cash']['balance'],'pass':ok})
            else:rows.append({'kind':kind,'run':run,'winners':len(winners),'pass':False})
    print(json.dumps({'classification':'NATIVE_CONVERSATION_REVISION_RACE_NOT_FULL_INTERLEAVING_PROOF','tests':len(rows),'passed':sum(x['pass'] for x in rows),'rows':rows},indent=2))
if __name__=='__main__':main()
