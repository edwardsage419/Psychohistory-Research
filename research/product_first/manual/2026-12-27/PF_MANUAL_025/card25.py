"""Concise deterministic product cards for long-term goal comparison and reported progress."""
from collections import Counter
def compare_card(s,rows):
    labels={t['id']:t['label'] for t in s['tasks']};goals={g['id']:g['label'] for g in s['goals']}
    ps={x['id']:x for x in s['periods']}
    visible=[];counts=Counter(x['status'] for x in rows)
    for x in rows:
        expected=[dict(goal=goals[y['goal']],target=y['target'],unit=y['unit'],stated_estimate=y['stated_expected'],estimate_gap=y['stated_gap']) for y in x['forecast']]
        status={'FEASIBLE_UNDER_DECLARED_PERIOD_CAPS':'按已申报的分期上限可安排','UNKNOWN':'资料不足，尚不能确认','INFEASIBLE':'至少一项明确约束无法满足'}[x['status']]
        visible.append(dict(paths=x['paths'],status=status,expected=expected,current_tasks=[labels[k] for k in x.get('current_tasks',[])],
                         future_assumptions=x.get('future_assumptions',[])))
    prompt=None
    if counts['UNKNOWN'] and not counts['FEASIBLE_UNDER_DECLARED_PERIOD_CAPS']:
        fields=[tuple(m['field']) for x in rows if x['status']=='UNKNOWN' for m in x.get('missing',[])]
        if fields:
            fr=Counter(fields);field=max(dict.fromkeys(fields),key=lambda k:fr[k])
            if field[0]=='periods':
                p=ps[field[1]];u='资金' if field[3]=='cash_minor' else '时间'
                prompt=f'从{p["start"]}至{p["end"]}（不含结束日），'+('预计最多可投入多少' if field[2]=='capacity' else '必须保留多少')+u+'？'
            else:
                u='资金' if field[2]=='cash_minor' else '时间';prompt=f'“{labels[field[1]]}”需要多少{u}？'
        else:prompt='目前无法确认可行性，你希望先缩小计划范围吗？'
    elif counts['FEASIBLE_UNDER_DECLARED_PERIOD_CAPS']>1:prompt='你想进一步核对哪个方案的当前任务？'
    elif not counts['FEASIBLE_UNDER_DECLARED_PERIOD_CAPS']:prompt='你愿意调整期限、资源或任务范围中的哪一项？'
    return dict(feasible_under_assumptions=counts['FEASIBLE_UNDER_DECLARED_PERIOD_CAPS'],infeasible=counts['INFEASIBLE'],unresolved=counts['UNKNOWN'],
        rows=visible,question=prompt,question_count=int(prompt is not None),
        reminder='未来各期上限仅为用户假设；没有现在可用资金或日历可行的保证。')

def progress_card(goals):
    rows=[]
    for x in goals:
        actual='尚未报告成果' if x['last_observed_value'] is None else f"最近报告 {x['last_observed_value']}{x['unit']}（目标 {x['target']}{x['unit']}）"
        done='任务完成情况未知' if x['current_revision_completed_tasks'] is None else f"本人报告完成了当前版本的{len(x['current_revision_completed_tasks'])}项任务"
        rows.append(dict(goal=x['goal'],actual=actual,task_report=done,deadline='已有截止日前达到目标值的报告' if x['threshold_reported_before_deadline'] else '尚无截止日前达到目标值的报告'))
    return dict(rows=rows,reminder='计划、投入、任务完成和实际成果分别记录。')
