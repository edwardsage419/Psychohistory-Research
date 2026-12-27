"""Read-only, authenticated product risk facade on PF25's existing goal history."""
from product25 import GoalHistory,localdate,ERR,safe,need,hashval
from goal25 import day,validate,LIMIT
from workspace24 import draft
from risk26 import risk,switching,scenarios,POINT,BOX
from methods26 import selected
def card(s,a):
    # Display conditional feasibility, not subjective probability.
    labels={t['id']:t['label'] for t in s['tasks']};periods={p['id']:p for p in s['periods']}
    states={'ROBUST_FEASIBLE_OUTER_BOX':'在所申报上下界内均有可行的粗计划',
            'ROBUST_INFEASIBLE_OUTER_BOX':'即使采用有利边界，仍无法满足明确约束',
            'CONDITIONAL_WITHIN_OUTER_BOX':'在该范围内结论取决于条件',
            'POINT_FEASIBLE_CONDITIONAL':'按已申报固定条件可安排',
            'POINT_INFEASIBLE':'按已知约束无法安排','UNKNOWN':'资料或计算不足'}
    def caption(f):
        if f[0]=='tasks':return '“'+labels[f[1]]+'”的'+('资金需求' if f[2]=='cash_minor' else '投入时间')
        p=periods[f[1]];return p['start']+'至'+p['end']+'（不含结束日）的'+('可用' if f[2]=='capacity' else '必须保留')+('资金' if f[3]=='cash_minor' else '时间')
    unknown=a['unresolved'];q=None
    if unknown and any(x['status'] in ('UNKNOWN','CONDITIONAL_WITHIN_OUTER_BOX') for x in a['rows']):q='请确认'+caption(unknown[0]['field'])+'的有效数值或范围。'
    elif not unknown:
        varying=[e for e in a['evidence'] if e['status']=='RESOLVED_DECLARED_RANGE' and any(x['state']=='CURRENT_DECLARED' and x['lo']!=x['hi'] for x in e['sources'])]
        if len(varying)==1 and any(x['status']=='CONDITIONAL_WITHIN_OUTER_BOX' for x in a['rows']):q='是否核对'+caption(varying[0]['field'])+'会改变结果的临界值？'
    return dict(rows=[dict(paths=x['paths'],conclusion=states[x['status']]) for x in a['rows']],question=q,question_count=int(q is not None),
                reminder='仅为声明条件下的资源分析。没有估计事件概率，也没有自动选择或执行方案。')

class KnowledgeRiskHistory(GoalHistory):
    def check_date(self,s):
        validate(s);need(day(s['as_of'])==localdate(self.hub._clock(),s['timezone_offset_minutes']),'refresh_scenario_before_current_analysis')
    def method_lookup(self,owner,token,ids):
        try:
            with self.lock,self.j.tx() as db:
                self.j.read(db,owner,token);need(isinstance(ids,list) and 1<=len(ids)<=5 and len(set(ids))==len(ids),'bounded_method_lookup')
                return safe('LOCAL_METHOD_CARDS_ONLY',**selected(ids),record_write=False)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def risk_preview(self,owner,token,turns,scenario,profile,action,model=POINT):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                self.j.read(db,owner,token);self.check_date(scenario)
                a=risk(scenario,profile,action,model);a['input_source_hash']=draft(turns)['source_hash'];a['card']=card(scenario,a);return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def saved_goal_risk(self,owner,token,record,plan_digest,profile,action,model=POINT):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);r=self.goal_record(s,record);v=r['versions'][-1];need(v['digest']==plan_digest,'stale_goal_plan_digest')
                b=v['body'];sc=b['scenario'];self.check_date(sc);a=risk(sc,profile,action,model)
                a['saved_plan_assessment']=next(x for x in a['rows'] if x['paths']==b['chosen'])
                a['goal_plan_digest']=v['digest'];a['generation']=g;a['card']=card(sc,a);return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def switch_preview(self,owner,token,scenario,profile,field,chosen,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                self.j.read(db,owner,token);self.check_date(scenario);a=switching(scenario,profile,field,chosen,action)
                if a['threshold'] is not None:
                    from decimal import Decimal
                    n=a['threshold'];unit=a['unit']
                    shown=str(n)+'分钟' if unit=='minutes' else format(Decimal(n)/100,'f')+' '+unit.removeprefix('minor:')
                    a['card']=dict(conclusion=('最少需要 ' if a['status']=='MIN_FEASIBLE_CAPACITY' else '最多可承担 ')+shown,
                               reminder='临界值只适用于其余条件固定的试算，不代表真实预算或费用。')
                else:a['card']=dict(conclusion='在所列范围内没有已证明的临界值。')
                return a
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def scenario_preview(self,owner,token,scenario,profile,definitions,action,preference=None):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                self.j.read(db,owner,token);self.check_date(scenario);return scenarios(scenario,profile,definitions,action,preference)
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def risk_aware_stage(self,owner,token,record,turns,plan_digest,profile,risk_action,model,request,date_action):
        """Read-only near-term check, visibly separate from whole-path risk."""
        try:
            assessment=self.saved_goal_risk(owner,token,record,plan_digest,profile,risk_action,model)
            if assessment['status']!='RISK_COMPARISON_ONLY':return assessment
            need(assessment['generation']==request['generation'],'risk_or_stage_generation_changed')
            row=assessment['saved_plan_assessment'];status=row['status']
            if status in ('ROBUST_INFEASIBLE_OUTER_BOX','POINT_INFEASIBLE'):
                return safe('GOAL_PATH_BLOCKED_UNDER_DECLARED_CONDITIONS',risk_status=status,stage_evaluated=False,
                    reason='whole_path_has_hard_gap_under_declared_model',selected=None,record_write=False)
            result=self.current_stage_trial(owner,token,record,turns,plan_digest,request,date_action)
            if result['status']=='DATED_COMPARISON_ONLY':
                result['whole_path_risk_status']=status;result['risk_profile_hash']=assessment['profile_hash']
                result['whole_path_guaranteed']=False
                result['qualification']='CURRENT_NATIVE_WINDOW_ONLY; FUTURE_PATH_REMAINS_CONDITIONAL_ON_DECLARED_EVIDENCE'
            return result
        except ERR as e:return safe('UNKNOWN',reason=str(e),record_write=False)
