"""Deterministic Chinese presentation of bounded calculations; no new domain assertions."""
from decimal import Decimal
def display(n,key):
    if n is None:return '未知'
    if key=='minutes':
        h,m=divmod(abs(n),60)
        return ('负' if n<0 else '')+(f'{h}小时' if h else '')+(f'{m}分钟' if m or not h else '')
    unit={'cash:unspecified':'元（币种未明确）','cash:CNY':'人民币元','cash:TWD':'新台币','cash:USD':'美元','cash:EUR':'欧元','cash:HKD':'港元','cash:JPY':'日元','cash:GBP':'英镑','cash:AUD':'澳元','cash:CAD':'加元','cash:KRW':'韩元'}.get(key,'金额单位')
    return format(Decimal(n)/100,'f')+unit

def present(a):
    st=a['status'];q=a.get('question');s=a.get('state',{})
    if st=='NEEDS_CLARIFICATION' or st=='UNKNOWN':
        reply='这条描述还不足以安全计算。'
    elif s.get('kind')=='feedback':
        p=display(a['planned_minutes'],'minutes');o=display(a['observed_minutes'],'minutes');d=a['delta_minutes']
        reply=f"{s['period']}的{s['feedback']['subject']}，原计划投入{p}，实际记录{ o }。"
        if d is not None:reply+=('实际少投入'+display(-d,'minutes')+'。' if d<0 else '实际多投入'+display(d,'minutes')+'。' if d>0 else '投入时间与计划一致。')
        reply+='学习或任务效果尚无记录，无法评价效率。'
        if a['save_preview_allowed']:reply+='可以进入保存确认，当前仍未写入记录。'
    else:
        reply={'INSUFFICIENT':'按你已提供的资源，当前方案无法全部完成。','PARTIAL':'可以先核算已知资源；完整可行性仍有未知。','FEASIBLE_FOR_REPORTED_RESOURCE_ONLY':'按你当前给出的资源总额，可以覆盖这些事项。'}[st]
        for k,v in a['dimensions'].items():
            reply+=f" 需要{display(v['required'],k)}（含已有承诺{display(v['mandatory'],k)}），可用{display(v['capacity'],k)}。"
            if v['shortfall']:reply+=f" 缺少{display(v['shortfall'],k)}。"
        if s.get('pending'):reply+=' 未到账退款未计入可用资金。'
        if st=='INSUFFICIENT' and a['alternatives']:
            examples=a['alternatives'][:3]
            reply+=' 仅按已报告的资源，可保留的事项组合包括：'+'；'.join('、'.join(x['tasks']) or '暂不添加新事项' for x in examples)+'。'
            if len(a['alternatives'])>3:reply+=f" 共{len(a['alternatives'])}种，尚未确定优先级。"
        reply+=' 尚未验证具体日程、账户和其他未报告限制。'
    return dict(reply=reply,question=q,questions=1 if q else 0,record_write=False)
