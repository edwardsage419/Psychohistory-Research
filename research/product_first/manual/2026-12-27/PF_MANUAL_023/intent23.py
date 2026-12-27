"""Bounded read-only natural-language product entry; no implicit fact or ledger writes."""
import re
from copy import deepcopy
from itertools import combinations
from psychohistory.semantic_compiler import BOUNDED, scalar

PERIODS={'本月':'本月','这个月':'本月','本周':'本周','这周':'本周','上周':'上周','上月':'上月','今天':'今天'}
P='(?:'+'|'.join(PERIODS)+')'
Q=r'@\d+@'
NAME=r'[\u4e00-\u9fffA-Za-z]{1,18}?'
BLOCK=re.compile(r'不是|不|没|未|如果|假设|可能|大概|预计|至少|最多|超过|或者|以前|之后|朋友|别人|他人|取消|剩余|退|借|还|必须|已经|必要|原来|计划|实际|左右|每|各|和|以及|同时|只|或|到|至')
def label(x):
    if not re.fullmatch(NAME,x) or BLOCK.search(x): raise ValueError('请确认具体事项及其资源数量')
    return x
def split(text):
    for m in re.finditer(r'[^，。；！？;!?\n]+',text):
        a,b=m.span()
        while a<b and text[a].isspace():a+=1
        while b>a and text[b-1].isspace():b-=1
        if a<b: yield a,text[a:b]
def tokenise(a,c,turn):
    out=[];vals={};last=0
    for i,m in enumerate(BOUNDED.finditer(c)):
        k=f'@{i}@';v=scalar(m,100)
        if v['amount'] is None:raise ValueError('请确认可用于计算的确切数量或范围')
        vals[k]={'amount':v['amount'],'dimension':'minutes' if v['dimension'] else 'cash','currency':v['currency'],'unit':v['unit'],'surface':m[0],'turn':turn,'span':[a+m.start(),a+m.end()]}
        out.extend([c[last:m.start()],k]);last=m.end()
    return ''.join(out)+c[last:],vals
def key(v):
    return 'minutes' if v['dimension']=='minutes' else 'cash:'+str(v['currency'] or 'unspecified')
def guard_value(v): return v['amount']>=0
def amount_map(vs):
    r={}
    for v in vs:r[key(v)]=r.get(key(v),0)+v['amount']
    return r
def scope(s,v):
    p=PERIODS[v]
    if s['period'] and s['period']!=p:raise ValueError('请确认这次涉及哪个时间段')
    s['period']=p
def task(s,name,vs):
    name=label(name)
    if name in s['tasks'] or len(s['tasks'])>=12:raise ValueError('请确认事项是否重复或是对原计划的修改')
    if len({key(v) for v in vs})!=len(vs):raise ValueError('请确认同一事项的资源是否重复')
    s['tasks'][name]=vs
