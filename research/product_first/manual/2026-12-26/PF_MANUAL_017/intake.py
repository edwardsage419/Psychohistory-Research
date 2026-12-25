"""Bounded, evidence-bearing report intake. No model services or authorization.
Only explicit clause grammar supported; unparsed text stays unresolved.
"""
import re
from decimal import Decimal,InvalidOperation
from segments import port,registry,log_init,bytask,taskkey,status_item,deepcopy
# A compositional quantity slot with separate role and unit. No fuzzy keyword search.
NUM=r'(?P<num>[0-9]{1,9}(?:\.[0-9]{1,2})?)'
MONEY=r'(?P<unit>人民币|元)'
TIME=r'(?P<unit>小时|分钟)'
PREFIXES={
 '本次已付':('payment','delta',MONEY),'累计已付':('payment','cumulative',MONEY),'已付':('payment','ambiguous',MONEY),
 '本次已工作':('work','delta',TIME),'累计已工作':('work','cumulative',TIME),'已工作':('work','ambiguous',TIME),
 '经过':('calendar_elapsed','elapsed',TIME),'剩余费用不超过':('remaining_cash','upper_bound',MONEY),'还需支付':('remaining_cash','estimate',MONEY),
 '剩余工时不超过':('remaining_work','upper_bound',TIME),'还需工作':('remaining_work','estimate',TIME),
}
STATE={'尚未完成':'PARTIAL','已完成':'COMPLETE','已停止':'STOPPED'}
ALIASES=('已付','已工作')
def quantity(v,unit):
    d=Decimal(v)*(100 if unit in ('元','人民币') else 60 if unit=='小时' else 1)
    if d!=d.to_integral_value() or d<0 or d>10**9:raise ValueError('quantity_not_exact_or_bounded')
    return int(d)
def exact_clause(clause):
    if clause in STATE:return dict(role='task_status',mode='declared',value=STATE[clause],unit=None,quantity_span=None)
    m=re.fullmatch('退款'+NUM+MONEY+'(?P<state>未到账|已到账)',clause)
    if m:return dict(role='refund',mode='pending' if m['state']=='未到账' else 'received_claim',value=quantity(m['num'],m['unit']),unit='minor',surface_unit=m['unit'],quantity_span=list(m.span('num')))
    for pre,(role,mode,unit) in sorted(PREFIXES.items(),key=lambda x:-len(x[0])):
        m=re.fullmatch(re.escape(pre)+NUM+unit,clause)
        if m:return dict(role=role,mode=mode,value=quantity(m['num'],m['unit']),unit='minor' if m['unit'] in ('元','人民币') else 'minutes',surface_unit=m['unit'],quantity_span=list(m.span('num')))
    return None
def clauses(text):
    # Split only explicit boundaries; no dropping unknown nonempty content.
    return [(m.group().strip(),m.start()+len(m.group())-len(m.group().lstrip()),m.end()-len(m.group())+len(m.group().rstrip())) for m in re.finditer(r'[^，,。；;\n]+',text) if m.group().strip()]
def target_candidates(p,name):
    hits=set()
    for bid,b in p['bundles'].items():
        if b['status'] not in ('HELD','RECONCILED'):continue
        for e in b['selection']:
            for alias,t in e.get('tasks',{}).items():
                if alias==name or t==name:hits.add((bid,t))
    return sorted(hits)
