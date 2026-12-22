"""PF12: bounded source-bound Chinese dated trial. No ledger authority.
Composes PF9 roles with date/account clauses and reuses PF11 exact solver.
All labels denote hypothetical user-reported resources, not verified identities.
"""
from datetime import datetime, timedelta, timezone
from itertools import product
from copy import deepcopy
from hashlib import sha256
import re
from role_chart import chart,clauses,parse,native_sources,Unknown,require,scope
from psychohistory.semantic_compiler import BOUNDED,scalar
from dated_accounts import solve
from readback import Gateway,norm,hashval,no,req,Refused

TZ=timezone(timedelta(hours=8))
ACT='仅核对此次日期账户试算'
# Lexical atoms, no task-name vocabulary. Restrict account aliases to unambiguous
# single identifiers, rather than swallowing negation or third-party modifiers.
A=r'(?:[A-Z][A-Z0-9]{0,3}|甲|乙|丙|丁)'
LABEL=r'[\u4e00-\u9fffA-Za-z]{1,18}'
Q=r'[^，。；！？;!?\n]+?'
DAY=r'(?:今天|明天|后天|\d{4}年\d{1,2}月\d{1,2}日)'
CLOCK=r'(?:[0-9]{1,2}点(?:[0-9]{1,2}分)?|[0-9]{1,2}:[0-9]{2})'
STAMP=DAY+CLOCK
# Single date inherited by interval end only; no inferred midnight rollover.
END=r'(?:'+DAY+r')?'+CLOCK
SEP='，。；！？;!?\n'
POLICY={'只用上述账户':'accounts','各任务开始时付款':'payment',
        '按列出时段试算':'calendar','仅试算列出的新任务和事项':'scope'}
def money(s):
    m=BOUNDED.fullmatch(s);require(m is not None,'exact_money_required')
    q=scalar(m,100);require(q['dimension']==0 and q['currency']=='CNY' and q['amount'] is not None
      and q['lower']==q['upper'] and not q['qualifier'] and q['amount']>=0,'exact_cny_required')
    return q['amount']
def duration(s):
    # N-PF-P1-002 compound duration composition; each constituent must be
    # independently exact (native scalar). No omitted units or arithmetic guess.
    if re.fullmatch(r'[0-9]+小时[0-9]+分钟',s):
        a,b=re.fullmatch(r'([0-9]+)小时([0-9]+)分钟',s).groups()
        require(int(b)<60,'noncanonical_compound_minutes')
        return duration(a+'小时')+duration(b+'分钟')
    m=BOUNDED.fullmatch(s);require(m is not None,'exact_duration_required')
    q=scalar(m,100);require(q['dimension']==1 and q['amount'] is not None and q['lower']==q['upper']
      and not q['qualifier'] and q['amount']>0,'exact_positive_duration_required')
    return q['amount']
def stamp(s,anchor,inherit=None):
    m=re.fullmatch(r'('+DAY+r')?('+CLOCK+r')',s);require(m is not None,'date_time_required')
    day,clock=m.groups()
    if day in ('今天','明天','后天'):d=anchor+timedelta(days=('今天','明天','后天').index(day))
    elif day:d=datetime.strptime(day,'%Y年%m月%d日').date()
    else:require(inherit is not None,'explicit_day_required');d=inherit
    if ':' in clock:h,n=map(int,clock.split(':'))
    else:
        h,n=re.fullmatch(r'(\d+)点(?:(\d+)分)?',clock).groups();h,n=int(h),int(n or 0)
    return datetime(d.year,d.month,d.day,h,n,tzinfo=TZ)
def slices(raw):
    # Keep ASCII grouping comma within the quantity atom; other ASCII commas
    # fail closed. Each nonseparator character belongs to a clause receipt.
    for m in re.finditer('[^'+SEP+']+',raw):
        s=m[0].strip();a=m.start()+len(m[0])-len(m[0].lstrip())
        if s:yield s,a,a+len(s)
