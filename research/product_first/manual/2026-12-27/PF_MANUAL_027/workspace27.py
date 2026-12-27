"""In-memory, authenticated interaction router over PF23–26. No new parser or solver."""
from copy import deepcopy
import secrets
import threading
import time
from product26 import KnowledgeRiskHistory
from product25 import SAVE_GOAL, OBS_ACTION
from product24 import DATED_ACTION, EXPORT_ACTION
from product23 import SAVE_RETRO, ERR, safe, need, hashval
from workspace24 import FORM_ACTION, exact
from goal25 import ACTION as SCENARIO_ACTION
from risk26 import RISK_ACTION, POINT, BOX
from surface27 import present as surface

ROUTES={'resource':'核算资金和时间','goal':'规划长期目标','feedback':'复盘已有结果'}
ACTIONS={
    'resource':('text','resource_draft','resource_confirm','date_context','date_trial'),
    'goal':('text','goal_compare','goal_review','goal_progress','goal_risk','goal_stage','goal_stage_trial','outcome_review','goal_export','goal_delete_review'),
    'feedback':('text','retro_review','retro_summary','retro_records','retro_life_review','retro_export'),
    'undetermined':('text','choose_route')
}
SCHEMA={'text':'text','choose_route':'route','resource_draft':'','resource_confirm':'form action preferences',
        'date_context':'','date_trial':'action mapping dependencies options',
        'goal_compare':'scenario action','goal_review':'record prior chosen','goal_progress':'record',
        'goal_risk':'profile action model','goal_stage':'','goal_stage_trial':'action mapping options',
        'outcome_review':'revision kind obs_id prior report','goal_export':'action','goal_delete_review':'plan_digest report_head',
        'retro_review':'record','retro_summary':'','retro_records':'','retro_life_review':'record prior kind change','retro_export':'action',
        'confirm':'action review_hash','cancel':'','view':''}

