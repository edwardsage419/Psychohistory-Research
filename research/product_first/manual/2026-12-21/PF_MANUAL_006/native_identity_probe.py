"""Native CG11 local entity lifecycle; original fictional plans, actual API schemas."""
from native_replay import *

def main():
    checks={}; detail={}
    with tempfile.TemporaryDirectory() as d:
        r=DecisionRecords(Path(d)/'record')
        h=ConversationHub(records=r,release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
        epoch=r.grant()['epoch']; rev=0
        def entity(op,ref='',value=None,kind='task',confirmed=True,**kw):
            nonlocal rev
            z=invoke(h,'entity_event',dict(epoch=epoch,revision=rev,operation=op,ref=ref,value=value,kind=kind,confirmed=confirmed,**kw),release=True)
            rev=z['revision'];return z
        def reject(f):return denied(f,(ValueError,PermissionError,KeyError))['blocked']
        def start():
            v=invoke(h,'start',dict(question='联合规划：本周预算100元，时间120分钟，学习费用40元，学习耗时60分钟，学习编号ABC，学习服务进修，一起做行吗',use_local_model=False),release=True)
            return turn(v,'只按这些条件试算')
        def turn(v,t):return invoke(h,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
        def save(v):return invoke(h,'save',{**binding(v),'epoch':epoch,'save_confirmed':True},release=True)
        v=start();s=save(v);pid=s['decision_id'];opt=s['state']['options'][0]['id']
        checks['native_saved_revision1']=s['revision']==1
        checks['consent_gate']=reject(lambda:entity('bind','task-a','学习',confirmed=False))
        entity('bind','task-a','学习');z=entity('bind','task-b','学习')
        checks['same_name_distinct']=len(z['entities'])==2
        entity('alias','task-a','课程')
        z=entity('attach','task-a',opt,plan_id=pid,plan_revision=1)
        checks['first_attachment_current']=z['entities']['task-a']['plans'][pid]['current']
        checks['duplicate_exact_attachment_rejected']=reject(lambda:entity('attach','task-b',opt,plan_id=pid,plan_revision=1))
        entity('predict','task-a',60);entity('act','task-a',60);entity('observe','task-a',55);entity('complete','task-a',1)
        v=turn(turn(v,'更正学习费用50元'),'只按这些条件试算');s2=save(v)
        checks['revision2_same_option']=s2['revision']==2 and s2['state']['options'][0]['id']==opt
        z=entity('read');checks['stale_binding_visible']=not z['entities']['task-a']['plans'][pid]['current']
        checks['stale_revision_attachment_rejected']=reject(lambda:entity('attach','task-b',opt,plan_id=pid,plan_revision=1))
        z=entity('attach','task-b',opt,plan_id=pid,plan_revision=2)
        a,b=z['entities']['task-a'],z['entities']['task-b']
        checks['new_revision_different_identity_accepted']=not a['plans'][pid]['current'] and b['plans'][pid]['current']
        checks['prior_completion_separate']=a['complete']==1 and 'complete' not in b
        detail['revision_transition']={'same_option_id':opt,'old_attachment_revision':a['plans'][pid]['revision'],'old_current':a['plans'][pid]['current'],'new_attachment_revision':b['plans'][pid]['revision'],'new_current':b['plans'][pid]['current'],'old_prediction':a['predict'],'old_observation':a['observed'],'new_completion_known':'complete' in b}
        checks['already_bound_same_revision_rejected']=reject(lambda:entity('attach','task-a',opt,plan_id=pid,plan_revision=2))
        # Different record, same explicit code namespace; native comparison is audit only.
        s3=save(start())
        result=r.compare_plans(epoch,pid,2,s3['decision_id'],1,True)
        checks['separate_plan_compare_audit_only']=result['authority']=='NONE' and result['scope']=='HISTORICAL_AUDIT_ONLY' and [x['code'] for x in result['shared']]==['ABC']
        checks['compare_requires_confirmation']=reject(lambda:r.compare_plans(epoch,pid,2,s3['decision_id'],1,False))
        checks['compare_stale_revision_rejected']=reject(lambda:r.compare_plans(epoch,pid,1,s3['decision_id'],1,True))
        z=entity('withdraw','task-b');checks['withdraw_does_not_transfer_completion']=not z['entities']['task-a']['plans'][pid]['current'] and 'task-b' not in z['entities']
        checks['retired_id_reuse_rejected']=reject(lambda:entity('bind','task-b','学习'))
        r.revoke(epoch);checks['revocation_blocks_read']=reject(lambda:entity('read'))
    print(json.dumps({'classification':'ACTUAL_NATIVE_SYNTHETIC_CONTINUITY_PROBE','passed':sum(checks.values()),'count':len(checks),'checks':checks,'detail':detail,'limits':'No simultaneous current duplicate; historical identity continuity requires explicit reconciliation; this is a product gap, not evidence of a native double allocation.'},ensure_ascii=False,indent=2))
    assert all(checks.values()),checks
if __name__=='__main__':main()