def draft(state,text):
    out=dict(status='UNKNOWN',fields=[],unparsed=[],target=None,conditional={},question=None,record_write=False,authority='NONE',execution=False,resource_ledger_write=False,commitment=False,training=False)
    if not isinstance(text,str) or not 1<=len(text)<=600:
        out['question']='请用一句话说明哪项计划有新的进度。';return out
    p=port(state);cs=clauses(text)
    if not cs:
        out['question']='请说明是哪项计划。';return out
    name,a,z=cs[0];targets=target_candidates(p,name)
    if len(targets)!=1:
        out['question']='你说的是哪一项已保存的计划？';out['target_candidates']=[list(t) for t in targets]
        return out
    bid,tid=targets[0];out['target']=dict(bundle=bid,task=tid,span=[a,z],text=name)
    b=p['bundles'][bid];item=registry(p)['items'].get(taskkey(bid,tid))
    # A read-only local copy; PF16 imports do not modify the actual journal.
    l=log_init(deepcopy(p));known=bytask(l,taskkey(bid,tid))
    out['conditional']['prior_reported']=known if item is not None else None
    out['qualification']='仅基于本地已记录报告和原文候选的条件计算；未记录历史仍可能未知，不构成实际累计余额。'
    for clause,a,z in cs[1:]:
        try:f=exact_clause(clause)
        except (ValueError,InvalidOperation):f=None
        if f is None or (f.get('surface_unit')=='元' and (p['basis'] is None or p['basis']['currency']!='CNY')):
            out['unparsed'].append(dict(span=[a,z],text=clause));continue
        q=f.pop('quantity_span')
        f.update(span=[a,z],text=clause,quantity_span=[a+q[0],a+q[1]] if q else None)
        out['fields'].append(f)
    grouped={}
    for f in out['fields']:grouped.setdefault(f['role'],[]).append(f)
    conflicts=[k for k,v in grouped.items() if len(v)>1] # cannot infer append vs replace
    out['conflicts']=conflicts
    # Arithmetic only for individual unambiguous candidate fields; no authorization or current-balance claim.
    for role,field in (('payment','gross_paid'),('work','minutes')):
        fs=grouped.get(role,[])
        if len(fs)==1:
            f=fs[0]
            if f['mode']=='delta':out['conditional'][field+'_if_confirmed']=known[field]+f['value']
            elif f['mode']=='cumulative' and f['value']>=known[field]:out['conditional'][field+'_if_confirmed']=f['value']
            elif f['mode']=='cumulative' and f['value']<known[field]:conflicts.append(role)
    for role in ('remaining_cash','remaining_work'):
        fs=grouped.get(role,[])
        if len(fs)==1:out['conditional'][role]=dict(value=fs[0]['value'],mode=fs[0]['mode'])
    rf=grouped.get('refund',[])
    if len(rf)==1:out['conditional']['refund_claim']=dict(mode=rf[0]['mode'],value=rf[0]['value'],available_increment=0,qualification='需独立核销到账与新余额')
    # Terminal task has no path to fresh payment/work; a refund claim may be considered separately.
    if item is not None and status_item(item)!='PARTIAL' and any(k in grouped for k in ('payment','work','remaining_cash','remaining_work','task_status')):
        out['conditional']={'prior_reported':out['conditional']['prior_reported']}
        out['status']='NEEDS_CLARIFICATION';out['question']='这项任务已结束。你是在更正旧报告，还是说另一项任务？';return out
    if conflicts:
        out['conditional']={'prior_reported':out['conditional']['prior_reported']}
        out['status']='NEEDS_CLARIFICATION';out['question']='这些重复或较小的数字是在更正旧记录，还是新增本次发生的金额或工时？';return out
    if out['unparsed']:
        out['conditional']={'prior_reported':out['conditional']['prior_reported']}
        out['status']='NEEDS_CLARIFICATION';out['question']='这段内容可能改变计算，请确认未识别部分是已发生、预计发生，还是更正旧记录。';return out
    ambiguous=[f['role'] for f in out['fields'] if f['mode']=='ambiguous']
    if ambiguous:
        out['status']='NEEDS_CLARIFICATION';out['question']='你说的金额或工时是本次新增，还是包含以前记录的累计数？';return out
    if 'task_status' in grouped and grouped['task_status'][0]['value'] in ('COMPLETE','STOPPED') and any(f['value']>0 for role in ('remaining_cash','remaining_work') for f in grouped.get(role,[])):
        out['conditional']={'prior_reported':out['conditional']['prior_reported']}
        out['status']='NEEDS_CLARIFICATION';out['question']='你说任务已结束，同时还有待付金额或剩余工时。是否仍有未完成事项？';return out
    if not out['fields']:
        out['question']='请说明本次付款、实际工作或任务完成情况。';return out
    out['status']='DRAFT_ONLY'
    # A separate explicit preview requires receipt identity/actual timestamp, exclusive labor interval,
    # residual upper bound and current account report. A language candidate alone never commits.
    needs=[]
    if 'payment' in grouped:needs.append('扣款凭据、时间和新余额')
    if 'work' in grouped:needs.append('实际独占工作时段')
    if rf and rf[0]['mode']=='received_claim':needs.append('到账凭据、原付款身份、到账时间和新余额')
    if any(k in grouped for k in ('payment','work','remaining_cash','remaining_work','task_status')):needs.append('剩余承诺是否完整')
    out['confirmation_required_before_reconciliation']=needs
    out['question']='请核对'+'、'.join(needs)+'，再决定是否保存。' if needs else None
    return out
