"""Extends PF27 protocol with cross-plan choices and explicit source-bound prefills."""
from copy import deepcopy
from decimal import Decimal
from workspace27 import UnifiedSession
from workspace24 import exact,FORM_ACTION
from product23 import ERR,safe,need
from prefill28 import apply
from joint28 import ACTION

EXTRA={'resource':{'resource_prefill':'','resource_prefill_confirm':'packet_hash patches action preferences'},
       'goal':{'goal_menu':'','joint_draft':'records','joint_compare':'packet_hash patches shared action',
               'joint_stage':'group','joint_stage_trial':'stage_hash mapping action','outcome_prefill':'goal',
               'outcome_prefill_review':'packet_hash obs_id observed_at value completed_tasks effort_record_ids'}}
LABELS={'resource_prefill':'复用原文中的数值','resource_prefill_confirm':'确认候选及更正','goal_menu':'查看已保存目标',
        'joint_draft':'选择多个目标联合核算','joint_compare':'确认共同预算并试算','joint_stage':'核对所选组合的当前任务',
        'joint_stage_trial':'试算具体安排','outcome_prefill':'准备成果报告','outcome_prefill_review':'查看成果保存前确认'}
HEAD={'RESOURCE_PREFILL_ONLY':'已准备原文数值候选','PREFILL_UNAVAILABLE':'当前描述尚不能形成可靠候选',
      'GOAL_MENU_ONLY':'已保存目标','JOINT_DRAFT_ONLY':'共同预算待确认','JOINT_COMPARISON_ONLY':'多个计划的资源协调结果',
      'JOINT_STAGE_DRAFT_ONLY':'当前联合任务等待账户及时间确认','OUTCOME_PREFILL_ONLY':'已复用目标指标和单位'}

