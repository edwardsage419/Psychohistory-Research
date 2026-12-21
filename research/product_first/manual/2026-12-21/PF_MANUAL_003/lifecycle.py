"""Actual native host + local record store compatibility, synthetic data only.
No production modification or actual user records. The blocked joint path is retained;
structured control uses a separate, explicitly fictional question, not a workaround.
"""
import json,tempfile,hashlib,copy
from pathlib import Path
from datetime import datetime,UTC
from native_replay import AS_OF,binding,denied,invoke,ConversationHub,DecisionRecords,compositional_registry
from joint_bridge import project
from pf_contract import digest
ROOT=Path(__file__).parent

def state_from_trial(v,result):
    """One explicit structured confirmation candidate for aggregate feasibility.
    Source descriptions identify fictional fixture; actual role anchors stay in result.
    Full production candidate acceptance requires separate native source validation.
    """
    s=copy.deepcopy(v['state'])
    scope=result['scope']['start']+'/'+result['scope']['end']
    rows={r['pool']['kind']:r for r in result['result']['rows']}
    limits=[{'id':k,'label':label,'unit':rows[k]['pool']['unit'],'operator':'<=','threshold':rows[k]['available'][0],
             'source':'虚构开发案例明确资源总量','horizon':scope} for k,label in [('cash','含承诺总支出'),('time','含承诺总时间')]]
    opts=[]
    for item in result['alternatives']['variants']:
        name='、'.join(item['selected']) or '暂不增加计划'
        by={r['pool']['kind']:r for r in item['rows']}; measurements={}
        for constraint in limits:
            k=constraint['id']; lo,hi=by[k]['required']
            if hi==lo:
                measurements[k]={'lower':lo,'upper':hi,'unit':constraint['unit'],'kind':'synthetic','source':'虚构试算合计，含既有承诺','horizon':scope}
            else:
                measurements[k]={'unit':constraint['unit'],'kind':'unknown','source':'虚构试算缺失字段','horizon':scope}
        opts.append({'id':'subset-'+digest(item['selected'])[:12],'label':name,'measurements':measurements})
    s.update(confirmed=True,constraints_confirmed=True,constraints=limits,options=opts)
    return s

def check(fn):
    try: return {'ok':True,'value':fn()}
    except Exception as e: return {'ok':False,'type':type(e).__name__,'error':str(e)}