def clause(s,anchor):
    if s in POLICY:return ('policy',POLICY[s])
    def match(pattern):return re.fullmatch(pattern,s)
    m=match(f'({A})账户(?:余额|有)({Q})')
    if m:return ('opening',m[1],money(m[2]))
    m=match(f'({A})账户(?:保留|至少留)({Q})')
    if m:return ('reserve',m[1],money(m[2]))
    m=match(f'({LABEL})(从|付款账户改成)({A})账户(付款)?')
    if m:
        require((m[2]=='从' and m[4]=='付款') or (m[2]!='从' and m[4] is None),'payer_role')
        return ('payer_edit' if m[2]!='从' else 'payer',m[1],m[3])
    m=match(f'({STAMP})到({END})(有空|可用|已占用)')
    if m:
        a=stamp(m[1],anchor);b=stamp(m[2],anchor,a.date())
        require(a<b,'reverse_or_implicit_midnight')
        return ('occupied' if m[3]=='已占用' else 'available',a.isoformat(timespec='minutes'),b.isoformat(timespec='minutes'))
    m=match(f'(?:计划|假设)({STAMP})从({A})账户转({Q})到({A})账户(?:({STAMP})到账|到账时间未知)')
    if m:return ('transfer',m[2],m[4],money(m[3]),stamp(m[1],anchor).isoformat(timespec='minutes'),
                 stamp(m[5],anchor).isoformat(timespec='minutes') if m[5] else None)
    m=match(f'({A})账户有({Q})未到账(?:预计({STAMP})到账)?')
    # money() for opening alternative must not swallow this role (handled via order before opening).
    if m:return ('receipt',m[1],money(m[2]),stamp(m[3],anchor).isoformat(timespec='minutes') if m[3] else None)
    m=match(f'({A})账户另有未反映预留({Q})')
    if m:return ('hold',m[1],money(m[2]))
    m=match(f'({A})账户({STAMP})另需付({Q})且未预留')
    if m:return ('due',m[1],money(m[3]),stamp(m[2],anchor).isoformat(timespec='minutes'))
    m=match(f'转账到账时间改为({STAMP})')
    if m:return ('arrival_edit',stamp(m[1],anchor).isoformat(timespec='minutes'))
    # Exact dimension-qualified edits with compound duration; bound subject
    # must already exist. Reject clauses with additional operators.
    m=match(f'({LABEL})(?:耗时|时间)改成({Q})')
    if m:return ('edit',m[1],1,duration(m[2]))
    m=match(f'({LABEL})费用改成({Q})')
    if m:return ('edit',m[1],0,money(m[2]))
    # Native PF9 compositional role parser, deduplicate semantically identical paths.
    candidates={}
    for path in chart(s):
        try:
            cs=clauses(path);require(len(cs)==1,'clause_boundary');x=parse(cs[0])
            k=x[0]
            if k in ('task','pool'):
                x=(k,x[1],{str(d):t.value for d,t in x[2].items()})
            elif k=='edit':x=(k,x[1],x[2].dim,x[2].value)
            elif k not in ('query','deps'):continue
            candidates[hashval(x)]=x
        except Unknown:continue
    require(len(candidates)==1,'unresolved_clause:'+s)
    return next(iter(candidates.values()))

