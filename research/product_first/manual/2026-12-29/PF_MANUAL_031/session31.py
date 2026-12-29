"""PF31 local session extension. A new entry and home navigation remain read-only."""
from copy import deepcopy
from product23 import ERR,need,hashval
from workspace24 import exact
from session30 import LiveResourceSession,money,resource_lines

OPS={'decision_home':'','home_goal':'packet_hash record','home_feedback':'packet_hash',
     'live_intake_draft':'','live_intake_confirm':'packet_hash extra patches action preferences',
     'live_intake_native':'comparison_hash mapping dependencies options action'}
LABEL={'decision_home':'查看个人决策首页','home_goal':'打开所选目标','home_feedback':'查看已有复盘',
       'live_intake_draft':'使用已登记资源','live_intake_confirm':'确认列明事项及额外必留量',
       'live_intake_native':'核对具体账户和时段'}

class ProductWindowSession(LiveResourceSession):
    def clear31(self,s):
        for k in ('intake31','intake_input31','home31','native31'):s.pop(k,None)
    def allowed31(self,s):
        result=['decision_home']
        if s.get('home31'):result+=['home_goal','home_feedback']
        if s['route']=='resource':
            result+=['live_intake_draft']
            if s.get('intake31'):result+=['live_intake_confirm']
            if s.get('intake_input31') and s['intake_input31']['result']['native_eligible']:result+=['live_intake_native']
        return result
    def actions(self,s):return super().actions(s)+self.allowed31(s)
    def direct(self,o,t,s,initial=False):
        # A successful bounded source extraction can prefill the draft. Explicit action is still required before comparison.
        if initial and s['turns']==['查看个人决策首页']:
            a=self.g.decision_home(o,t)
            if a['status']=='DECISION_HOME_ONLY':s['home31']=a
            return a,None
        if s['route'] in ('resource','undetermined'):
            a=self.g.live_intake(o,t,s['turns'])
            if a['status']=='LIVE_INTAKE_DRAFT_ONLY':
                s['route']='resource';s['intake31']=a
                return a,a['question']
        return super().direct(o,t,s,initial)
    def public(self,s,result,question=None):
        if result.get('record_write'):self.clear31(s)
        a=super().public(s,result,question);d=a['display'];st=result['status'];extra=[] if s.get('pending') else self.allowed31(s)
        preferred=None
        if st=='DECISION_HOME_ONLY':
            z=result['packet'];d['title']='个人决策首页'
            r=z['resource'];d['body']=resource_lines(r['packet']) if 'packet' in r else ['当前资源未知，可先更新报告。']
            for row in z['goals']:
                mode=('当前条件计划（已绑定资源）' if row['resource_binding_current'] else '当前条件计划（资源尚待核对）') if row['projection_current'] else '历史计划，需重新核对'
                d['body'].append('、'.join(row['labels'])+'：'+mode+'，已有 '+str(row['observations'])+' 条有效成果报告。')
            d['body'].append('已有 '+str(z['feedback']['active_count'])+' 条有效复盘；均为本人报告。')
            preferred='home_goal' if z['goals'] else 'home_feedback'
        elif st=='LIVE_INTAKE_DRAFT_ONLY':
            z=result['packet'];f=z['source']['form'];d['title']='使用已登记资源核算'
            d['body']=['只核算 '+f['period']+' 内已报告的短视窗，截至 '+z['window']['calculation_through']+'。']
            for k in f['dimensions']:
                v=f['capacity'][k];label=money(v,z['currency_candidate']) if k=='cash_minor' else str(v)+' 分钟'
                d['body'].append('已登记资源保守上限：'+label+'。')
            for x in f['items']:
                parts=[]
                for k in f['dimensions']:
                    v=x[k];parts.append('数量未知' if v is None else money(v,z['currency_candidate']) if k=='cash_minor' else str(v)+' 分钟')
                d['body'].append(x['label']+'：'+'，'.join(parts))
            if f['currency'] is None and 'cash_minor' in f['dimensions']:d['body'].append('原文币种未明确；请确认按账本币种 '+z['currency_candidate']+' 核算。')
            d['body'].append('新事项和额外必留资源需明确确认，未到账款项不计。')
            preferred='live_intake_confirm'
        elif st=='LIVE_INTAKE_COMPARISON_ONLY':
            q=result['comparison'];d['title']={'INSUFFICIENT':'当前保守资源范围不足','PARTIAL':'已核算可确认部分','FEASIBLE_FOR_LISTED_TOTALS':'当前列明总量可覆盖'}[q['status']]
            d['body']=[]
            for k,v in q['dimensions'].items():
                fmt=lambda n:'未知' if n is None else money(n,q['currency']) if k=='cash_minor' else str(n)+' 分钟'
                d['body'].append('已知至少需要 '+fmt(v['known_required_lower'])+'；保守上限 '+fmt(v['capacity'])+'；相对上限缺口至少 '+fmt(v['known_shortfall_lower'])+'。')
            d['body'].append('只适用于已报告短视窗，未来资源、具体账户与连续时段尚未证明。')
            if result['native_eligible']:preferred='live_intake_native'
            else:preferred='live_intake_confirm'
        elif st=='DATED_COMPARISON_ONLY' and 'intake_comparison_hash' in result:
            ids={x['id']:x['label'] for x in s['intake_input31']['result']['confirmed_form']['items']}
            d['body']=['、'.join(ids[k] for k in r['tasks'])+'：'+{'FEASIBLE':'具体账户和时段有见证','INFEASIBLE':'本次条件下不可安排','UNKNOWN':'未知','NOT_EVALUATED':'未验证'}[r['status']] for r in result['rows']]
            d['body'].append('仅只读试算已确认事项，无付款、预约或资源预留。')
        if preferred in extra:
            d['secondary']=d['primary']+d['secondary'];d['primary']=[dict(action=preferred,label=LABEL[preferred])];extra.remove(preferred)
        d['secondary'] += [dict(action=k,label=LABEL[k]) for k in extra]
        # Custom cards expose a small relevant action set; full API actions remain available.
        if st in ('DECISION_HOME_ONLY','LIVE_INTAKE_DRAFT_ONLY','LIVE_INTAKE_COMPARISON_ONLY') or (st=='DATED_COMPARISON_ONLY' and 'intake_comparison_hash' in result):
            wanted={'DECISION_HOME_ONLY':['home_goal','home_feedback','text','choose_route'],
                    'LIVE_INTAKE_DRAFT_ONLY':['text','choose_route','decision_home'],
                    'LIVE_INTAKE_COMPARISON_ONLY':['live_intake_confirm','text','decision_home'],
                    'DATED_COMPARISON_ONLY':['live_intake_confirm','text','decision_home']}[st]
            choices={x['action']:x for x in d['secondary']}
            d['secondary']=[choices[k] for k in wanted if k in choices][:3]
        return a

    def dispatch(self,o,t,s,k,p):
        # Prevent alternative route actions from carrying old live confirmations.
        self.clear31(s)
        return super().dispatch(o,t,s,k,p)
    def step(self,o,t,sid,revision,action,p):
        if action=='view':
            try:
                with self.lock:
                    self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                    need(type(revision) is int and s['rev']==revision,'stale_session_revision');exact(p,'')
                    last=s['last'];st=last['status']
                    if st=='DECISION_HOME_ONLY':
                        a=self.g.decision_home(o,t)
                        if a['status']=='DECISION_HOME_ONLY':s['home31']=a
                        else:self.clear31(s)
                    elif st in ('LIVE_INTAKE_DRAFT_ONLY','LIVE_INTAKE_COMPARISON_ONLY') or (st=='DATED_COMPARISON_ONLY' and 'intake_comparison_hash' in last):
                        z=s.get('intake31');fresh=self.g.live_intake(o,t,s['turns'])
                        if z and fresh['status']=='LIVE_INTAKE_DRAFT_ONLY' and fresh['packet_hash']==z['packet_hash']:return self.public(s,last,s['question'])
                        self.clear31(s);a=self.error(ValueError('intake_snapshot_changed_refresh'))
                    else:return super().step(o,t,sid,revision,action,p)
                    if a!=last:s['rev']+=1;s['last']=a;s['question']=a.get('question')
                    return self.public(s,a,s['question'])
            except ERR as e:return self.error(e)
        if action not in OPS:
            # Legacy special actions bypass dispatch; invalidate custom packets even if they are only reads.
            from session30 import OPS as O30
            from session28 import EXTRA as O28
            from session29 import EXTRA as O29
            # Parent dispatch covers standard actions; handle extension routes and confirm separately.
            if action in O30 or any(action in x for x in O28.values()) or action in O29 or action=='confirm':
                with self.lock:
                    s=self.sessions.get(sid)
                    if s and s['owner']==o and s['rev']==revision:
                        try:self.auth(o,t);self.clear31(s)
                        except ERR:return self.error(ValueError('session_unavailable'))
            return super().step(o,t,sid,revision,action,p)
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();s=self.sessions.get(sid);need(s and s['owner']==o,'session_unavailable')
                need(type(revision) is int and s['rev']==revision,'stale_session_revision');need(action in self.allowed31(s),'action_not_available')
                exact(p,OPS[action]);p=deepcopy(p);self.clear_review(s)
                try:a=self.run31(o,t,s,action,p)
                except ERR as e:a=self.error(e)
                s['rev']+=1;s['expiry']=self.mono()+self.ttl;s['last']=a;s['question']=a.get('question')
                return self.public(s,a,s['question'])
        except ERR as e:return self.error(e)
    def reset_route(self,s,new):
        # Keep identity/turns/revision only. Do not inherit staged edits or stale risk/review state.
        for k in list(s):
            if k not in ('sid','owner','rev','expiry','turns','last','question','route'):s.pop(k,None)
        s['route']=new
    def run31(self,o,t,s,k,p):
        g=self.g;turns=s['turns']
        if k=='decision_home':
            self.clear31(s);a=g.decision_home(o,t)
            if a['status']=='DECISION_HOME_ONLY':s['home31']=a
        elif k in ('home_goal','home_feedback'):
            need(s['home31']['packet_hash']==p['packet_hash'],'current_home_packet_required')
            a=getattr(g,k)(o,t,**p)
            if a['status']=='GOAL_PROGRESS_ONLY':
                self.reset_route(s,'goal');s['record']=p['record'];s['plan_digest']=a['progress']['plan_digest']
            elif a['status']=='RECORDS_ONLY':self.reset_route(s,'feedback')
        elif k=='live_intake_draft':
            # A different resource trial must not inherit an ordinary form or exact dated mapping.
            self.reset_route(s,'resource');a=g.live_intake(o,t,turns)
            if a['status']=='LIVE_INTAKE_DRAFT_ONLY':s['intake31']=a
        elif k=='live_intake_confirm':
            s.pop('intake_input31',None);s.pop('native31',None)
            need(s['intake31']['packet_hash']==p['packet_hash'],'current_intake_packet_required')
            a=g.live_intake_confirm(o,t,turns,**p)
            if a['status']=='LIVE_INTAKE_COMPARISON_ONLY':s['intake_input31']=dict(result=a,params=p)
        elif k=='live_intake_native':
            z=s['intake_input31'];need(hashval(z['result'])==p['comparison_hash'],'current_comparison_required')
            a=g.live_intake_native(o,t,turns,z['params'],**p)
        else:raise ValueError('unsupported_action')
        return a
