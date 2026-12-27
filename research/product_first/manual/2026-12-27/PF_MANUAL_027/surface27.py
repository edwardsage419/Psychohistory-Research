"""Pure local presentation: one visible question, concise results and relevant next actions."""
from decimal import Decimal

ROUTE_LABELS={'resource':'资金与时间','goal':'长期目标','feedback':'历史复盘','undetermined':'待确认任务'}
LABELS={
 'text':'补充或更正描述','choose_route':'选择任务类型','resource_draft':'查看待确认数值',
 'resource_confirm':'确认本次试算范围','date_context':'核对当前账户与日历','date_trial':'试算具体时段',
 'goal_compare':'比较候选方案','goal_review':'查看保存前确认','goal_progress':'查看已有目标',
 'goal_risk':'核对可能变化的条件','goal_stage':'查看当前阶段任务','goal_stage_trial':'核对当前阶段安排',
 'outcome_review':'查看成果记录前确认','goal_export':'导出目标记录','goal_delete_review':'查看删除前确认',
 'retro_review':'查看复盘保存前确认','retro_summary':'查看历史复盘','retro_records':'查看已有记录',
 'retro_life_review':'更正、撤回或删除记录','retro_export':'导出有效复盘','confirm':'确认当前操作',
 'cancel':'结束本次任务','view':'刷新当前结果'}
HEADLINES={
 'INSUFFICIENT':'资源存在明确缺口','PARTIAL':'已核算可确认部分','FEASIBLE_FOR_REPORTED_RESOURCE_ONLY':'已报告资源可以覆盖',
 'FEASIBLE_FOR_LISTED_TOTALS':'列明的资源总量可以覆盖','NEEDS_CLARIFICATION':'还需确认一项信息',
 'UNKNOWN':'当前无法确认','DRAFT_ONLY':'请确认本次试算范围','GOAL_DRAFT_ONLY':'请明确目标结果和期限',
 'DATE_CONTEXT_ONLY':'当前账户与时间窗口已核对','DATED_COMPARISON_ONLY':'具体时段试算完成',
 'GOAL_COMPARISON_ONLY':'长期方案比较完成','RISK_COMPARISON_ONLY':'条件变化分析完成',
 'GOAL_PATH_BLOCKED_UNDER_DECLARED_CONDITIONS':'已声明条件下存在硬约束缺口',
 'CURRENT_STAGE_DRAFT_ONLY':'当前阶段待安排','REVIEW_READY':'复盘差额已核算',
 'REVIEW_REQUIRED':'请核对即将保存或更改的内容','GOAL_PLAN_SAVED_ONLY':'条件性计划已保存',
 'GOAL_OUTCOME_REPORTED_ONLY':'本人报告的成果已保存','GOAL_PROGRESS_ONLY':'当前目标进展',
 'SAVED_RETROSPECTIVE_ONLY':'本人报告的复盘已保存','DESCRIPTIVE_REVIEW_ONLY':'历史投入复盘',
 'RECORDS_ONLY':'当前有效历史记录','GOAL_EXPORT_ONLY':'目标记录已准备导出','EXPORT_ONLY':'复盘已准备导出',
 'GOAL_LOGICALLY_DELETED':'目标记录已逻辑删除','RETRO_LOGICALLY_DELETED':'复盘已逻辑删除',
 'RETRO_CORRECTED_REPORTED_ONLY':'历史报告已更正','RETRO_WITHDRAWN':'历史报告已撤回'}

