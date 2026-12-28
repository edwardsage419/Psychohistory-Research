"""Session actions for seed drafting and evidence-bound residual revision."""
from copy import deepcopy
from session28 import CoordinationSession
from product23 import ERR,need
from workspace24 import exact
EXTRA={'goal_seed':'offset','goal_seed_select':'packet_hash choice action','goal_seed_compare':'packet_hash currency period_amounts tasks paths action',
       'reconcile_draft':'','reconcile_compare':'packet_hash retire patches action','reconcile_review':''}
LABEL={'goal_seed':'按长期目标整理原文','goal_seed_select':'确认目标日期和数量','goal_seed_compare':'比较行动方案',
       'reconcile_draft':'根据报告重新规划剩余事项','reconcile_compare':'确认剩余资源并试算','reconcile_review':'查看修订保存前确认'}
class ReconciliationSession(CoordinationSession):
    def actions(self,s):return super().actions(s)+(list(EXTRA) if s['route']=='goal' else ['goal_seed'] if s['route']=='undetermined' else [])
    def dispatch(self,o,t,s,action,p):
        if action in ('goal_stage','goal_stage_trial') and s.get('replan_pending29'):return self.error(ValueError('unfinished_reconciliation_select_saved_plan_or_confirm_revision')),None
        if action in ('text','choose_route','goal_compare','goal_progress','goal_review','outcome_review','goal_delete_review'):
            for k in ('seed29','seed_confirmed29','reconcile29','reconcile_input29'):s.pop(k,None)
            if action in ('choose_route','goal_compare','goal_progress'):s.pop('replan_pending29',None)
        return super().dispatch(o,t,s,action,p)
    def public(self,s,result,question=None):
        if result.get('record_write'):
            if result.get('reconciliation29'):s.pop('replan_pending29',None)
            for k in ('seed29','seed_confirmed29','reconcile29','reconcile_input29'):s.pop(k,None)
        a=super().public(s,result,question);d=a['display'];st=result['status'];nexts=[]
        if s['route']=='undetermined':nexts+=['goal_seed']
        if s['route']=='goal' and not s.get('pending'):
            nexts+=['goal_seed']
            if s.get('seed29'):nexts+=['goal_seed_select']
            if s.get('seed_confirmed29'):nexts+=['goal_seed_compare']
            if s.get('record'):nexts+=['reconcile_draft']
            if s.get('reconcile29'):nexts+=['reconcile_compare']
            if s.get('reconcile_input29'):nexts+=['reconcile_review']
        if st=='GOAL_SEED_ONLY':
            d['title']='待确认目标的原文候选';p=result['packet'];d['body']=['日期：'+('、'.join(x['literal'] for x in p['dates']) or '未知'),'数量：'+('、'.join(x['literal'] for x in p['counts']) or '未知'),'尚未推断用途、实际结果或行动方案。']
        elif st=='GOAL_SEED_CONFIRMED_DRAFT_ONLY':
            d['title']='目标已形成待试算草稿';p=result['packet'];d['body']=[p['goal']['label']+'：'+str(p['goal']['target'])+p['goal']['unit']+'，'+p['periods'][-1]['end']+'前（不含这一天）。','各期预算和任务尚需确认。']
        elif st=='RECONCILIATION_DRAFT_ONLY':
            d['title']='待确认剩余工作及资源';p=result['packet'];d['body']=['报告支持完成：'+('、'.join(x['task'] for x in p['evidence']['candidates']) or '无'),'剩余事项：'+('、'.join(x['label'] for x in p['proposal']['tasks']) or '无'),'当前资金及时间需重新确认；不会用原计划支出推算实际余额。']
            if p['evidence']['invalid_retired']:d['body'].append('部分原完成证据已改变，需要重新核对或恢复相应事项。')
        elif st=='RECONCILIATION_COMPARISON_ONLY':
            d['title']='剩余计划试算结果';p=result['projection'];d['body']=[{'FEASIBLE_UNDER_DECLARED_PERIOD_CAPS':'按已确认范围可安排剩余事项。','UNKNOWN':'剩余工作仍有未知。','INFEASIBLE':'明确约束无法满足。'}[p['status']],'此试算不改变实际资源账本，也不把任务完成视为目标成果。']
        elif st=='GOAL_PROGRESS_ONLY' and result['progress'].get('reconciliation29',{}).get('requires_reconciliation'):
            d['body'].append('已有任务报告或此前完成证据改变；旧计划投影只作历史参考，需重新规划。')
        preferred={'GOAL_SEED_ONLY':'goal_seed_select','GOAL_SEED_CONFIRMED_DRAFT_ONLY':'goal_seed_compare','RECONCILIATION_DRAFT_ONLY':'reconcile_compare','RECONCILIATION_COMPARISON_ONLY':'reconcile_review'}.get(st)
        if preferred in nexts:
            d['secondary']=d['primary']+d['secondary'];d['primary']=[dict(action=preferred,label=LABEL[preferred])];nexts.remove(preferred)
        d['secondary'] += [dict(action=k,label=LABEL[k]) for k in nexts]
        return a
    def step(self,o,t,sid,revision,action,p):
        if action not in EXTRA:return super().step(o,t,sid,revision,action,p)
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                need(type(revision) is int and revision==s['rev'],'stale_session_revision')
                need(s['route']=='goal' or (s['route']=='undetermined' and action=='goal_seed'),'action_not_available');exact(p,EXTRA[action]);p=deepcopy(p);self.clear_review(s)
                if s['route']=='undetermined':s['route']='goal'
                try:a=self.run29(o,t,s,action,p)
                except ERR as e:a=self.error(e)
                s['rev']+=1;s['expiry']=self.mono()+self.ttl;s['last']=a;s['question']=None
                return self.public(s,a)
        except ERR as e:return self.error(e)
    def run_extra(self,o,t,s,action,p):
        if action in ('joint_draft','joint_compare','joint_stage','joint_stage_trial') and s.get('replan_pending29'):return self.error(ValueError('unfinished_reconciliation_select_saved_plan_or_confirm_revision'))
        return super().run_extra(o,t,s,action,p)
    def run29(self,o,t,s,action,p):
        g=self.g;turns=s['turns']
        if action=='goal_seed':
            for k in ('seed29','seed_confirmed29','scenario','comparison','record','plan_digest','risk','risk_error','stage','reconcile29','reconcile_input29','replan_pending29','joint28','joint_input28','joint_stage28','outcome28'):s.pop(k,None)
            a=g.goal_seed(o,t,turns,p['offset'])
            if a['status']=='GOAL_SEED_ONLY':s['seed29']=a
        elif action=='goal_seed_select':
            s.pop('seed_confirmed29',None);z=s['seed29'];need(z['packet_hash']==p['packet_hash'],'current_seed_required')
            a=g.goal_seed_select(o,t,turns,z['packet']['timezone_offset_minutes'],**p)
            if a['status']=='GOAL_SEED_CONFIRMED_DRAFT_ONLY':s['seed_confirmed29']=a
        elif action=='goal_seed_compare':
            s.pop('scenario',None);s.pop('comparison',None);z=s['seed_confirmed29'];need(z['packet_hash']==p.pop('packet_hash'),'current_selected_seed_required')
            a=g.goal_seed_compare(o,t,turns,z['packet'],**p)
            if a['status']=='GOAL_COMPARISON_ONLY':
                s['scenario']=a['scenario'];s['comparison']=a
                for k in ('record','plan_digest','risk','risk_error','stage','reconcile29','reconcile_input29'):s.pop(k,None)
        elif action=='reconcile_draft':
            for k in ('reconcile29','reconcile_input29','stage','joint28','joint_input28','joint_stage28'):s.pop(k,None)
            s['replan_pending29']=True
            a=g.reconciliation_draft(o,t,s['record'],turns)
            if a['status']=='RECONCILIATION_DRAFT_ONLY':s['reconcile29']=a
        elif action=='reconcile_compare':
            s.pop('reconcile_input29',None);z=s['reconcile29'];need(z['packet_hash']==p['packet_hash'],'current_reconciliation_draft_required')
            a=g.reconciliation_compare(o,t,s['record'],turns,**p)
            if a['status']=='RECONCILIATION_COMPARISON_ONLY' and a['projection']['status']=='FEASIBLE_UNDER_DECLARED_PERIOD_CAPS':s['reconcile_input29']=p
        elif action=='reconcile_review':
            z=s['reconcile_input29'];a=self.review(s,g.reconciliation_review(o,t,s['record'],turns,**z),'reconciliation_accept',s['record'])
        else:raise ValueError('unsupported_reconciliation_action')
        return a