def parse_turn(s,text,n):
    if not isinstance(text,str) or not text.strip() or len(text)>2000:raise ValueError('请提供简短的决策描述')
    in_tasks=False;seen_capacity=set();seen_mandatory=set()
    for a,cl in split(text):
        c,vs=tokenise(a,cl,n)
        def m(p):return re.fullmatch(p,c)
        def get(k):return vs[k]
        if (z:=m(r'我?('+P+r')我?(?:临时)?(?:只有|有|只能腾出|可用)(@\d+@)(?:和(@\d+@))?(?:可支配现金|预算|时间)?')):
            if s['kind']=='feedback':raise ValueError('请分开当前计划和历史复盘')
            s['kind']='plan';scope(s,z[1])
            for k in z.groups()[1:]:
                if k:
                    v=get(k);d=key(v)
                    if d in seen_capacity:raise ValueError('请确认资源总额')
                    seen_capacity.add(d);s['cap'][d]=v
            in_tasks=False
        elif (z:=m(r'(?:已经确定有|必要支出|必须保留)('+Q+r')(?:必要支出|处理已有任务|用于已有任务)?')):
            if s['kind']!='plan':raise ValueError('请先给出资源总额与期间')
            v=get(z[1]);d=key(v)
            if d in seen_mandatory or (d in s['mandatory'] and n>0):raise ValueError('请确认是追加还是替换必要支出')
            seen_mandatory.add(d);s['mandatory'][d]=v;in_tasks=False
        elif (z:=m(r'原来('+Q+r')的任务还是要做')):
            v=get(z[1]);old=s['mandatory'].get(key(v))
            if not old or old['amount']!=v['amount']:raise ValueError('请确认原有承诺的数量')
            in_tasks=False
        elif (z:=m(r'(?:还有)?('+Q+r')退款没到账')):
            if s['kind']!='plan' or get(z[1])['dimension']!='cash':raise ValueError('请确认未到账退款金额')
            s['pending'].append(get(z[1]));in_tasks=False
        elif (z:=m(r'('+NAME+r')(价格|费用|用时|工时)改成('+Q+r')')):
            name=label(z[1]);v=get(z[3]);old=s['tasks'].get(name)
            if not old:raise ValueError('请确认要修改哪个事项')
            expected='cash' if z[2] in ('价格','费用') else 'minutes'
            matches=[i for i,x in enumerate(old) if key(x)==key(v) and x['dimension']==expected]
            if len(matches)!=1:raise ValueError('请确认被修改的金额、币种或工时')
            i=matches[0];s['revisions'].append({'task':name,'before':old[i],'after':v});old[i]=v;in_tasks=False
        elif (z:=m(r'我?('+P+r')计划(?:投入)?('+Q+r')('+NAME+r')')):
            if s['kind'] or n>0:raise ValueError('请确认要复盘的单一事项')
            v=get(z[2])
            if v['dimension']!='minutes':raise ValueError('请确认计划投入的时间')
            s['kind']='feedback';scope(s,z[1]);s['feedback']={'subject':label(z[3]),'planned':v,'observed':None,'outcome':None}
        elif (z:=m(r'我?('+P+r')计划('+NAME+r')('+Q+r')')):
            if s['kind'] or n>0:raise ValueError('请确认要复盘的单一事项')
            v=get(z[3])
            if v['dimension']!='minutes':raise ValueError('请确认计划投入的时间')
            s['kind']='feedback';scope(s,z[1]);s['feedback']={'subject':label(z[2]),'planned':v,'observed':None,'outcome':None}
        elif (z:=m(r'实际(?:记录了|用了|投入了)('+Q+r')')):
            if s['kind']!='feedback' or s['feedback']['observed'] is not None or get(z[1])['dimension']!='minutes':raise ValueError('请确认实际观察对应的计划')
            s['feedback']['observed']=get(z[1])
        elif (z:=m(r'(?:我没有记录(?:题目|任务)?完成量|(?:题目|任务)?完成量仍未知)')):
            if s['kind']!='feedback':raise ValueError('请确认对应的历史计划')
            s['feedback']['outcome']=None
        elif (z:=m(r'允许保存('+P+r')记录')):
            if s['kind']!='feedback':raise ValueError('请确认要保存的记录')
            scope(s,z[1]);s['authorize_preview']=True;s['authorization_evidence']={'turn':n,'span':[a,a+len(cl)],'surface':cl}
        elif m(r'(?:都能买吗|能否同时完成|能都做吗|够吗|能否完成|能一起做吗|可以吗|能否同时买下)'):
            if s['kind']!='plan':raise ValueError('请先给出资源和事项')
            in_tasks=False
        else:
            z=m(r'我?(?:想|打算|计划)(?:买)?(.+)')
            if z:body=z[1];in_tasks=True
            elif in_tasks:body=c
            else:raise ValueError('请确认这句话对应的事项、时间或资源')
            if s['kind']!='plan':raise ValueError('请先给出资源总额与期间')
            # One task with two dimensions. Otherwise compose independent items.
            if (p:=re.fullmatch(r'('+NAME+r')(?:需要|要)('+Q+r')和('+Q+r')',body)):
                task(s,p[1],[get(p[2]),get(p[3])])
            else:
                for item in body.split('和'):
                    p=re.fullmatch(r'('+Q+r')的('+NAME+r')',item)
                    if p:task(s,p[2],[get(p[1])]);continue
                    p=re.fullmatch(r'('+NAME+r')(?:需要|要)?('+Q+r')',item)
                    if not p:raise ValueError('请确认各事项分别需要多少资源')
                    # Strip explicit verb instead of using it as identity.
                    name=re.sub(r'(?:需要|要)$','',p[1])
                    task(s,name,[get(p[2])])
    return s