def collect(view,anchor):
    src=native_sources(view)
    st=dict(accounts={},tasks={},payer={},deps=[],pool={},period=None,available=[],occupied=[],holds=[],due=[],receipts=[],transfers=[],policy=[],history=[],source=[])
    for j,(raw,r) in enumerate(src):
        query=False;seen=set()
        for s,a,b in slices(raw):
            require(not query,'content_after_query')
            # Distinguish pending external amount before generic balance role.
            if '未到账' in s and re.fullmatch(f'({A})账户有({Q})未到账(?:预计({STAMP})到账)?',s):
                m=re.fullmatch(f'({A})账户有({Q})未到账(?:预计({STAMP})到账)?',s)
                x=('receipt',m[1],money(m[2]),stamp(m[3],anchor).isoformat(timespec='minutes') if m[3] else None)
            else:x=clause(s,anchor)
            k=x[0];receipt=dict(revision=r['revision'],span=[a,b],surface=s,role=k,parsed=x)
            st['source'].append(receipt)
            def put(mapping,key,val):require(key not in mapping,'duplicate_field:'+str(key));mapping[key]=val
            def edit(mapping,key,val,ident):
                require(j>0 and key in mapping and ident not in seen,'unknown_or_repeat_edit')
                st['history'].append(dict(field=ident,before=deepcopy(mapping[key]),after=val,source=receipt))
                mapping[key]=val;seen.add(ident)
            if k=='query':query=True
            elif k=='policy':
                require(x[1] not in st['policy'],'duplicate_policy');st['policy'].append(x[1])
            elif k in ('opening','reserve'):
                require(j==0,'balance_revision_requires_fresh_basis')
                put(st['accounts'].setdefault(x[1],{}),k,x[2])
            elif k=='task':
                require(j==0,'new_task_requires_new_trial')
                put(st['tasks'],x[1],x[2])
            elif k=='pool':
                require(j==0 and (x[1] is None or st['period'] in (None,x[1])),'mixed_or_revised_pool')
                if x[1]:st['period']=x[1]
                for d,v in x[2].items():put(st['pool'],d,v)
            elif k=='deps':
                require(j==0,'dependency_revision_requires_new_trial')
                for pair in x[1]:
                    require(pair not in st['deps'],'duplicate_dependency');st['deps'].append(pair)
            elif k=='payer':put(st['payer'],x[1],x[2])
            elif k=='payer_edit':edit(st['payer'],x[1],x[2],('payer',x[1]))
            elif k=='edit':
                require(x[1] in st['tasks'],'unknown_task')
                edit(st['tasks'][x[1]],str(x[2]),x[3],('quantity',x[1],x[2]))
            elif k in ('available','occupied'):
                require(j==0,'calendar_revision_requires_new_trial');st[k].append(list(x[1:]))
            elif k=='arrival_edit':
                require(len(st['transfers'])==1,'ambiguous_transfer')
                edit(st['transfers'][0],'arrival',x[1],('transfer_arrival',))
            elif k in ('transfer','receipt','hold','due'):
                require(j==0,'event_revision_requires_new_trial')
                key={'transfer':'transfers','receipt':'receipts','hold':'holds','due':'due'}[k]
                identity='event:'+str(len(st['source']))
                if k=='transfer':p=dict(id=identity,**{'from':x[1],'to':x[2]},minor=x[3],dispatch=x[4],arrival=x[5],kind='PROPOSED_TRANSFER')
                elif k=='receipt':p=dict(id=identity,account=x[1],minor=x[2],at=x[3],kind='PENDING_EXTERNAL_RECEIPT')
                elif k=='hold':p=dict(id=identity,account=x[1],minor=x[2],scope='UNREFLECTED_EXISTING_HOLD')
                else:p=dict(id=identity,account=x[1],minor=x[2],at=x[3],scope='UNHELD_MANDATORY_DEBIT')
                # Identical economic event is ambiguous, never duplicate-count it.
                require(not any({k:v for k,v in z.items() if k!='id'}=={k:v for k,v in p.items() if k!='id'} for z in st[key]),'duplicate_economic_event')
                st[key].append(p)
        require(any(z['revision']==r['revision'] for z in st['source']),'empty_turn')
    return st,[r['raw_sha256'] for _,r in src]