def present(s,a,question,available):
    st=a['status'];route=s['route'];body=[];primary=[]
    scenario=s.get('scenario') or {};task_labels={x['id']:x['label'] for x in scenario.get('tasks',[])}
    form=s.get('form') or s.get('stage',{}).get('stage',{}).get('form') or {}
    task_labels.update({x['id']:x['label'] for x in form.get('items',[])})
    path_labels={x['id']:'＋'.join(task_labels.get(k,k) for k in x['tasks']) or '暂缓行动' for x in scenario.get('paths',[])}
    def names(ids,labels):return '、'.join(labels.get(x,x) for x in ids) or '未新增事项'
    if a.get('presentation',{}).get('reply'):body.append(a['presentation']['reply'])
    elif st=='DRAFT_ONLY':
        body.append('已保留原文数量候选，币种、归属及条件仍需核对。只确认希望试算的范围。')
        primary=['resource_confirm']
    elif st=='GOAL_DRAFT_ONLY':
        body.append('可以先明确目标、截止日期，再比较具体行动及各期资源。')
        primary=['goal_compare','goal_progress']
    elif st in ('INSUFFICIENT','PARTIAL','FEASIBLE_FOR_LISTED_TOTALS'):
        for k,v in a.get('dimensions',{}).items():
            scale=100 if k=='cash_minor' else 1
            unit=(a.get('currency') or '未明确币种')+'金额单位' if k=='cash_minor' else '分钟'
            def f(n):return '未知' if n is None else format(Decimal(n)/scale,'f')+' '+unit
            body.append('已知至少需要 '+f(v['known_required_lower'])+'；可用 '+f(v['capacity'])+'；已知缺口至少 '+f(v['known_shortfall_lower'])+'。')
        body.append('未到账资金不计入；具体日程与其他未报告限制仍需核对。')
    elif st=='DATED_COMPARISON_ONLY':
        for r in a.get('rows',[]):body.append(names(r['tasks'],task_labels)+'：'+{'FEASIBLE':'可安排','INFEASIBLE':'无法安排','UNKNOWN':'未知','NOT_EVALUATED':'未验证'}.get(r['status'],r['status']))
        body.append('当前已授权资源快照的只读试算，没有预留资源。')
        if 'whole_path_risk_status' in a:body.append('后续阶段仍受已申报条件限制，当前阶段可行不保证全部目标完成。')
    elif st=='GOAL_COMPARISON_ONLY':
        for r in a.get('card',{}).get('rows',[]):
            body.append(names(r['paths'],path_labels)+'：'+r['status'])
            for e in r.get('expected',[]):
                v=e['stated_estimate'];body.append(e['goal']+'的目标 '+str(e['target'])+e['unit']+'；本人估计 '+('未知' if v is None else str(v)+e['unit'])+'。')
        body.append(a['card']['reminder']);primary=['goal_review']
    elif st=='RISK_COMPARISON_ONLY':
        for r in a.get('card',{}).get('rows',[]):body.append(names(r['paths'],path_labels)+'：'+r['conclusion'])
        body.append(a['card']['reminder'])
    elif st=='GOAL_PROGRESS_ONLY':
        for r in a['progress']['card']['rows']:body.extend([r['actual'],r['task_report']])
        body.append(a['progress']['card']['reminder']);primary=['outcome_review','goal_compare']
    elif st=='DESCRIPTIVE_REVIEW_ONLY':
        for r in a['groups']:
            v=r['totals'];body.append(r['subject']+'：'+('报告期间重叠或口径不同，不能直接合计。' if v is None else f"计划 {v['planned_minutes']} 分钟，实际 {v['observed_minutes']} 分钟。"))
        body.append('投入差异无法直接证明效率或成果变化。')
    elif st=='REVIEW_REQUIRED':
        body.append(a['review'].get('warning') or a['review'].get('storage_note') or '请明确确认当前记录与操作范围。')
        primary=['confirm']
    elif st=='UNKNOWN':
        body.append('当前条件不足、内容不匹配或授权已过期。请重新核对相关输入。')
    elif st=='GOAL_PATH_BLOCKED_UNDER_DECLARED_CONDITIONS':
        body.append('已声明的后续条件无法支持该路径，本次没有确认当前阶段可执行。')
    if st=='REVIEW_REQUIRED':
        # Never imply the initial authorization commits anything. Exact action appears separately.
        body.append('等待你的明确确认；此时未保存或更改记录。')
    elif a.get('record_write'):
        body.append('只处理已确认的本人记录；没有预留、付款或训练操作。')
    if st=='NEEDS_CLARIFICATION':primary=['choose_route'] if route=='undetermined' else ['text']
    if route=='resource' and not s.get('pending'):
        primary+=['date_trial'] if s.get('date') else ['date_context'] if s.get('form') else ['resource_draft','text']
    if route=='goal' and not s.get('pending'):
        primary+=['goal_stage_trial'] if s.get('stage') and not s.get('risk_error') else ['goal_risk'] if s.get('risk_error') else ['goal_stage','goal_risk','outcome_review'] if s.get('record') else ['goal_review'] if s.get('comparison') else ['goal_compare','goal_progress']
    if route=='feedback' and not s.get('pending'):
        primary+=['retro_review'] if a.get('save_preview_allowed') else ['retro_summary','text']
    # Compact primary controls; secondary navigation optional. No invented preference/rank.
    ordered=list(dict.fromkeys(x for x in primary if x in available))[:3]
    return dict(title=HEADLINES.get(st,'当前任务'),route=ROUTE_LABELS[route],body=body,question=question,
                primary=[dict(action=x,label=LABELS[x]) for x in ordered],
                secondary=[dict(action=x,label=LABELS[x]) for x in available if x not in ordered and x not in ('view',)],
                review_action=a.get('review',{}).get('action') if st=='REVIEW_REQUIRED' else None,
                review_hash=a.get('review_hash') if st=='REVIEW_REQUIRED' else None,
                ledger_write=False)
