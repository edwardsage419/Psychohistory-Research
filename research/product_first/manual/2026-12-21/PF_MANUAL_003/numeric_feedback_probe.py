"""Actual native saved-state/actions/reviews, explicitly synthetic forecast-feedback contract."""
import json,tempfile
from pathlib import Path
from datetime import datetime,UTC
from native_replay import *
from joint_bridge import project as trial
from lifecycle import state_from_trial
from numeric_feedback import project

R=Path(__file__).parent
def main():
    texts=json.loads((R/'cases.json').read_text())['cases'][0]['texts'];g={};out={}
    def now():return datetime.now(UTC).isoformat()
    with tempfile.TemporaryDirectory() as tmp:
        records=DecisionRecords(Path(tmp)/'private');hub=ConversationHub(records=records,release_candidate_parsers=compositional_registry())
        def start(x):return invoke(hub,'start',{'question':x,'use_local_model':False},release=True)
        v=start(texts[0])
        for t in texts[1:]: v=invoke(hub,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
        result=trial(v,AS_OF)
        c=start('虚构研究：记录两项个人计划。')
        c=invoke(hub,'analyze',{**binding(c),'state':state_from_trial(c,result),'confirmed':True},release=True)
        e=records.grant()['epoch'];s=invoke(hub,'save',{**binding(c),'epoch':e,'save_confirmed':True},release=True);did=s['decision_id']
        g['no_action_unknown']=project(records,e,did)['status']=='UNKNOWN'
        opt=next(x['id'] for x in c['state']['options'] if x['label']=='工具、课程')
        records.action(e,did,opt,now(),s['revision']);g['no_observation_unknown']=project(records,e,did)['status']=='UNKNOWN'
        stamp=now(); bad='虚构实际投入6小时，完成量未知'
        records.review(e,did,bad,stamp,'synthetic');g['scope_missing_unknown']=project(records,e,did)['status']=='UNKNOWN'
        proper='虚构结项：2026-12-21至2026-12-27，含既有承诺总支出980元，总时间6小时，无剩余承诺，完成量未知。'
        records.correct_review(e,did,proper,stamp,'synthetic',review_index=1,action_revision=s['revision'],confirmed=True)
        a=project(records,e,did);out['qualified']=a;g['qualified_delta']=a['status']=='DESCRIPTIVE_SYNTHETIC_ONLY' and a['predicted']==[1000,600] and a['observed']==[980,360] and a['difference']==[-20,-240]
        wrong=proper.replace('2026-12-27','2026-12-28')
        records.correct_review(e,did,wrong,stamp,'synthetic',review_index=2,action_revision=s['revision'],confirmed=True)
        g['wrong_period_unknown']=project(records,e,did)['status']=='UNKNOWN'
        wrong=proper.replace('980元','980人民币')
        records.correct_review(e,did,wrong,stamp,'synthetic',review_index=3,action_revision=s['revision'],confirmed=True)
        g['wrong_currency_unknown']=project(records,e,did)['status']=='UNKNOWN'
        correction=proper.replace('980元','990元').replace('6小时','7小时')
        records.correct_review(e,did,correction,stamp,'synthetic',review_index=4,action_revision=s['revision'],confirmed=True)
        b=project(records,e,did);out['corrected']=b;g['corrected_delta']=b['status']=='DESCRIPTIVE_SYNTHETIC_ONLY' and b['difference']==[-10,-180] and b['observation_lineage']==[1,2,3,4,5]
        g['forecast_immutable']=a['prediction_sha256']==b['prediction_sha256']
        g['no_learning_or_completion']=b['training_allowed'] is False and b['completion']=='UNKNOWN' and b['causal_improvement']=='UNKNOWN' and b['unobserved_counterfactual']=='UNKNOWN'
        records.review(e,did,proper,now(),'synthetic');g['competing_active_observation_unknown']=project(records,e,did)['status']=='UNKNOWN'
        records.withdraw_review(e,did,review_index=6,action_revision=s['revision'],confirmed=True);g['withdraw_competing_restores_result']=project(records,e,did)==b
        records.withdraw_review(e,did,review_index=5,action_revision=s['revision'],confirmed=True);g['withdraw_current_no_old_resurrection']=project(records,e,did)['status']=='UNKNOWN'
        records.revoke(e);g['revoked_authorization']=denied(lambda:project(records,e,did),(PermissionError,ValueError,KeyError))['blocked']
    print(json.dumps({'classification':'AUTHENTICATED_NATIVE_RECORD_RESEARCH_READ_ONLY_SYNTHETIC_FEEDBACK','checks':g,'passed':sum(g.values()),'count':len(g),'details':out},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