def candidate(view,now,anchor):
    now=now.astimezone(TZ).replace(second=0,microsecond=0)
    require(now.date()==anchor,'relative_date_anchor_changed')
    s,src=collect(view,anchor);pool=s['pool'];tasks=s['tasks'];accounts=s['accounts']
    require(s['period'] in ('本周','本月','今天') and set(pool)=={'0','1'} and 1<=len(tasks)<=6
            and all(set(t)=={'0','1'} for t in tasks.values()),'missing_joint_trial_capacity')
    require(set(s['payer'])<=set(tasks) and set(s['payer'].values())<=set(accounts),'unknown_payment_identity')
    sums={d:sum(t[d] for t in tasks.values()) for d in pool}
    aggregate={d:dict(capacity=pool[d],demand=sums[d],gap=max(0,sums[d]-pool[d])) for d in pool}
    frame=dict(aggregate=aggregate,state=s,source_sha256=src,qualification='REPORTED_TRIAL_PREMISES_ONLY',as_of=now.isoformat(timespec='minutes'))
    missing=[]
    for p,question in [('scope','是否只试算这些新任务及列出的事项？'),('accounts','是否只使用列出的账户？'),('payment','这些任务是否都在开始时付款？'),('calendar','是否只试算列出的空闲时段？')]:
        if p not in s['policy']:missing.append(question)
    if not accounts:missing.append('这次可以使用哪些账户？')
    for a,q in sorted(accounts.items()):
        if 'opening' not in q:missing.append(f'{a}账户当前报告余额是多少？')
        if 'reserve' not in q:missing.append(f'{a}账户需要保留多少人民币？')
    if not s['available']:missing.append('哪些日期和时间段有空？')
    if missing:return dict(frame,status='NEEDS_CLARIFICATION',question=missing[0],unresolved=missing)
    require(len(accounts)<=4,'account_limit')
    d0=now.replace(hour=0,minute=0)
    hi=(d0-timedelta(days=d0.weekday())+timedelta(days=7) if s['period']=='本周' else
        ((d0.replace(day=28)+timedelta(days=4)).replace(day=1) if s['period']=='本月' else d0+timedelta(days=1)))
    through=max(datetime.fromisoformat(x[1]) for x in s['available'])
    require(now<through<=hi and through-now<=timedelta(days=7),'outside_civil_trial_window')
    # Grid smallest supported aligned duration: use 15 minutes if needed.
    # No snapping; exact events not on grid return UNKNOWN.
    p=dict(as_of=frame['as_of'],through=through.isoformat(timespec='minutes'),step=15,currency='CNY',calendar='reported-trial',
       accounts={a:{**q,'basis':'reported:'+a,'currency':'CNY'} for a,q in accounts.items()},
       **{k:s[k] for k in ('available','occupied','holds','due','receipts','transfers')},
       dependencies=[list(x) for x in s['deps']],tasks={})
    opts=[n for n in sorted(tasks) if n not in s['payer']]
    require(len(accounts)**len(opts)<=32,'payment_candidate_limit')
    # All missing accounts enumerated only under explicit closed account scope.
    variants=[]
    for vals in product(sorted(accounts),repeat=len(opts)):
        mapping={**s['payer'],**dict(zip(opts,vals))}
        problem=deepcopy(p);problem['tasks']={n:dict(account=mapping[n],minor=t['0'],minutes=t['1'],
          release=p['as_of'],deadline=p['through'],pay_at='START',scope='NEW_UNCOMMITTED_TASK') for n,t in tasks.items()}
        base=solve(problem,False,node_limit=10000);cond=solve(problem,True,node_limit=10000) if p['transfers'] or p['receipts'] else None
        # Caps are hard as well as dated resources, but invalid inputs cannot
        # be masked by arithmetic sufficiency or insufficiency.
        def state(z):return z['status'] if z is not None else None
        def capped(z):
            if z and z['status']!='UNKNOWN' and any(x['gap'] for x in aggregate.values()):
                return dict(z,status='INFEASIBLE',reason='stated_aggregate_cap',placements=[])
            return z
        base,cond=capped(base),capped(cond)
        variants.append(dict(mapping=mapping,status=[state(base),state(cond)],problem=problem,base=base,conditional=cond))
    statuses=sorted({tuple(x['status']) for x in variants},key=str)
    if opts:
        # Partition only on possible statuses, no fabricated probabilities.
        # Minimize worst remaining status diversity; then total diversity.
        def rank(n):
            groups={}
            for v in variants:groups.setdefault(v['mapping'][n],set()).add(tuple(v['status']))
            return (max(map(len,groups.values())),sum(map(len,groups.values())),n)
        outcome=dict(frame,status='CONDITIONAL_INVARIANT' if len(statuses)==1 and 'UNKNOWN' not in statuses[0] else 'NEEDS_CLARIFICATION',
                     outcome_pairs=[list(x) for x in statuses],variant_count=len(variants),
                     unresolved=opts,question=None,variants=[{k:v[k] for k in ('mapping','status')} for v in variants])
        if outcome['status']=='NEEDS_CLARIFICATION':outcome['question']=f'{min(opts,key=rank)}从哪个账户付款？'
        return outcome
    v=variants[0]
    return dict(frame,status='DATED_TRIAL' if 'UNKNOWN' not in v['status'][:1] else 'UNKNOWN',outcome_pair=v['status'],
      question=('预计什么时候到账？' if v['conditional'] and v['conditional']['reason']=='conditional_arrival_unknown' else None),
      **{k:x for k,x in v.items() if k!='status'})