class UnifiedSession:
    def __init__(self,g:KnowledgeRiskHistory,*,mono=time.monotonic,ttl=900,limit=32):
        need(callable(mono) and type(ttl) is int and 1<=ttl<=3600 and type(limit) is int and 1<=limit<=64,'session_bounds')
        self.g=g;self.mono=mono;self.ttl=ttl;self.limit=limit;self.sessions={};self.lock=threading.RLock()
    def clear_review(self,s):
        p=s.pop('pending',None)
        if p:
            with self.g.lock:self.g.items.pop(p['nonce'],None)
    def cleanup(self):
        for sid,s in list(self.sessions.items()):
            if s['expiry']<=self.mono():self.clear_review(s);del self.sessions[sid]
    def error(self,e):
        return safe('UNKNOWN',reason=str(e),record_write=False)
    def auth(self,o,t):self.g.j.view(o,t)
    def actions(self,s):
        return list(ACTIONS[s['route']])+(['choose_route'] if s['route']!='undetermined' else [])+(['confirm'] if s.get('pending') else [])+['view','cancel']
    def ui_actions(self,s,a):
        # Keep unavailable operations out of the ordinary interface. API rejects stale/invalid inputs separately.
        root=['text','choose_route','cancel']
        if s.get('pending'):return ['confirm','cancel','text']
        route=s['route']
        if route=='resource':
            root+=['resource_draft','resource_confirm']
            if s.get('form'):root+=['date_context']
            if s.get('date'):root+=['date_trial']
        elif route=='goal':
            root+=['goal_compare','goal_progress']
            if s.get('comparison'):root+=['goal_review']
            if s.get('record'):
                root+=['goal_stage','goal_risk','outcome_review','goal_export','goal_delete_review']
                if s.get('stage') and not s.get('risk_error'):root+=['goal_stage_trial']
            elif s.get('scenario'):root+=['goal_risk']
        elif route=='feedback':
            root+=['retro_summary','retro_records','retro_export']
            if a.get('save_preview_allowed'):root+=['retro_review']
            if a['status']=='RECORDS_ONLY' and a.get('records'):root+=['retro_life_review']
        return root
    def public(self,s,result,question=None):
        # Each display has at most one visible question, with all calculation evidence retained as detail.
        if question is None:
            question=result.get('presentation',{}).get('question') or result.get('card',{}).get('question') or result.get('question')
        result=deepcopy(result)
        result.pop('challenge',None)
        if result.get('status')=='REVIEW_REQUIRED':result.pop('digest',None)
        # Keep raw backend evidence available; callers render only this single question, never nested question fields twice.
        return dict(status=result['status'],session=s['sid'],revision=s['rev'],route=s['route'],
                    question=question,question_count=int(bool(question)),actions=self.actions(s),
                    detail=result,display=surface(s,result,question,self.ui_actions(s,result)),record_write=result.get('record_write',False),resource_ledger_write=False,
                    execution=False,commitment=False,training=False,ttl_seconds=max(0,int(s['expiry']-self.mono())))
    def direct(self,o,t,s,initial=False):
        a=self.g.ask(o,t,s['turns']);state=a.get('state') or a.get('last_valid_state') or {}
        raw_route={'plan':'resource','feedback':'feedback'}.get(state.get('kind'))
        if initial or s['route']=='undetermined':
            if raw_route:s['route']=raw_route
        if s['route']=='undetermined':
            return a,'你想核算资金和时间、规划长期目标，还是复盘已有结果？'
        if s['route']=='goal':
            return self.g.goal_draft(o,t,s['turns']),None
        if raw_route and raw_route!=s['route']:
            return safe('UNKNOWN',reason='intent_conflicts_with_selected_route',record_write=False),'这条信息属于另一类任务，是否另开一个任务？'
        return a,None
    def start(self,o,t,text):
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();need(len(self.sessions)<self.limit,'session_capacity')
                need(isinstance(text,str) and 1<=len(text)<=2000,'bounded_text')
                s=dict(sid=secrets.token_urlsafe(24),owner=o,rev=1,expiry=self.mono()+self.ttl,route='undetermined',turns=[text])
                a,q=self.direct(o,t,s,True)
                self.sessions[s['sid']]=s;s['last']=a;s['question']=q
                return self.public(s,a,q)
        except ERR as e:return self.error(e)
    def review(self,s,a,method,metadata=None):
        if a['status']!='REVIEW_REQUIRED':return a
        card=a['review'];ref=hashval([s['sid'],s['rev']+1,card])
        self.clear_review(s)
        s['pending']=dict(nonce=a['challenge'],digest=a['digest'],method=method,action=card['action'],ref=ref,metadata=metadata)
        return safe('REVIEW_REQUIRED',review=card,review_hash=ref,record_write=False)
    def request(self,s,p,form,dc,deps):
        need(dc and dc['status']=='DATE_CONTEXT_ONLY','date_context_required')
        return dict(packet_hash=hashval(form),generation=dc['generation'],basis_hash=dc['basis_hash'],
                    tasks=p['mapping'],dependencies=deps,options=p['options'])
    def step(self,o,t,sid,revision,action,p):
        try:
            with self.lock:
                self.auth(o,t);self.cleanup();s=self.sessions.get(sid)
                need(s and s['owner']==o,'session_unavailable')
                need(type(revision) is int and revision==s['rev'],'stale_session_revision')
                need(action in self.actions(s),'action_not_available')
                exact(p,SCHEMA[action]);p=deepcopy(p)
                if action=='view':return self.public(s,s['last'],s['question'])
                if action=='cancel':
                    self.clear_review(s);del self.sessions[sid];return safe('SESSION_CANCELLED',record_write=False)
                if action=='confirm':
                    r=s.get('pending');need(r and p['action']==r['action'] and p['review_hash']==r['ref'],'explicit_current_review_required')
                    a=getattr(self.g,r['method'])(o,t,r['nonce'],r['digest'],p['action'])
                    if a['status']=='GOAL_PLAN_SAVED_ONLY':
                        s['record']=r['metadata'];s['plan_digest']=a['plan_digest'];s.pop('risk',None);s.pop('risk_error',None);s.pop('stage',None)
                    if a.get('record_write'):s.pop('stage',None);s.pop('date',None)
                    if a['status']=='GOAL_LOGICALLY_DELETED':
                        for k in ('record','plan_digest','risk','risk_error','stage','scenario','comparison'):s.pop(k,None)
                    self.clear_review(s);q=None
                else:
                    # Any new editable/read action invalidates previous review before executing.
                    self.clear_review(s)
                    try:a,q=self.dispatch(o,t,s,action,p)
                    except ERR as e:a,q=self.error(e),None
                s['rev']+=1;s['expiry']=self.mono()+self.ttl;s['last']=a;s['question']=q
                return self.public(s,a,q)
        except ERR as e:return self.error(e)
    def dispatch(self,o,t,s,action,p):
        g=self.g;turns=s['turns'];q=None
        if action=='text':
            x=p['text'];need(isinstance(x,str) and 1<=len(x)<=2000 and len(turns)<16,'bounded_text')
            turns.append(x)
            must_recheck_risk=bool(s.get('record') and ('risk' in s or s.get('risk_error')))
            for k in ('form','date','scenario','comparison','risk','risk_error','stage'):s.pop(k,None)
            if must_recheck_risk:s['risk_error']=True
            return self.direct(o,t,s)
        if action=='choose_route':
            need(p['route'] in ROUTES,'explicit_route_required')
            for k in ('form','date','scenario','comparison','risk','risk_error','stage','record','plan_digest'):s.pop(k,None)
            s['route']=p['route']
            if s['route']=='goal':return g.goal_draft(o,t,turns),None
            if s['route']=='resource':return g.workspace_draft(o,t,turns),None
            a=g.ask(o,t,turns)
            q='请说明本人过去的计划和实际结果属于哪个时间段。' if a['status']=='NEEDS_CLARIFICATION' else None
            return a,q
        if action=='resource_draft':a=g.workspace_draft(o,t,turns)
        elif action=='resource_confirm':
            s.pop('form',None);s.pop('date',None)
            a=g.workspace_trial(o,t,turns,p['form'],p['action'],p['preferences'])
            if a['status']!='UNKNOWN':
                s['form']=p['form'];s.pop('date',None)
        elif action=='date_context':
            s.pop('date',None);need('form' in s,'confirmed_structured_form_required');a=g.date_context(o,t)
            if a['status']=='DATE_CONTEXT_ONLY':s['date']=a
        elif action=='date_trial':
            a=g.dated_trial(o,t,turns,s['form'],p['action'],self.request(s,p,s['form'],s.get('date'),p['dependencies']))
        elif action=='goal_compare':
            for k in ('scenario','comparison','risk','risk_error','stage','record','plan_digest'):s.pop(k,None)
            a=g.plan_compare(o,t,turns,p['scenario'],p['action'])
            if a['status']!='UNKNOWN':
                s['scenario']=p['scenario'];s['comparison']=a;s.pop('risk',None);s.pop('risk_error',None);s.pop('stage',None)
        elif action=='goal_review':
            need('scenario' in s and 'comparison' in s,'compare_before_review')
            a=self.review(s,g.plan_review(o,t,p['record'],p['prior'],turns,s['scenario'],p['chosen']),'plan_accept',p['record'])
        elif action=='goal_progress':
            a=g.goal_progress(o,t,p['record'])
            if a['status']=='GOAL_PROGRESS_ONLY':
                if s.get('record')!=p['record'] or s.get('plan_digest')!=a['progress']['plan_digest']:
                    s.pop('risk',None);s.pop('risk_error',None);s.pop('stage',None)
                s['record']=p['record'];s['plan_digest']=a['progress']['plan_digest']
        elif action=='goal_risk':
            # Risk bound to current saved record whenever one is attached.
            if s.get('record'):
                a=g.saved_goal_risk(o,t,s['record'],s['plan_digest'],p['profile'],p['action'],p['model'])
            else:a=g.risk_preview(o,t,turns,s['scenario'],p['profile'],p['action'],p['model'])
            if a['status']=='RISK_COMPARISON_ONLY':s['risk']=p;s.pop('risk_error',None)
            else:s.pop('risk',None);s['risk_error']=True
        elif action=='goal_stage':
            a=g.first_stage(o,t,s['record'],turns)
            if a['status']=='CURRENT_STAGE_DRAFT_ONLY':
                dc=g.date_context(o,t)
                if dc['status']=='DATE_CONTEXT_ONLY' and dc['generation']==a['generation'] and a['plan_digest']==s['plan_digest']:
                    s['stage']=dict(stage=a,date=dc);a=dict(a,date_context=dc)
                else:
                    s.pop('stage',None);a=safe('UNKNOWN',reason='fresh_matching_stage_basis_required',record_write=False)
            else:s.pop('stage',None)
        elif action=='goal_stage_trial':
            need(not s.get('risk_error'),'resolve_failed_risk_review_before_stage_trial');z=s['stage'];sd=z['stage'];req=self.request(s,p,sd['form'],z['date'],sd['dependencies'])
            if 'risk' in s:
                r=s['risk'];a=g.risk_aware_stage(o,t,s['record'],turns,s['plan_digest'],r['profile'],r['action'],r['model'],req,p['action'])
            else:a=g.current_stage_trial(o,t,s['record'],turns,s['plan_digest'],req,p['action'])
        elif action=='outcome_review':
            a=self.review(s,g.outcome_review(o,t,s['record'],p['revision'],p['kind'],p['obs_id'],p['prior'],p['report']),'outcome_accept')
        elif action=='goal_export':a=g.goal_export(o,t,s['record'],p['action'])
        elif action=='goal_delete_review':a=self.review(s,g.goal_delete_review(o,t,s['record'],p['plan_digest'],p['report_head']),'goal_delete_accept')
        elif action=='retro_review':a=self.review(s,g.retro_review(o,t,p['record'],turns),'retro_accept')
        elif action=='retro_summary':a=g.retro_summary(o,t)
        elif action=='retro_records':a=g.retrospective_records(o,t)
        elif action=='retro_life_review':a=self.review(s,g.life_review(o,t,p['record'],p['prior'],p['kind'],p['change']),'life_accept')
        elif action=='retro_export':a=g.retro_export(o,t,p['action'])
        else:raise ValueError('unsupported_action')
        return a,q