def calculate(s):
    if s['kind']=='feedback':
        f=s['feedback'];p=f['planned']['amount'];a=f['observed']['amount'] if f['observed'] else None
        return dict(status='REVIEW_READY' if a is not None else 'PARTIAL',planned_minutes=p,observed_minutes=a,delta_minutes=None if a is None else a-p,learning_outcome=None,causal_improvement=None,counterfactual=None,prospectively_frozen=False,save_preview_allowed=s['authorize_preview'] and a is not None,question=None if a is not None else '实际投入了多少时间？')
    if s['kind']!='plan' or not s['cap'] or not s['tasks']:raise ValueError('请确认预算或时间，以及希望完成的事项')
    mandatory=amount_map(s['mandatory'].values());desired=amount_map(v for x in s['tasks'].values() for v in x)
    ks=set(s['cap'])|set(mandatory)|set(desired)
    cash_keys={k for k in ks if k.startswith('cash:')}
    # Mixed or unspecified alongside explicit currencies: no cross-currency conversion or assumed identity.
    if len(cash_keys)>1:raise ValueError('请确认使用同一币种的金额，或分别提供各币种预算')
    dimensions={}
    for k in sorted(ks):
        cap=s['cap'].get(k,{}).get('amount');req=mandatory.get(k,0)+desired.get(k,0)
        dimensions[k]=dict(capacity=cap,mandatory=mandatory.get(k,0),desired=desired.get(k,0),required=req,shortfall=None if cap is None else max(0,req-cap))
    unknown=[k for k,v in dimensions.items() if v['capacity'] is None]
    gap=any(v['shortfall'] for v in dimensions.values())
    status='INSUFFICIENT' if gap else 'PARTIAL' if unknown else 'FEASIBLE_FOR_REPORTED_RESOURCE_ONLY'
    opts=[]
    if not unknown:
        names=list(s['tasks']);fits=[]
        for n in range(len(names)+1):
            for combo in combinations(names,n):
                used=amount_map(v for name in combo for v in s['tasks'][name])
                if all(mandatory.get(k,0)+used.get(k,0)<=s['cap'][k]['amount'] for k in ks):fits.append(frozenset(combo))
        # Inclusion-maximal feasible sets, no inferred priorities or ranking.
        for u in fits:
            if not any(u<w for w in fits):opts.append({'tasks':sorted(u),'chosen':False})
    return dict(status=status,dimensions=dimensions,pending_counted=False,alternatives=opts,priority=None,calendar_feasibility=None,question='请确认缺少的资源总额。' if unknown else None)

def evaluate(turns):
    s=dict(kind=None,period=None,cap={},mandatory={},tasks={},pending=[],revisions=[],feedback=None,authorize_preview=False,authorization_evidence=None)
    if not isinstance(turns,list) or not 1<=len(turns)<=16:return dict(status='UNKNOWN',question='请提供有限的决策对话',record_write=False)
    for n,t in enumerate(turns):
        try:
            nxt=parse_turn(deepcopy(s),t,n);result=calculate(nxt);s=nxt
        except (ValueError,TypeError,KeyError,OverflowError) as e:
            return dict(status='NEEDS_CLARIFICATION',question=str(e),record_write=False,failed_turn=n,last_valid_state=s if n else None)
    return dict(**result,state=s,record_write=False,scope='READ_ONLY_RESEARCH_CANDIDATE',sources=turns)