def readback_card(f):
    """Convenient human display; full machine frame remains bound to digest."""
    s=f['state'];a=f['aggregate']
    def yuan(n):return f'{n//100}.{n%100:02d}元'
    lines=[f"按报告条件试算，{s['period']}，基准{f['as_of']}（固定UTC+8）。",
           f"任务合计{yuan(a['0']['demand'])} / 上限{yuan(a['0']['capacity'])}；{a['1']['demand']} / {a['1']['capacity']}分钟。"]
    for n,q in sorted(s['accounts'].items()):
        lines.append(f"{n}账户：报告余额{yuan(q['opening']) if 'opening' in q else '未知'}，保留{yuan(q['reserve']) if 'reserve' in q else '未知'}。")
    for n,q in sorted(s['tasks'].items()):
        lines.append(f"{n}：{yuan(q['0'])}，{q['1']}分钟，付款账户{s['payer'].get(n,'未确定')}。")
    for k,label in [('available','可用'),('occupied','已占用')]:
        for start,end in s[k]:lines.append(f'{label}：{start} 至 {end}。')
    for x in s['transfers']:lines.append(f"假设转账：{x['from']}至{x['to']}，{yuan(x['minor'])}，转出{x['dispatch']}，到账{x['arrival'] or '未知'}。")
    for x in s['receipts']:lines.append(f"未到账：{x['account']}账户{yuan(x['minor'])}，到账{x['at'] or '未知'}。")
    for x in s['holds']:lines.append(f"另扣预留：{x['account']}账户{yuan(x['minor'])}。")
    for x in s['due']:lines.append(f"另扣未预留必付：{x['account']}账户{yuan(x['minor'])}，{x['at']}。")
    for t,p in s['deps']:lines.append(f'{t}须先完成{p}。')
    for x in s['history']:lines.append(f"已修订：{x['source']['surface']}。")
    mapping={'FEASIBLE':'有可行试算','INFEASIBLE':'列出条件下不可行','UNKNOWN':'未知'}
    if 'outcome_pair' in f:
        base,cond=f['outcome_pair'];lines.append('当前报告资金：'+mapping[base]+'。')
        if cond:lines.append('假设所有列出款项按时到账及转账完成：'+mapping[cond]+'。')
    elif f['status']=='CONDITIONAL_INVARIANT':
        lines.append('枚举的付款账户组合结论一致；账户未确定，不给具体排程。')
    if f.get('question'):lines.append(f['question'])
    lines.append('仅考虑列出的试算条件；未到账资金不计入当前可用余额，同刻先扣款再入账。未核实实际账户、日程和既有承诺，不执行或保存。')
    return dict(heading='账户和日期条件试算',lines=lines,action=ACT)

class LanguageGateway(Gateway):
    def __init__(self,hub,**kw):
        super().__init__(hub,**kw);self.anchor=hub._clock().astimezone(TZ).date()
    def _snapshot(self,b):
        f=norm(candidate(self._live(b),self.hub._clock(),self.anchor))
        return norm(dict(binding=b,version='pf12/1',frame=f,card=readback_card(f)))
    def review(self,b):
        try:
            with self.lock,self.hub._lock:
                s=self._snapshot(b);f=s['frame']
                if f['status']!='DATED_TRIAL':return no(f['status'],preview=f,review=s['card'])
                return no('REVIEW_REQUIRED',challenge=self._put('dated',s),readback_sha256=hashval(s),review=s['card'],preview=f)
        except (ValueError,TypeError,KeyError,IndexError,PermissionError,OverflowError) as e:return no('UNKNOWN',reason=str(e))
    def accept(self,b,challenge,readback_sha256,action):
        try:
            with self.lock,self.hub._lock:
                x=self._item(challenge,'dated',b,readback_sha256)
                req(action==ACT,'read_only_scope_required');del self.items[challenge]
                return no('DATED_READ_ONLY_COMPARISON',preview=deepcopy(x['snapshot']['frame']))
        except (ValueError,TypeError,KeyError,IndexError,PermissionError,OverflowError) as e:return no('UNKNOWN',reason=str(e))
