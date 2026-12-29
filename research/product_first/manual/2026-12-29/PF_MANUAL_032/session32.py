"""PF32 research session: compact goal action, actual report, and feedback navigation."""
from copy import deepcopy
from product23 import ERR,need,clock
from workspace24 import exact
from action32 import minute
from session31 import ProductWindowSession
from session30 import money

OPS32={'goal_action_status':'','goal_action_draft':'','goal_action_review':'packet_hash mapping action',
       'goal_action_cancel_review':'bundle','goal_action_settlement_draft':'bundle task',
       'goal_action_settlement_review':'packet_hash report action','goal_action_feedback_draft':'goal',
       'goal_action_feedback_review':'packet_hash completed_tasks action'}
LABEL={'goal_action_status':'查看已预留及实际进展','goal_action_draft':'核对当前阶段安排','goal_action_review':'选择账户和时段，查看预留前确认',
       'goal_action_cancel_review':'释放尚未使用的预留','goal_action_settlement_draft':'准备实际支付与工时报告',
       'goal_action_settlement_review':'查看实际报告保存前确认','goal_action_feedback_draft':'根据核销准备任务反馈',
       'goal_action_feedback_review':'查看任务状态保存前确认'}

class ActionSession(ProductWindowSession):
    def clear32(self,s):
        for k in ('draft32','settle32','feedback32','review32'):s.pop(k,None)
    def allowed32(self,s):
        if s['route']!='goal' or not s.get('record'):return []
        a=['goal_action_status','goal_action_draft','goal_action_cancel_review','goal_action_settlement_draft','goal_action_feedback_draft']
        if s.get('draft32'):a+=['goal_action_review']
        if s.get('settle32'):a+=['goal_action_settlement_review']
        if s.get('feedback32'):a+=['goal_action_feedback_review']
        return a
    def actions(self,s):return super().actions(s)+self.allowed32(s)
    def public(self,s,result,question=None):
        if result.get('record_write'):self.clear32(s)
        a=super().public(s,result,question);d=a['display'];st=result['status'];extra=[] if s.get('pending') else self.allowed32(s)
        pref=None
        if st=='DECISION_HOME_ONLY':
            for row in result['packet']['goals']:
                z=row['action32']
                if z['active_count'] or z['terminal_current_count']:
                    d['body'].append('、'.join(row['labels'])+'：'+str(z['active_count'])+'项预留待核销，'+str(z['terminal_current_count'])+'项当前任务需复盘或修订。')
        elif st=='GOAL_PROGRESS_ONLY':
            z=result['progress']['action32']
            if z['active_count']:d['body'].append('有 '+str(z['active_count'])+' 项本地预留待核销；不会重复规划这些事项。')
            if z['terminal_current_count']:d['body'].append('已结束事项需要核对反馈和剩余计划。')
            pref='goal_action_status' if z['rows'] else 'goal_action_draft'
        elif st=='GOAL_ACTION_DRAFT_ONLY':
            z=result['packet'];f=z['stage']['form'];d['title']='核对当前阶段安排'
            d['body']=[x['label']+'：'+money(x['cash_minor'],f['currency'])+'，'+str(x['minutes'])+' 分钟' for x in f['items']]
            d['body'].append('仅安排已报告窗口内的列明事项。长远目标和未来资源仍是条件。')
            pref='goal_action_review'
        elif st=='GOAL_ACTION_RESERVED_ONLY':
            d['title']='本地研究预留已保存';d['body']=['仅为已确认事项保留资金和时段。未付款、未预约、未对外执行。'];pref='goal_action_status'
        elif st=='GOAL_ACTION_NOT_RESERVED':
            d['title']='当前条件未能确认安排';d['body']=['具体账户、时段或资源约束存在缺口或不确定。没有新增预留。'];pref='goal_action_draft'
        elif st=='GOAL_ACTION_STATUS_ONLY':
            z=result['summary'];d['title']='计划行动与实际进展';d['body']=[]
            for row in z['rows']:
                for x in row['tasks']:
                    status={'HELD':'本地预留待核销','PARTIAL':'本人报告部分完成，仍有剩余承诺','COMPLETE':'本人报告任务完成','STOPPED':'本人报告停止','RELEASED_UNUSED':'确认未使用后释放','UNKNOWN':'状态待核对'}[x['status']]
                    d['body'].append(x['label']+'：'+status+'。')
                    if x['actual_reported'] is not None:d['body'].append('已报告工时 '+str(x['actual_reported']['minutes'])+' 分钟；实际净支出见账本明细。')
            if not z['rows']:d['body'].append('尚未建立该目标的本地研究预留。')
            pref='goal_action_settlement_draft' if z['active_count'] else 'goal_action_feedback_draft' if z['terminal_current_count'] else 'goal_action_draft'
        elif st=='GOAL_ACTION_SETTLEMENT_DRAFT_ONLY':
            z=result['packet'];d['title']='报告本次实际情况';d['body']=['从 '+z['before']+' 至 '+z['cutoff']+'，事项及账户已选定。','实际金额、工时及新报告账户余额需本人核对，原计划数值不自动当作实际。'];pref='goal_action_settlement_review'
        elif st=='GOAL_ACTION_FEEDBACK_DRAFT_ONLY':
            z=result['packet'];d['title']='核对任务完成记录';d['body']=['累计已完成：'+'、'.join(z['task_labels'][k] for k in z['completed_tasks'])+'。','报告时点：'+z['observed_at']+'。目标成果数量仍未知。'];pref='goal_action_feedback_review'
        elif st=='REVIEW_REQUIRED' and s.get('review32'):
            q=result['review'];m=s['review32']
            if m=='goal_action_accept':
                ids={x['ledger_task']:x['label'] for x in q['tasks']}
                d['body']=[ids[x['task']]+'：账户 '+x['account']+'，'+x['start']+' 至 '+x['end']+'，'+money(x['minor'],q['currency'])+'。' for x in q['placements']]+[q['warning']]
            elif m=='advance_accept':
                d['body']=['实际支付报告 '+str(len(q['report']['payments']))+' 项，实际工时报告 '+str(len(q['report']['work']))+' 段。']
                d['body'] += ['实际支付 '+money(x['minor'],q['currency'])+'，'+x['at']+'。' for x in q['report']['payments']]
                d['body'] += [k+' 新报告余额：'+money(x['opening'],q['currency'])+'。' for k,x in q['report']['accounts'].items()];d['body'].append(q['warning'])
            elif m=='goal_action_feedback_accept':
                d['body']=['累计完成：'+'、'.join(q['task_labels'][k] for k in q['report']['completed_tasks'])+'。',q['warning']]
            else:d['body']=[q['warning']]
        if pref in extra:
            d['secondary']=d['primary']+d['secondary'];d['primary']=[dict(action=pref,label=LABEL[pref])];extra.remove(pref)
        d['secondary'] += [dict(action=k,label=LABEL[k]) for k in extra]
        if st.startswith('GOAL_ACTION_') and pref:
            choices={x['action']:x for x in d['secondary']}
            want={'GOAL_ACTION_STATUS_ONLY':['goal_action_cancel_review','goal_action_feedback_draft','decision_home'],
                  'GOAL_ACTION_DRAFT_ONLY':['goal_action_status','decision_home'],
                  'GOAL_ACTION_RESERVED_ONLY':['decision_home'],
                  'GOAL_ACTION_NOT_RESERVED':['goal_action_status','decision_home'],
                  'GOAL_ACTION_SETTLEMENT_DRAFT_ONLY':['goal_action_status','decision_home'],
                  'GOAL_ACTION_FEEDBACK_DRAFT_ONLY':['goal_action_status','decision_home']}.get(st,[])
            d['secondary']=[choices[k] for k in want if k in choices][:3]
        return a

    def step(self,o,t,sid,revision,action,p):
        if action=='view':
            try:
                with self.lock:
                    self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                    need(type(revision) is int and revision==s['rev'],'stale_session_revision');exact(p,'')
                    old=s['last'];st=old['status'];a=None
                    if st=='GOAL_ACTION_STATUS_ONLY':a=self.g.goal_action_status(o,t,s['record'])
                    elif st in ('GOAL_ACTION_DRAFT_ONLY','GOAL_ACTION_SETTLEMENT_DRAFT_ONLY','GOAL_ACTION_FEEDBACK_DRAFT_ONLY'):
                        z=old['packet'];state=self.g.j.view(o,t)
                        key={'GOAL_ACTION_DRAFT_ONLY':'draft32','GOAL_ACTION_SETTLEMENT_DRAFT_ONLY':'settle32','GOAL_ACTION_FEEDBACK_DRAFT_ONLY':'feedback32'}[st]
                        valid=state['generation']==z['generation'] and s.get(key)==old
                        if st=='GOAL_ACTION_DRAFT_ONLY':valid=valid and minute(self.g.hub._clock())==minute(clock(z['resource']['as_of']))
                        elif st=='GOAL_ACTION_SETTLEMENT_DRAFT_ONLY':valid=valid and minute(self.g.hub._clock())==minute(clock(z['cutoff']))
                        if valid:return self.public(s,old,s['question'])
                        self.clear32(s);a=self.error(ValueError('goal_action_snapshot_changed_refresh'))
                    elif st=='REVIEW_REQUIRED' and s.get('review32'):
                        q=old['review'];pnd=s.get('pending');valid=self.g.j.view(o,t)['generation']==q['generation']
                        if 'review_minute' in q:valid=valid and minute(self.g.hub._clock())==q['review_minute']
                        with self.g.lock:
                            token=self.g.items.get(pnd['nonce']) if pnd else None
                            valid=valid and token is not None and token['expiry']>self.g.mono()
                        if valid:return self.public(s,old,s['question'])
                        self.clear_review(s);self.clear32(s);a=self.error(ValueError('goal_action_review_changed_refresh'))
                    else:return super().step(o,t,sid,revision,action,p)
                    if a!=old:s['rev']+=1;s['last']=a;s['question']=a.get('question')
                    return self.public(s,a,s['question'])
            except ERR as e:return self.error(e)
        if action not in OPS32:
            # Do not discard an ongoing custom confirmation until the parent invokes it.
            if action!='confirm':
                with self.lock:
                    s=self.sessions.get(sid)
                    if s and s['owner']==o and s['rev']==revision:
                        try:self.auth(o,t);self.clear32(s)
                        except ERR as e:return self.error(e)
            return super().step(o,t,sid,revision,action,p)
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                need(type(revision) is int and s['rev']==revision,'stale_session_revision')
                need(action in self.allowed32(s),'action_not_available');exact(p,OPS32[action]);p=deepcopy(p)
                self.clear_review(s);self.clear31(s);s.pop('review32',None)
                try:a=self.run32(o,t,s,action,p)
                except ERR as e:a=self.error(e)
                s['rev']+=1;s['expiry']=self.mono()+self.ttl;s['last']=a;s['question']=a.get('question')
                return self.public(s,a,s['question'])
        except ERR as e:return self.error(e)
    def wrap(self,s,q,m):
        a=self.review(s,q,m)
        if a['status']=='REVIEW_REQUIRED':s['review32']=m
        return a
    def run32(self,o,t,s,k,p):
        g=self.g;r=s['record'];turns=s['turns']
        if k=='goal_action_status':
            self.clear32(s);return g.goal_action_status(o,t,r)
        if k=='goal_action_draft':
            self.clear32(s);need(not s.get('replan_pending29') and not s.get('risk') and not s.get('risk_error'),'complete_active_replan_or_risk_review_before_new_reservation')
            a=g.goal_action_draft(o,t,r,turns)
            if a['status']=='GOAL_ACTION_DRAFT_ONLY':
                need(a['packet']['plan_digest']==s['plan_digest'],'refresh_selected_goal_before_reservation');s['draft32']=a
            return a
        if k=='goal_action_review':
            z=s.get('draft32');need(z and z['packet_hash']==p['packet_hash'],'current_action_draft_required')
            return self.wrap(s,g.goal_action_review(o,t,r,turns,**p),'goal_action_accept')
        if k=='goal_action_cancel_review':
            self.clear32(s);return self.wrap(s,g.goal_action_cancel_review(o,t,r,p['bundle']),'cancel_accept')
        if k=='goal_action_settlement_draft':
            self.clear32(s);a=g.goal_action_settlement_draft(o,t,r,**p)
            if a['status']=='GOAL_ACTION_SETTLEMENT_DRAFT_ONLY':s['settle32']=a
            return a
        if k=='goal_action_settlement_review':
            z=s.get('settle32');need(z and z['packet_hash']==p['packet_hash'],'current_actual_report_draft_required')
            a=z['packet'];return self.wrap(s,g.goal_action_settlement_review(o,t,r,a['bundle'],a['task'],**p),'advance_accept')
        if k=='goal_action_feedback_draft':
            self.clear32(s);a=g.goal_action_feedback_draft(o,t,r,p['goal'])
            if a['status']=='GOAL_ACTION_FEEDBACK_DRAFT_ONLY':s['feedback32']=a
            return a
        if k=='goal_action_feedback_review':
            z=s.get('feedback32');need(z and z['packet_hash']==p['packet_hash'],'current_linked_completion_draft_required')
            a=z['packet'];return self.wrap(s,g.goal_action_feedback_review(o,t,r,a['goal'],observed_at=a['observed_at'],**p),'goal_action_feedback_accept')
        raise ValueError('unsupported_action')