class CoordinationSession(UnifiedSession):
    def actions(self,s):return super().actions(s)+list(EXTRA.get(s['route'],{}))
    def dispatch(self,o,t,s,action,p):
        # Earlier extension packets cannot outlive scope edits or explicit replacement actions.
        if action in ('text','choose_route','resource_confirm','goal_compare','goal_progress','goal_review','goal_risk','goal_delete_review','outcome_review'):
            for k in ('prefill28','joint28','joint_input28','joint_stage28','outcome28'):s.pop(k,None)
        return super().dispatch(o,t,s,action,p)
    def public(self,s,result,question=None):
        if result.get('record_write'):
            for k in ('joint28','joint_input28','joint_stage28','outcome28'):s.pop(k,None)
        a=super().public(s,result,question);display=a['display'];st=result['status'];extra=[]
        if not s.get('pending'):
            if s['route']=='resource':
                extra=['resource_prefill_confirm'] if s.get('prefill28') else ['resource_prefill']
            elif s['route']=='goal':
                extra=['goal_menu','joint_draft']
                if s.get('joint28'):extra+=['joint_compare']
                if s.get('joint_input28') and s.get('joint_result_feasible28'):extra+=['joint_stage']
                if s.get('joint_stage28'):extra+=['joint_stage_trial']
                if s.get('record'):extra+=['outcome_prefill_review'] if s.get('outcome28') else ['outcome_prefill']
        if st in HEAD:
            display['title']=HEAD[st]
            if st=='RESOURCE_PREFILL_ONLY':display['body']=[f"已复用 {result['evidence_count']} 项原文数值；未报告的数量保持未知。"]
            if st=='PREFILL_UNAVAILABLE':display['body']=['保留原文；可手动确认本次试算范围，不沿用失败更新之前的旧数值。']
            if st=='GOAL_MENU_ONLY':display['body']=[x['record']+'：'+'、'.join(x['goals']) for x in result['records']]
            if st=='JOINT_DRAFT_ONLY':display['body']=['相同上限是待确认候选；不会把各计划的预算加总。','同名事项默认分别占用，只有明确确认的共享事项才合并。']
            if st=='JOINT_COMPARISON_ONLY':
                names={'FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS':'满足共同上限及各计划上限','INFEASIBLE':'存在明确资源或依赖冲突','UNKNOWN':'需更多资料或重整计划'}
                display['body']=['、'.join(r['records'])+'：'+names[r['status']] for r in result['rows']]
                whole=result['rows'][-1];currency=result['confirmed']['currency']
                for gap in whole.get('deficits',[]):
                    if gap['period'] is None:continue
                    p=result['confirmed']['periods'][gap['period']]
                    amount=str(Decimal(gap['shortfall'])/100)+' '+currency if gap['dimension']=='cash_minor' else str(gap['shortfall'])+' 分钟'
                    display['body'].append(('共同资源' if gap['pool']=='COMMON' else gap['pool'])+'，'+p['start']+'至'+p['end']+'（不含结束日）至少缺少 '+amount+'。')
                display['body'].append('仅采用保存计划声明的条件；独立风险区间尚未联合求解。没有自动选择、预留资源或确认具体日程。')
            if st=='JOINT_STAGE_DRAFT_ONLY':display['body']=['待核对：'+'、'.join(x['label'] for x in result['form']['items']),'后续事项仍依赖声明条件。']
            if st=='OUTCOME_PREFILL_ONLY':display['body']=[result['packet']['metric']+'（'+result['packet']['unit']+'），目标 '+str(result['packet']['target'])+'；实际结果尚未填写。']
        preferred={'RESOURCE_PREFILL_ONLY':'resource_prefill_confirm','GOAL_MENU_ONLY':'joint_draft','JOINT_DRAFT_ONLY':'joint_compare',
                   'JOINT_COMPARISON_ONLY':'joint_stage','JOINT_STAGE_DRAFT_ONLY':'joint_stage_trial','OUTCOME_PREFILL_ONLY':'outcome_prefill_review'}.get(st)
        if preferred in extra:
            display['secondary']=display['primary']+display['secondary'];display['primary']=[dict(action=preferred,label=LABELS[preferred])];extra.remove(preferred)
        display['secondary'] += [dict(action=k,label=LABELS[k]) for k in extra]
        return a
    def step(self,o,t,sid,revision,action,p):
        if not any(action in xs for xs in EXTRA.values()):return super().step(o,t,sid,revision,action,p)
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                need(type(revision) is int and revision==s['rev'],'stale_session_revision')
                need(action in EXTRA.get(s['route'],{}),'action_not_available');exact(p,EXTRA[s['route']][action]);p=deepcopy(p)
                self.clear_review(s)
                try:a=self.run_extra(o,t,s,action,p)
                except ERR as e:a=self.error(e)
                s['rev']+=1;s['expiry']=self.mono()+self.ttl;s['last']=a;s['question']=None
                return self.public(s,a)
        except ERR as e:return self.error(e)
    def attached_risk_gate(self,o,t,s,group):
        # Do not bypass a known risk failure by changing to the joint-stage route.
        if s.get('record') not in group:return None
        need(not s.get('risk_error'),'attached_plan_risk_requires_recheck')
        if 'risk' not in s:return None
        r=s['risk'];a=self.g.saved_goal_risk(o,t,s['record'],s['plan_digest'],r['profile'],r['action'],r['model'])
        need(a['status']=='RISK_COMPARISON_ONLY','attached_plan_risk_requires_recheck')
        status=a['saved_plan_assessment']['status']
        need(status not in ('POINT_INFEASIBLE','ROBUST_INFEASIBLE_OUTER_BOX','UNKNOWN'),'attached_plan_risk_blocks_joint_stage')
        return status
    def run_extra(self,o,t,s,action,p):
        g=self.g;turns=s['turns']
        if action=='resource_prefill':
            s.pop('prefill28',None);a=g.resource_prefill(o,t,turns)
            if a['status']=='RESOURCE_PREFILL_ONLY':s['prefill28']=a
        elif action=='resource_prefill_confirm':
            s.pop('form',None);s.pop('date',None);z=s.pop('prefill28',None);need(z and z['packet_hash']==p['packet_hash'],'current_prefill_required')
            f=apply(turns,z['packet'],p['patches'],p['action']);a=g.workspace_trial(o,t,turns,f,FORM_ACTION,p['preferences'])
            if a['status']!='UNKNOWN':s['form']=f
        elif action=='goal_menu':a=g.goal_menu(o,t)
        elif action=='joint_draft':
            for k in ('joint28','joint_input28','joint_stage28'):s.pop(k,None)
            a=g.coordination_draft(o,t,turns,p['records'])
            if a['status']=='JOINT_DRAFT_ONLY':s['joint28']=a
        elif action=='joint_compare':
            s.pop('joint_input28',None);s.pop('joint_stage28',None)
            z=s['joint28'];need(p['packet_hash']==z['packet_hash'],'current_joint_draft_required')
            params=dict(records=[x['record'] for x in z['packet']['plans']],**p);a=g.coordination_compare(o,t,turns,**params)
            if a['status']=='JOINT_COMPARISON_ONLY':s['joint_input28']=params;s['joint_result_feasible28']=bool(a['maximal_feasible_groups'])
        elif action=='joint_stage':
            s.pop('joint_stage28',None);params=s['joint_input28'];risk=self.attached_risk_gate(o,t,s,p['group']);a=g.coordination_stage(o,t,turns,**params,group=p['group'])
            if risk and a['status']=='JOINT_STAGE_DRAFT_ONLY':a['attached_plan_risk_status']=risk
            if a['status']=='JOINT_STAGE_DRAFT_ONLY':s['joint_stage28']=a
        elif action=='joint_stage_trial':
            z=s['joint_stage28'];need(z['stage_hash']==p['stage_hash'],'current_joint_stage_required');risk=self.attached_risk_gate(o,t,s,z['group'])
            a=g.coordination_stage_trial(o,t,turns,**s['joint_input28'],group=z['group'],stage_hash=p['stage_hash'],mapping=p['mapping'],stage_action=p['action'])
            if a['status']=='UNKNOWN':s.pop('joint_stage28',None)
            elif risk:a['attached_plan_risk_status']=risk
        elif action=='outcome_prefill':
            s.pop('outcome28',None);a=g.outcome_prefill(o,t,s['record'],p['goal'])
            if a['status']=='OUTCOME_PREFILL_ONLY':
                need(a['packet']['plan_digest']==s['plan_digest'],'refresh_current_record_before_report')
                s['outcome28']=a
        elif action=='outcome_prefill_review':
            z=s.pop('outcome28',None);need(z and p['packet_hash']==z['packet_hash'],'current_outcome_prefill_required')
            a=self.review(s,g.outcome_prefill_review(o,t,z['packet'],**p),'outcome_accept')
        else:raise ValueError('unsupported_extension_action')
        return a