def main():
    texts=json.loads((ROOT/'cases.json').read_text())['cases'][0]['texts'];g={};detail={}
    with tempfile.TemporaryDirectory() as d:
        r=DecisionRecords(Path(d)/'records');h=ConversationHub(records=r,release_candidate_parsers=compositional_registry())
        def start(x): return invoke(h,'start',{'question':x,'use_local_model':False},release=True)
        def analyze(v,s): return invoke(h,'analyze',{**binding(v),'state':s,'confirmed':True},release=True)
        def save(v,epoch,confirmed=True): return invoke(h,'save',{**binding(v),'epoch':epoch,'save_confirmed':confirmed},release=True)
        def deny(fn): return denied(fn,(PermissionError,ValueError,KeyError))
        v=start(texts[0]); b=project(v,AS_OF);g['joint_readonly']=b['status']=='INSUFFICIENT' and b['ledger_write'] is False
        g['no_storage_before_grant']=not r.root.exists()
        g['joint_unauthorized']=deny(lambda:save(v,'0'*48))
        epoch=r.grant()['epoch']  # synthetic testing explicit local permission
        g['joint_unconfirmed_save']=deny(lambda:save(v,epoch,False))
        advanced=analyze(v,state_from_trial(v,b));detail['joint_after_structured_confirmation']={'analysis':advanced['analysis'],'state_confirmed':advanced['state']['confirmed'],'blockers':advanced['semantic']['blocking_obligations']}
        g['joint_native_blocker_preserved']=advanced['analysis'] is None and not advanced['state']['confirmed']
        g['joint_save_blocked']=deny(lambda:save(advanced,epoch))
        g['joint_no_record']=r.list(epoch)==[]
        # Independent structured-only control: do not pretend automatic NLP-to-ledger closed.
        c=start('虚构开发测试：我想评估两项个人计划。')
        s=state_from_trial(c,b);c=analyze(c,s);detail['structured_control_initial_analysis']=c['analysis']
        if c['analysis'] is None: raise RuntimeError('structured control did not analyze')
        expected={x['label']:('ACCEPT' if x['status']=='FEASIBLE' else 'REJECT') for x in
                  ({'label':'、'.join(vv['selected']) or '暂不增加计划','status':vv['status']} for vv in b['alternatives']['variants'])}
        actual={x['label']:x['status'] for x in c['analysis']['feasibility'] if x['label'] in expected}
        detail['gate_initial']={'expected':expected,'actual':actual}
        g['native_gate_matches_joint_math']=actual==expected
        g['native_control_explicit_save_required']=deny(lambda:save(c,epoch,False))
        first=save(c,epoch);did=first['decision_id'];detail['initial_snapshot']={'revision':first['revision'],'analysis_status':first['analysis_status'],'analysis_sha256':digest(first['analysis'])}
        g['first_snapshot_saved']=first['revision']==1 and first['analysis_status']=='AVAILABLE' and len(r.list(epoch))==1
        g['save_idempotent']=save(c,epoch)==first
        # Real full re-projection for revised public case, still separate control.
        revised=start(texts[0])
        for t in texts[1:]: revised=invoke(h,'turn',{**binding(revised),'text':t,'use_local_model':False},release=True)
        after=project(revised,AS_OF);g['revised_joint_all_fit']=after['status']=='FEASIBLE' and after['slack']==[0,0]
        c2=analyze(c,state_from_trial(c,after));g['native_revision_recomputed']=c2['analysis'] is not None and all(x['status']=='ACCEPT' for x in c2['analysis']['feasibility'] if x['label'] in expected)
        second=save(c2,epoch);data=r.get(epoch,did)
        detail['revised_snapshot']={'revision':second['revision'],'analysis_status':second['analysis_status'],'analysis_sha256':digest(second['analysis'])}
        g['consecutive_revision_immutable']=second['revision']==2 and len(data['snapshots'])==2 and data['snapshots'][0]['analysis']==first['analysis'] and second['analysis']!=first['analysis']
        g['host_stale_save']=deny(lambda:save(c,epoch))
        option=next(x['id'] for x in c2['state']['options'] if x['label']=='工具、课程')
        at=datetime.now(UTC).isoformat()
        g['stale_action_rejected']=deny(lambda:r.action(epoch,did,option,at,1))
        g['unknown_option_rejected']=deny(lambda:r.action(epoch,did,'not-an-option',at,2))
        g['review_before_action']=deny(lambda:r.review(epoch,did,'虚构观察',at,'synthetic'))
        action=r.action(epoch,did,option,at,2);g['action_saved_latest']=action['revision']==2 and action['option_id']==option
        g['action_idempotent']=r.action(epoch,did,option,at,2)==action
        g['action_immutable']=deny(lambda:r.action(epoch,did,next(x['id'] for x in c2['state']['options'] if x['id']!=option),at,2))
        observed=datetime.now(UTC).isoformat()
        r.review(epoch,did,'虚构实际投入6小时，完成量未知',observed,'synthetic')
        g['review_correction_requires_consent']=deny(lambda:r.correct_review(epoch,did,'虚构更正7小时',observed,'synthetic',review_index=1,action_revision=2,confirmed=False))
        corrected=r.correct_review(epoch,did,'虚构更正7小时，完成量未知',observed,'synthetic',review_index=1,action_revision=2,confirmed=True)
        g['review_correction_lineage']=corrected['supersedes_review']==1
        g['obsolete_review_correction_rejected']=deny(lambda:r.correct_review(epoch,did,'虚构重复更正8小时',observed,'synthetic',review_index=1,action_revision=2,confirmed=True))
        before=r.feedback_projection(epoch,did)
        g['synthetic_not_used_for_learning']=before['training_allowed'] is False and before['error'] is None and before['fallback']=='NO_CALIBRATED_TARGET'
        g['withdraw_review_requires_consent']=deny(lambda:r.withdraw_review(epoch,did,review_index=2,action_revision=2,confirmed=False))
        w=r.withdraw_review(epoch,did,review_index=2,action_revision=2,confirmed=True)
        final=r.get(epoch,did);detail['review_lifecycle']={'action':action,'reviews':final['reviews'],'feedback_projection':before,'withdraw':w}
        g['review_withdrawal']=len(final['reviews'])==2 and final['reviews'][1].get('withdrawn_at') is not None
        g['prediction_unchanged_after_review']=final['snapshots'][1]['analysis']==second['analysis']
        try:
            backup=r.export(epoch);detail['export_keys']=sorted(backup);g['export_works']=bool(backup)
        except Exception as e: g['export_works']=False; detail['export_error']=repr(e)
        r.delete(epoch,did);g['delete_no_visible_record']=r.list(epoch)==[]
        g['deleted_record_unreadable']=deny(lambda:r.get(epoch,did))
        r.revoke(epoch);g['revocation_denies_read']=deny(lambda:r.list(epoch))
    def ok(x): return x if isinstance(x,bool) else x['blocked']
    print(json.dumps({'classification':'NATIVE_STRUCTURED_CONTROL_AND_BLOCKED_JOINT_LANGUAGE_PATH_SYNTHETIC_ONLY','checks':g,
                       'passed':sum(ok(x) for x in g.values()),'count':len(g),'detail':detail},ensure_ascii=False,indent=2,default=str))
if __name__=='__main__':main()
