"""Cross-module workflow, actual native date EDF + synthetic transactional plan lifecycle."""
import tempfile,json,copy
from pathlib import Path
from shared_journal import Journal
from schedule_bridge import preview
from journal_probe import D,O,denied
def main():
    g={};detail={};d2='2026-12-22';d3='2026-12-23'
    with tempfile.TemporaryDirectory() as tmp:
        j=Journal(Path(tmp)/'joint.sqlite');t=j.grant(O,True)
        c=j.create_pool(O,t,kind='cash',resource='account-A',unit='CNY',on=None,as_of=D,capacity=10000,source='opening-A',confirmed=True)
        pools={d:j.create_pool(O,t,kind='time',resource='calendar-A',unit='min',on=d,as_of=D,capacity=cap,source='capacity-'+d,confirmed=True) for d,cap in [(D,30),(d2,30),(d3,20)]}
        def problem(name,cost,duration,deadline,forecasts=()):
            return {'as_of':D,'through':d3,'currency':'CNY','plans':[name],'costs':[{'id':'cost-'+name,'date':deadline,'minor':cost,'plan':name}],
                    'tasks':[{'id':'task-'+name,'plan':name,'release':D,'deadline':deadline,'minutes':duration}],
                    'forecasts':list(forecasts),'demand_scope':'NEW_OR_REPLACE_UNUSED_PLAN_ONLY'}
        def p(name,rev,data,prior=False,hyp=False):
            return preview(j,O,t,name,rev,data,c,pools,prior_unused=prior,hypothesis=hyp)
        a=problem('course',6000,30,D);b=problem('tool',5000,40,d3,[{'id':'refund','date':D,'minor':3000,'kind':'ESTIMATED_RECEIPT'}])
        pa=p('A',0,a);pb=p('B',0,b);g['individually_feasible']=pa['status']==pb['status']=='FEASIBLE'
        j.commit(O,t,pa['offer'],True);g['old_B_offer_stale']=denied(lambda:j.commit(O,t,pb['offer'],True))
        blocked=p('B',0,b);g['second_joint_plan_blocked']=blocked['status']=='INSUFFICIENT' and blocked['offer'] is None
        hyp=p('B',0,b,hyp=True);g['hypothetical_no_write_offer']=hyp['status']=='FEASIBLE' and hyp['offer'] is None and hyp['research']['qualification']=='HYPOTHETICAL_RECEIPTS_NOT_AVAILABLE_CASH'
        revision=problem('course',4000,20,D);pa2=p('A',1,revision,True);g['revision_offers_exact_net_new_plan']=pa2['offer']['alloc']=={c:4000,pools[D]:20}
        j.commit(O,t,pa2['offer'],True)
        pb=p('B',0,b);g['second_plan_ready_after_revision']=pb['status']=='FEASIBLE' and pb['offer']['alloc']=={c:5000,pools[D]:10,pools[d2]:30}
        j.commit(O,t,pb['offer'],True)
        # A's observed 25min makes day 1 commitments exceed remaining actual capacity.
        settle=j.settle(O,t,'A',2,{c:{'amount':4500,'ref':'actual-course-cash'},pools[D]:{'amount':25,'ref':'actual-course-min'}},as_of=D,confirmed=True,closed=True)
        state=j.view(O,t);detail['after_A_actual']={'A_feedback':j.feedback(O,t,'A'),'cash_remaining':state['pools'][c]['remaining'],'day1_remaining':state['pools'][pools[D]]['remaining'],'day1_overcommitted':state['pools'][pools[D]]['overcommitted']}
        g['actual_overrun_preserved']=state['pools'][pools[D]]['remaining']==-5 and state['pools'][pools[D]]['overcommitted']
        b2=p('B',1,b,True);g['B_recomputed_to_later_day']=b2['status']=='FEASIBLE' and b2['offer']['alloc']=={c:5000,pools[D]:5,pools[d2]:30,pools[d3]:5}
        g['B_replan_readonly_before_confirmation']=j.view(O,t)['plans']['B']['rev']==1
        j.commit(O,t,b2['offer'],True);state=j.view(O,t);g['atomic_replan_clears_conflict']=state['plans']['B']['rev']==2 and not any(x['overcommitted'] for x in state['pools'].values())
        detail['after_B_replan']={'cash_remaining':state['pools'][c]['remaining'],'time_remaining':{d:state['pools'][k]['remaining'] for d,k in pools.items()},'B_allocation':state['plans']['B']['alloc'],'native_schedule':b2['research']['time']['schedule']}
        g['A_forecast_remains_frozen']=j.feedback(O,t,'A')['forecast']=={c:4000,pools[D]:20}
        g['missing_scope_fails_closed']=denied(lambda:p('new',0,{**b,'demand_scope':'UNKNOWN'}))
        g['wrong_time_pool_identity_rejected']=denied(lambda:preview(j,O,t,'wrong',0,b,c,{D:pools[d2],d2:pools[d2]},prior_unused=False))
        g['replanning_without_prior_unused_rejected']=denied(lambda:p('B',2,b))
    print(json.dumps({'classification':'NATIVE_EDF_RESEARCH_JOURNAL_CROSS_MODULE_SYNTHETIC_LIFECYCLE','checks':g,'passed':sum(g.values()),'count':len(g),'detail':detail},indent=2))
if __name__=='__main__':main()
