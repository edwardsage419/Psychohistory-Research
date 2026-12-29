"""Small local session bridge for three product routes; no additional language grammar."""
from copy import deepcopy
from decimal import Decimal
from session29 import ReconciliationSession
from product23 import ERR,need
from workspace24 import exact
from resource30 import F

OPS={'resource_live':'','live_replan_draft':'','live_replan_compare':'packet_hash retire extra patches action',
     'live_replan_review':'','live_joint_draft':'records','live_joint_compare':'packet_hash extra patches shared action'}
LABEL={'resource_live':'查看已报告可用资源','live_replan_draft':'复用实际资源重算剩余计划',
       'live_replan_compare':'确认新增事项与额外必留资源','live_replan_review':'查看保存前确认',
       'live_joint_draft':'根据当前资源比较多个计划','live_joint_compare':'确认共同资源并比较'}
def money(n,c):return f'{Decimal(n)/100} {c}'
def resource_lines(p):
    c=p['currency'];a=p['new_work_bound']
    lines=['最近报告时点：'+p['as_of'],'曾报告的账户余额合计 '+money(sum(p['reported_balances'].values()),c)+'。',
           '未到账款项 '+money(p['pending_receipts_minor'],c)+'；已汇出但尚未确认到账 '+money(p['in_transit_minor'],c)+'。两者均未加入可用资源。']
    if a is None:lines.append('当前资源尚不能确认，先核对实际收支、时间或未完承诺。')
    else:lines+=['按已登记约束，当前短视窗的新增事项资金上限 '+money(a['cash_minor'],c)+'，时间上限 '+str(a['minutes'])+' 分钟。','具体账户和连续时段仍需试算。未来资源没有纳入。']
    return lines

