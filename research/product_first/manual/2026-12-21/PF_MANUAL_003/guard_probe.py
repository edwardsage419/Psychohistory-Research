"""Post-development stress probes using server view from actual native host.
Some views deliberately tampered in memory; no claim pretends these were live requests.
"""
import json,copy
from pathlib import Path
from native_replay import *
from joint_bridge import project,current
R=Path(__file__).parent
def main():
    cases=json.loads((R/'cases.json').read_text())['cases'];base=cases[0]['texts'][0];cash=next(c['texts'] for c in cases if c['id']=='clarify-cash')
    h=ConversationHub(release_candidate_parsers=compositional_registry(),clock=lambda:datetime(2026,12,21,12,tzinfo=UTC))
    def start(x):return invoke(h,'start',{'question':x,'use_local_model':False},release=True)
    def turn(v,x): return invoke(h,'turn',{**binding(v),'text':x,'use_local_model':False},release=True)
    v=start(base);r=project(v,AS_OF);checks={};cases_out=[]
    def check(name,mutator,source=v):
        data=copy.deepcopy(source);mutator(data);out=project(data,AS_OF)
        checks[name]=out['status']=='OUTSIDE_FRAGMENT';cases_out.append({'id':name,'status':out['status'],'reason':out['reason']})
    check('raw_source_edit',lambda d:d['dialogue'][0].update(text=base+'必须偿还800元'))
    check('drop_clause',lambda d:d['semantic']['proposals']['nodes'].pop())
    check('changed_quantity',lambda d:d['semantic']['proposals']['nodes'][0]['fields'][0].update(value='100000'))
    check('graph_truncated',lambda d:d['semantic']['proposals'].update(truncated=True))
    check('graph_claim_authority',lambda d:d['semantic']['proposals'].update(authority='FACT'))
    check('unrecognized_hard_source',lambda d:d['semantic']['blocking_obligations'].append({'id':'extra','hard':True,'source':'新增硬底线'}))
    check('wrong_hard_role',lambda d:d['semantic']['blocking_obligations'][0].update(field='cost_max'))
    check('conditional_hard_obligation',lambda d:d['semantic']['blocking_obligations'][0].update(condition={'extra':'condition'}))
    check('duplicate_hard_blocker',lambda d:d['semantic']['blocking_obligations'].append(copy.deepcopy(d['semantic']['blocking_obligations'][0])))
    check('native_trial_authority',lambda d:d['semantic']['trial'].update(authority='FACT'))
    check('native_confirmed_claim',lambda d:d['claims'].append({'confirmed_at':'test'}))
    check('wrong_source_session',lambda d:d['semantic']['turns'][0]['raw_turn'].update(session_instance='not-current'))
    checks['server_receipt_current']=current(r,v,AS_OF)
    forged=copy.deepcopy(r);forged['slack']=[10,10]
    checks['forged_value_invalid']=not current(forged,v,AS_OF)
    checks['other_session_invalid']=not current(r,start(base),AS_OF)
    checks['different_week_invalid']=not current(r,v,'2026-12-28')
    v2=turn(v,cases[0]['texts'][1]);checks['old_revision_invalid']=not current(r,v2,AS_OF)
    v3=turn(v2,'撤回本次临时分析的授权。');checks['withdrawal_invalidates']=project(v3,AS_OF)['status']=='WITHDRAWN' and not current(project(v2,AS_OF),v3,AS_OF)
    c=start(cash[0]);c2=turn(c,cash[1]);c3=turn(c2,cash[2]);after=project(c3,AS_OF)
    checks['clarification_retains_native_blocker']=after['status']=='ROLE_CLARIFIED_TRIAL' and len(after['native_blockers_retained'])==1 and after['native_fact_release'] is False
    check('clarification_stale_claim_revision',lambda d:d['claims'][0].update(source_revision=1),c3)
    check('clarification_missing_blocker',lambda d:d['semantic'].update(blocking_obligations=[]),c3)
    check('clarification_wrong_claim_value',lambda d:d['claims'][0].update(value='500'),c3)
    check('clarification_new_unbound_blocker',lambda d:d['semantic']['blocking_obligations'].append({'id':'extra','hard':True,'source':'额外限制'}),c3)
    checks['prior_ambiguous_result_stale']=not current(project(c2,AS_OF),c3,AS_OF)
    challenges=[base.replace('课程需要','我朋友的课程需要'),base.replace('课程需要','课程完成后工具需要'),base.replace('1000元','1000美元'),base.replace('350元和5小时','350元或5小时'),base.replace('课程需要','如果课程需要'),base.replace('本周只有10小时','本周每天只有10小时'),base+'如果退款到账再做。',base.replace('课程需要450元和4小时','课程需要450元和4小时左右'),base.replace('工具需要350元和5小时','工具需要350元和5小时，时间包含课程')]
    for i,t in enumerate(challenges):
        w=start(t);out=project(w,AS_OF);name='live_challenge_'+str(i);checks[name]=out['status']=='OUTSIDE_FRAGMENT';cases_out.append({'id':name,'text':t,'status':out['status'],'reason':out['reason']})
    print(json.dumps({'classification':'POST_DEVELOPMENT_HOST_VIEW_TAMPERING_AND_LIVE_CHALLENGES','checks':checks,'pass':sum(checks.values()),'count':len(checks),'cases':cases_out},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