class LiveResourceSession(ReconciliationSession):
    def allowed30(self,s):return ['resource_live']+(['live_replan_draft','live_replan_compare','live_replan_review','live_joint_draft','live_joint_compare'] if s['route']=='goal' else [])
    def actions(self,s):return super().actions(s)+self.allowed30(s)
    def dispatch(self,o,t,s,k,p):
        if k in ('text','choose_route','goal_compare','goal_progress','goal_review','outcome_review','goal_delete_review','goal_seed','reconcile_draft'):
            for f in ('live30','live_input30','live_joint30'):s.pop(f,None)
        return super().dispatch(o,t,s,k,p)
    def run29(self,o,t,s,k,p):
        if k in ('goal_seed','reconcile_draft'):
            for f in ('live30','live_input30','live_joint30'):s.pop(f,None)
        return super().run29(o,t,s,k,p)
    def public(self,s,result,question=None):
        if result.get('record_write'):
            for f in ('live30','live_input30','live_joint30'):s.pop(f,None)
        a=super().public(s,result,question);d=a['display'];st=result['status'];extra=[]
        if not s.get('pending'):
            extra=['resource_live']
            if s['route']=='goal':
                if s.get('record'):extra+=['live_replan_draft']
                if s.get('live30') and s['live30']['packet']['resource']['new_work_bound'] is not None:extra+=['live_replan_compare']
                if s.get('live_input30'):extra+=['live_replan_review']
                if not s.get('replan_pending29'):extra+=['live_joint_draft']
                if s.get('live_joint30') and not s.get('replan_pending29'):extra+=['live_joint_compare']
        if st in ('RESOURCE_ENVELOPE_ONLY','RESOURCE_ENVELOPE_BLOCKED'):
            d['title']='已报告的资源';d['body']=resource_lines(result['packet'])
        if st=='LIVE_REPLAN_DRAFT_ONLY':
            d['title']='剩余事项与已报告资源';d['body']=resource_lines(result['packet']['resource'])+['剩余事项：'+('、'.join(x['label'] for x in result['packet']['reconciliation']['proposal']['tasks']) or '无')]
        if st=='LIVE_REPLAN_COMPARISON_ONLY':
            d['title']='按当前已确认范围重算';d['body']=[{'FEASIBLE_UNDER_DECLARED_PERIOD_CAPS':'在声明的粗粒度条件下有方案。','INFEASIBLE':'当前保守资源范围不足以支持该方案。','UNKNOWN':'仍有未知条件。'}[result['projection']['status']],
                '不能据此判断整月实际能否完成，也没有自动支付或预留。']
        if st=='LIVE_JOINT_DRAFT_ONLY':
            d['title']='多个计划共用的当前资源';d['body']=resource_lines(result['packet']['resource'])
        if st=='LIVE_JOINT_COMPARISON_ONLY':
            d['title']='共同资源下的方案比较';d['body']=['、'.join(x['records'])+'：'+{'FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS':'条件下可安排','INFEASIBLE':'在当前资源范围不足','UNKNOWN':'尚不能判断'}[x['status']] for x in result['rows']]
            d['body'].append('仅限粗粒度条件比较，具体账户和时段仍需核对。')
        if st=='GOAL_PROGRESS_ONLY' and result['progress'].get('live_resource_binding_current') is False:
            d['body'].append('实际资源依据已有变更，原方案只作历史参考。')
        prefer={'LIVE_REPLAN_DRAFT_ONLY':'live_replan_compare','LIVE_REPLAN_COMPARISON_ONLY':'live_replan_review','LIVE_JOINT_DRAFT_ONLY':'live_joint_compare'}.get(st)
        if prefer in extra:
            d['secondary']=d['primary']+d['secondary'];d['primary']=[dict(action=prefer,label=LABEL[prefer])];extra.remove(prefer)
        d['secondary'] += [dict(action=x,label=LABEL[x]) for x in extra]
        return a
    def revalidate_view(self,o,t,sid,revision,p):
        with self.lock:
            self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
            need(type(revision) is int and revision==s['rev'],'stale_session_revision');exact(p,'')
            last=s['last'];st=last['status']
            if st in ('RESOURCE_ENVELOPE_ONLY','RESOURCE_ENVELOPE_BLOCKED'):
                a=self.g.resource_envelope(o,t)
            elif st=='GOAL_PROGRESS_ONLY' and s.get('record'):
                a=self.g.goal_progress(o,t,s['record'])
            elif st.startswith('LIVE_') or (st=='REVIEW_REQUIRED' and s.get('pending',{}).get('method')=='live_reconciliation_accept'):
                if st=='REVIEW_REQUIRED':
                    z=last['review']['resource30'];generation=z['generation']
                elif st=='LIVE_REPLAN_COMPARISON_ONLY':
                    z=last['live_resource'];generation=last['generation']
                elif st=='LIVE_JOINT_COMPARISON_ONLY':
                    z=last['resource30'];generation=last['generation']
                else:
                    z=last['packet']['resource'];generation=last['packet']['generation']
                fresh=self.g.resource_envelope(o,t)
                current=fresh['status']=='RESOURCE_ENVELOPE_ONLY' and fresh['generation']==generation and fresh['packet']['portfolio_hash']==z['portfolio_hash']
                if current:return self.public(s,last,s['question'])
                self.clear_review(s)
                for k in ('live30','live_input30','live_joint30'):s.pop(k,None)
                a=self.error(ValueError('live_resource_or_related_record_changed_refresh'))
            else:return super().step(o,t,sid,revision,'view',p)
            if a!=last:
                s['rev']+=1;s['last']=a;s['question']=None
            return self.public(s,a,s['question'])
    def step(self,o,t,sid,revision,action,p):
        if action=='view':
            try:return self.revalidate_view(o,t,sid,revision,p)
            except ERR as e:return self.error(e)
        if action not in OPS:return super().step(o,t,sid,revision,action,p)
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                need(type(revision) is int and revision==s['rev'],'stale_session_revision')
                need(action in self.allowed30(s),'action_not_available');exact(p,OPS[action]);p=deepcopy(p);self.clear_review(s)
                try:a=self.run30(o,t,s,action,p)
                except ERR as e:a=self.error(e)
                s['rev']+=1;s['expiry']=self.mono()+self.ttl;s['last']=a;s['question']=None
                return self.public(s,a)
        except ERR as e:return self.error(e)
    def run30(self,o,t,s,k,p):
        g=self.g;turns=s['turns']
        if k=='resource_live':return g.resource_envelope(o,t)
        if k=='live_replan_draft':
            for f in ('live30','live_input30','live_joint30','reconcile29','reconcile_input29','stage','joint28','joint_input28','joint_stage28'):s.pop(f,None)
            s['replan_pending29']=True
            a=g.live_reconciliation_draft(o,t,s['record'],turns)
            if a['status']=='LIVE_REPLAN_DRAFT_ONLY':s['live30']=a
        elif k=='live_replan_compare':
            s.pop('live_input30',None);z=s['live30'];need(z['packet_hash']==p['packet_hash'],'current_live_replan_packet_required')
            a=g.live_reconciliation_compare(o,t,s['record'],turns,**p)
            if a['status']=='RECONCILIATION_COMPARISON_ONLY':
                a['status']='LIVE_REPLAN_COMPARISON_ONLY'
                if a['projection']['status']==F:s['live_input30']=p
        elif k=='live_replan_review':
            a=self.review(s,g.live_reconciliation_review(o,t,s['record'],turns,**s['live_input30']),'live_reconciliation_accept',s['record'])
        elif k=='live_joint_draft':
            need(not s.get('replan_pending29'),'finish_or_cancel_replan_first');s.pop('live_joint30',None)
            a=g.live_coordination_draft(o,t,turns,p['records'])
            if a['status']=='LIVE_JOINT_DRAFT_ONLY':s['live_joint30']=dict(result=a,records=p['records'])
        elif k=='live_joint_compare':
            need(not s.get('replan_pending29'),'finish_or_cancel_replan_first');z=s['live_joint30'];need(z['result']['packet_hash']==p['packet_hash'],'current_live_joint_packet_required')
            a=g.live_coordination_compare(o,t,turns,z['records'],**p)
            if a['status']=='JOINT_COMPARISON_ONLY':a['status']='LIVE_JOINT_COMPARISON_ONLY'
        else:raise ValueError('unsupported_live_resource_action')
        return a
