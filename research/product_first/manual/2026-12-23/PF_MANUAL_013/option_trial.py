"""PF13 comparison of mutually exclusive reported plans, source-bound research.
No runtime third-party model, training, authority, actual ledger or record.
PF12 lexical/date roles and PF11 dated constraint solver; exact affine envelope.
"""
from copy import deepcopy
from datetime import datetime,timedelta
from fractions import Fraction
from itertools import product
import re
from language_dated import TZ,A,LABEL,Q,STAMP,clause,money,stamp,slices
from role_chart import native_sources,require,Unknown
from dated_accounts import solve
from readback import Gateway,no,norm,hashval,req

PLAN=r'[甲乙丙丁A-D]'
ACT='仅核对这些互斥方案的试算'
QUERY={'这些方案怎么选','这些方案如何选择','怎么选','比较这些方案'}
POL={'这些方案互斥只选一个':'exclusive','收益按同一口径0到100分':'metric',
     '达到收益门槛后比较资源':'threshold_only'}
def benefit(s):
    if s=='未知':return None
    m=re.fullmatch(r'(\d{1,3})(?:到(\d{1,3}))?分',s)
    require(m is not None,'explicit_score_interval')
    lo,hi=int(m[1]),int(m[2] or m[1]);require(0<=lo<=hi<=100,'invalid_score_interval')
    return [lo,hi]
def role(s,anchor):
    if s in QUERY:return ('query',)
    if s in POL:return ('flag',POL[s])
    m=re.fullmatch(f'({LABEL})前置任务从({LABEL})改成({LABEL})',s)
    if m:return ('dependency_edit',m[1],m[2],m[3])
    m=re.fullmatch(f'方案({PLAN})包含({LABEL}(?:和{LABEL})*)',s)
    if m:
        ids=m[2].split('和');require(len(set(ids))==len(ids) and all(ids),'duplicate_task_membership')
        return ('plan',m[1],ids)
    m=re.fullmatch(f'方案({PLAN})收益(?:改成)?(未知|[0-9]+(?:到[0-9]+)?分)',s)
    if m:return ('benefit_edit' if '改成' in s else 'benefit',m[1],benefit(m[2]))
    m=re.fullmatch(r'收益门槛(?:为|改成)?(\d{1,3})分',s)
    if m:
        require(0<=int(m[1])<=100,'invalid_threshold')
        return ('threshold_edit' if '改成' in s else 'threshold',int(m[1]))
    m=re.fullmatch(r'(?:偏好改为|重新比较时)?(优先省钱|优先省时间|暂不确定偏好)',s)
    if m:return ('preference_edit' if s.startswith(('偏好改为','重新比较时')) else 'preference',
                 {'优先省钱':['cash'],'优先省时间':['time'],'暂不确定偏好':['unknown']}[m[1]])
    m=re.fullmatch(r'(?:偏好改为)?每省1小时愿意多花(.+?)(?:到(.+?))?',s)
    if m:
        # Both endpoints carry explicit units. Exact minor money/hour, not
        # inferred utility or normalized preference.
        lo=money(m[1]);hi=money(m[2]) if m[2] else lo
        require(lo<=hi and hi<=10**9,'invalid_willingness_rate')
        return ('preference_edit' if s.startswith(('偏好改为','重新比较时')) else 'preference',['rate',lo,hi])
    m=re.fullmatch(f'({A})账户有({Q})未到账(?:预计({STAMP})到账)?',s)
    if m:return ('receipt',m[1],money(m[2]),stamp(m[3],anchor).isoformat(timespec='minutes') if m[3] else None)
    x=clause(s,anchor)
    require(x[0]!='query','wrong_comparison_question')
    return x

def collect(view,anchor):
    source=native_sources(view)
    s=dict(pool={},period=None,tasks={},payer={},accounts={},available=[],occupied=[],holds=[],due=[],receipts=[],transfers=[],
           deps=[],policies=[],flags=[],plans={},benefits={},threshold=None,preference=None,history=[],source=[])
    for j,(raw,r) in enumerate(source):
        query=False;seen=set()
        for text,a,b in slices(raw):
            require(not query,'content_after_query')
            x=role(text,anchor);k=x[0]
            receipt=dict(revision=r['revision'],span=[a,b],surface=text,role=k,parsed=x);s['source'].append(receipt)
            def put(d,n,v):require(n not in d,'duplicate_field:'+str(n));d[n]=v
            def edit(d,n,v,ident):
                require(j>0 and n in d and ident not in seen,'unknown_or_duplicate_revision')
                s['history'].append(dict(field=ident,before=deepcopy(d[n]),after=v,source=receipt))
                d[n]=v;seen.add(ident)
            if k=='query':query=True
            elif k in ('policy','flag'):
                d=s['policies' if k=='policy' else 'flags'];require(x[1] not in d,'duplicate_policy');d.append(x[1])
            elif k=='pool':
                require(j==0 and s['period'] in (None,x[1]),'mixed_or_revised_pool')
                if x[1]:s['period']=x[1]
                for d,v in x[2].items():put(s['pool'],d,v)
            elif k=='task':
                require(j==0,'new_task_requires_fresh_trial');put(s['tasks'],x[1],x[2])
            elif k=='plan':
                require(j==0,'plan_membership_requires_fresh_trial');put(s['plans'],x[1],x[2])
            elif k=='benefit':put(s['benefits'],x[1],x[2])
            elif k=='benefit_edit':edit(s['benefits'],x[1],x[2],('benefit',x[1]))
            elif k in ('threshold','preference'):
                require(s[k] is None,'duplicate_'+k);s[k]=x[1]
            elif k in ('threshold_edit','preference_edit'):
                field=k.removesuffix('_edit');require(s[field] is not None,'unknown_prior_'+field)
                edit(s,field,x[1],(field,))
            elif k in ('opening','reserve'):
                require(j==0,'fresh_reported_basis_required');put(s['accounts'].setdefault(x[1],{}),k,x[2])
            elif k=='payer':put(s['payer'],x[1],x[2])
            elif k=='payer_edit':edit(s['payer'],x[1],x[2],('payer',x[1]))
            elif k=='edit':
                require(x[1] in s['tasks'],'unknown_task')
                edit(s['tasks'][x[1]],str(x[2]),x[3],('task',x[1],x[2]))
            elif k=='arrival_edit':
                require(len(s['transfers'])==1,'ambiguous_transfer')
                edit(s['transfers'][0],'arrival',x[1],('transfer_arrival',))
            elif k=='dependency_edit':
                a,b,c=x[1:];old=(a,b);new=(a,c);ident=('dependency',a,b,c)
                require(j>0 and all(y in s['tasks'] for y in (a,b,c)) and a!=c and b!=c and old in s['deps'] and new not in s['deps'] and ('dependency',a) not in seen,'invalid_dependency_revision')
                s['deps'][s['deps'].index(old)]=new;seen.add(('dependency',a))
                s['history'].append(dict(field=ident,before=old,after=new,source=receipt))
            elif k=='deps':
                require(j==0,'dependency_revision_requires_fresh_trial')
                for pair in x[1]:
                    require(pair not in s['deps'],'duplicate_dependency');s['deps'].append(pair)
            elif k in ('available','occupied'):
                require(j==0,'calendar_requires_fresh_trial');s[k].append(list(x[1:]))
            elif k in ('transfer','receipt','hold','due'):
                require(j==0,'event_requires_fresh_trial')
                key={'transfer':'transfers','receipt':'receipts','hold':'holds','due':'due'}[k]
                ident='event:'+str(len(s['source']))
                if k=='transfer':p=dict(id=ident,**{'from':x[1],'to':x[2]},minor=x[3],dispatch=x[4],arrival=x[5],kind='PROPOSED_TRANSFER')
                elif k=='receipt':p=dict(id=ident,account=x[1],minor=x[2],at=x[3],kind='PENDING_EXTERNAL_RECEIPT')
                elif k=='hold':p=dict(id=ident,account=x[1],minor=x[2],scope='UNREFLECTED_EXISTING_HOLD')
                else:p=dict(id=ident,account=x[1],minor=x[2],at=x[3],scope='UNHELD_MANDATORY_DEBIT')
                require(not any({k:v for k,v in z.items() if k!='id'}=={k:v for k,v in p.items() if k!='id'} for z in s[key]),'duplicate_economic_event')
                s[key].append(p)
            else:raise Unknown('unsupported_role')
        require(any(z['revision']==r['revision'] for z in s['source']),'empty_turn')
    return s,[r['raw_sha256'] for _,r in source]

def gate(b,t):
    if t is None:return 'FEASIBLE'
    if b is None:return 'UNKNOWN'
    if b[1]<t:return 'INFEASIBLE'
    return 'FEASIBLE' if b[0]>=t else 'UNKNOWN'

def joint(resource,score):
    return 'INFEASIBLE' if 'INFEASIBLE' in (resource,score) else ('UNKNOWN' if 'UNKNOWN' in (resource,score) else 'FEASIBLE')

def optimal_intervals(rows,lo,hi):
    """For each affine line c*60+w*t, solve all pairwise <= constraints.
    A zero-width intersection retains tie-optimal alternatives; unlike
    endpoint-only strict dominance, includes interior-only optimality."""
    ans={}
    for a in rows:
        L,H=Fraction(lo),Fraction(hi)
        for b in rows:
            # (a.time-b.time)*w <= 60*(b.cash-a.cash)
            d=a['minutes']-b['minutes'];rhs=60*(b['minor']-a['minor'])
            if d>0:H=min(H,Fraction(rhs,d))
            elif d<0:L=max(L,Fraction(rhs,d))
            elif rhs<0:L,H=Fraction(1),Fraction(0);break
        if L<=H:ans[a['id']]=[[L.numerator,L.denominator],[H.numerator,H.denominator]]
    return ans

def compare(rows,side,preference,threshold_only):
    """Never let unresolved/hypothetically feasible alternative suppress a
    known feasible one in another scenario. Exact current/conditional separate."""
    eligible=[r for r in rows if r[side]!='INFEASIBLE']
    definite=[r for r in eligible if r[side]=='FEASIBLE']
    unknown=[r for r in eligible if r[side]=='UNKNOWN']
    # Explicit policy permits threshold-only tradeoff, with gate met.
    # Otherwise compare resource preferences only when every eligible score
    # is exact and equal. Unknown quality never becomes zero.
    scores=[r['benefit'] for r in eligible]
    equal=bool(scores) and all(x is not None and x[0]==x[1]==scores[0][0] for x in scores) if scores and scores[0] is not None else False
    flatten=threshold_only or equal
    dropped={};envelope={}
    p=preference or ['unknown']
    if flatten and p[0]=='rate' and definite:
        envelope=optimal_intervals(definite,p[1],p[2])
        for r in definite:
            if r['id'] not in envelope:dropped[r['id']]='never_affine_optimal_in_stated_interval'
    elif flatten and p[0] in ('cash','time') and definite:
        k='minor' if p[0]=='cash' else 'minutes';best=min(r[k] for r in definite)
        for r in definite:
            if r[k]>best:dropped[r['id']]='explicit_resource_preference'
    else:
        # Robust Pareto dominance by definitely feasible competitor only.
        for y in definite:
            for x in definite:
                if x['id']==y['id']:continue
                similar=flatten or (x['benefit'] is not None and y['benefit'] is not None and x['benefit'][0]>=y['benefit'][1])
                strict=x['minor']<y['minor'] or x['minutes']<y['minutes'] or (not flatten and x['benefit'] is not None and y['benefit'] is not None and x['benefit'][0]>y['benefit'][1])
                if similar and strict and x['minor']<=y['minor'] and x['minutes']<=y['minutes']:
                    dropped[y['id']]='robust_dominance_by:'+x['id'];break
    keep=[r['id'] for r in eligible if r['id'] not in dropped]
    known=[r['id'] for r in definite if r['id'] in keep]
    unresolved=[r['id'] for r in unknown]
    status='NO_FEASIBLE' if not keep else ('UNRESOLVED' if unresolved else ('ONE_REMAINING' if len(known)==1 else 'TRADEOFF'))
    return dict(status=status,retained=keep,known=known,unresolved=unresolved,excluded=dropped,affine_intervals=envelope,
                preference_applicable=flatten)

def question(rows,result,s):
    if result['unresolved']:
        r=next(x for x in rows if x['id']==result['unresolved'][0])
        if r['score_gate']=='UNKNOWN':return f"方案{r['id']}的收益范围是多少分？需要核对{s['threshold']}分门槛。"
        return f"方案{r['id']}的资金、时间或到账条件仍未确定，需要核对。"
    if result['status']!='TRADEOFF':return None
    rs=[r for r in rows if r['id'] in result['known']]
    if not result['preference_applicable']:
        if any(r['benefit'] is None for r in rs):return f"方案{next(r['id'] for r in rs if r['benefit'] is None)}的收益范围是多少？"
        return '你希望怎样权衡收益、资金和时间？'
    if s['preference'] and s['preference'][0]!='unknown':return None
    if len(rs)==2:
        a,b=sorted(rs,key=lambda x:x['minor'])
        if a['minor']<b['minor'] and a['minutes']>b['minutes']:
            d=b['minor']-a['minor'];return f"你更愿意省{d//100}.{d%100:02d}元，还是省{a['minutes']-b['minutes']}分钟？"
    return '你更重视节省资金还是时间？'

def candidate(view,now,anchor):
    now=now.astimezone(TZ).replace(second=0,microsecond=0);require(now.date()==anchor,'date_anchor_changed')
    s,hashes=collect(view,anchor);pool=s['pool'];tasks=s['tasks'];ac=s['accounts'];plans=s['plans']
    require(s['period'] in ('本周','本月','今天') and set(pool)=={'0','1'} and 1<=len(tasks)<=6 and all(set(x)=={'0','1'} for x in tasks.values()),'incomplete_joint_resources')
    require(2<=len(plans)<=4 and all(set(x)<=set(tasks) for x in plans.values()) and set().union(*map(set,plans.values()))==set(tasks),'unknown_or_unassigned_plan_task')
    require(set(s['benefits'])<=set(plans) and set(s['payer'])<=set(tasks) and set(s['payer'].values())<=set(ac),'unbound_identity')
    require(all(a in tasks and b in tasks and a!=b for a,b in s['deps']),'invalid_dependency')
    f=dict(state=s,source_sha256=hashes,qualification='REPORTED_MUTUALLY_EXCLUSIVE_TRIALS_ONLY',as_of=now.isoformat(timespec='minutes'))
    miss=[]
    for p,q in [('exclusive','这些方案是否只能选一个？'),('metric','方案收益是否采用同一口径的0到100分？')]:
        if p not in s['flags']:miss.append(q)
    for p,q in [('scope','是否只试算列出的新任务及事项？'),('accounts','是否只使用列出的账户？'),('payment','任务是否都在开始时付款？'),('calendar','是否只试算列出的时间段？')]:
        if p not in s['policies']:miss.append(q)
    if not ac:miss.append('有哪些账户可用于此次试算？')
    for a,v in sorted(ac.items()):
        if 'opening' not in v:miss.append(f'{a}账户报告余额是多少？')
        if 'reserve' not in v:miss.append(f'{a}账户需要保留多少人民币？')
    if not s['available']:miss.append('哪些日期和时间段有空？')
    for n in sorted(set(tasks)-set(s['payer'])):miss.append(f'{n}从哪个账户付款？')
    if 'threshold_only' in s['flags'] and s['threshold'] is None:miss.append('收益门槛是多少分？')
    f['costs']={n:dict(minor=sum(tasks[t]['0'] for t in ts),minutes=sum(tasks[t]['1'] for t in ts)) for n,ts in sorted(plans.items())}
    if miss:return dict(f,status='NEEDS_CLARIFICATION',question=miss[0],unresolved=miss)
    require(len(ac)<=4,'account_limit')
    day=now.replace(hour=0,minute=0);hi=day+timedelta(days=1)
    if s['period']=='本周':hi=day-timedelta(days=day.weekday())+timedelta(days=7)
    if s['period']=='本月':hi=(day.replace(day=28)+timedelta(days=4)).replace(day=1)
    through=max(datetime.fromisoformat(x[1]) for x in s['available']);require(now<through<=hi and through-now<=timedelta(days=7),'outside_civil_window')
    shared=dict(as_of=f['as_of'],through=through.isoformat(timespec='minutes'),step=15,currency='CNY',calendar='reported-trial',
        accounts={a:{**q,'basis':'reported:'+a,'currency':'CNY'} for a,q in ac.items()},**{k:s[k] for k in ('available','occupied','holds','due','receipts','transfers')})
    has_cond=bool(s['transfers'] or s['receipts']);rows=[]
    for n,ts in sorted(plans.items()):
        selected=set(ts);p=deepcopy(shared);p['tasks']={t:dict(account=s['payer'][t],minor=tasks[t]['0'],minutes=tasks[t]['1'],release=p['as_of'],deadline=p['through'],pay_at='START',scope='NEW_UNCOMMITTED_TASK') for t in ts}
        p['dependencies']=[list(x) for x in s['deps'] if x[0] in selected and x[1] in selected]
        missing=[x for x in s['deps'] if x[0] in selected and x[1] not in selected]
        cost=f['costs'][n];cap=cost['minor']>pool['0'] or cost['minutes']>pool['1']
        def run(scenario):
            r=solve(p,scenario,node_limit=10000)
            if r['status']!='UNKNOWN' and (missing or cap):r=dict(r,status='INFEASIBLE',reason='missing_prerequisite' if missing else 'stated_cap',placements=[])
            return r
        base=run(False);cond=run(True) if has_cond else None
        # Unknown base due malformed source/solver limits cannot release a
        # conditional plan as a current option; separate qualification.
        b=s['benefits'].get(n);g=gate(b,s['threshold'])
        rows.append(dict(id=n,**cost,benefit=b,score_gate=g,problem=p,base_result=base,conditional_result=cond,
                         base=joint(base['status'],g),conditional=joint(cond['status'],g) if cond else None,missing_dependencies=missing))
    # No lower-level structural failure is masked by threshold or policy.
    if any(r['base_result']['status']=='UNKNOWN' and r['base_result'].get('reason')!='search_limit' for r in rows):
        return dict(f,status='UNKNOWN',rows=rows,question=None,reason='invalid_or_unresolved_resource_basis')
    pref=s['preference'];only='threshold_only' in s['flags'];base=compare(rows,'base',pref,only);cond=compare(rows,'conditional',pref,only) if has_cond else None
    # Do not report a concrete witness if the combined plan is not definitely feasible.
    for r in rows:
        if r['base']!='FEASIBLE':r['base_result']['placements']=[]
        if has_cond and r['conditional']!='FEASIBLE':r['conditional_result']['placements']=[]
    impacted={}
    for i,h in enumerate(s['history']):
        ident=h['field'];impacted[str(i)]=sorted(n for n,ts in plans.items() if ident[0] not in ('task','payer','benefit','dependency') or (ident[0]=='benefit' and ident[1]==n) or (ident[0] in ('task','payer','dependency') and ident[1] in ts))
    chosen=base if base['status']!='NO_FEASIBLE' or not cond else cond
    return dict(f,status='COMPARISON',rows=rows,base=base,conditional=cond,question=question(rows,chosen,s),impacted=impacted)

def card(f):
    s=f['state'];lines=['只比较互斥的新任务方案，报告余额及时间未独立核实；每个方案单独占用相同资源。']
    def yuan(n):return f'{n//100}.{n%100:02d}元'
    lines.append(f"试算基准{f['as_of']}；资金上限{yuan(s['pool']['0'])}，时间上限{s['pool']['1']}分钟。")
    for a,x in sorted(s['accounts'].items()):
        lines.append(f"{a}账户：报告余额{yuan(x['opening']) if 'opening' in x else '未知'}，保留{yuan(x['reserve']) if 'reserve' in x else '未知'}。")
    for label,k in [('空闲','available'),('占用','occupied')]:
        for a,b in s[k]:lines.append(f'{label}：{a}至{b}。')
    for a,b in s['deps']:lines.append(f'{a}须先完成{b}。')
    for x in s['holds']:lines.append(f"额外预留：{x['account']}账户{yuan(x['minor'])}。")
    for x in s['due']:lines.append(f"额外必付：{x['account']}账户{yuan(x['minor'])}，{x['at']}。")
    for x in s['receipts']:lines.append(f"未到账：{x['account']}账户{yuan(x['minor'])}，{x['at'] or '时间未知'}。")
    for x in s['transfers']:lines.append(f"假设转账：{x['from']}至{x['to']}，{yuan(x['minor'])}，{x['dispatch']}转出，{x['arrival'] or '到账未知'}。")
    for n,ts in sorted(s['plans'].items()):lines.append(f"方案{n}包含"+'、'.join(ts)+'。')
    for n,x in sorted(s['tasks'].items()):lines.append(f"{n}：{yuan(x['0'])}，{x['1']}分钟，付款账户{s['payer'].get(n,'未确定')}。")
    for h in s['history']:lines.append('已修订：'+h['source']['surface']+'。')

    if s['threshold'] is not None:lines.append(f"收益门槛{s['threshold']}分。")
    if 'threshold_only' in s['flags']:lines.append('用户指定在符合收益门槛后比较资源。')
    pref=s['preference'] or ['unknown']
    if pref[0]=='rate':lines.append(f"用户给出的每小时节省成本换算范围：{yuan(pref[1])}至{yuan(pref[2])}。")
    else:lines.append('比较偏好：'+{'cash':'优先省钱','time':'优先省时间','unknown':'未确定'}[pref[0]]+'。')
    states={'FEASIBLE':'条件下可行','INFEASIBLE':'不可行','UNKNOWN':'未知'}
    for r in f.get('rows',[]):
        score='未知' if r['benefit'] is None else ('%s至%s分'%tuple(r['benefit']))
        lines.append(f"方案{r['id']}：{r['minor']//100}.{r['minor']%100:02d}元，{r['minutes']}分钟，收益{score}；当前{states[r['base']]}。")
        if r['conditional']:lines.append(f"假设所有所列款项按时到账及转移：{states[r['conditional']]}。")
    for k,label in [('base','当前'),('conditional','假设到账')]:
        if f.get(k):
            lines.append(label+'保留方案：'+('、'.join(f[k]['retained']) or '无')+'。')
            for n,interval in f[k]['affine_intervals'].items():
                # Exact rational endpoint display in CNY/h, avoiding rounding
                # that could move a decision boundary.
                lo,hi=(Fraction(x[0],x[1]*100) for x in interval)
                lines.append(f"方案{n}在换算{lo}至{hi}元/小时时可能最优（已知可行方案中，包含并列）。")

    if f.get('question'):lines.append(f['question'])
    lines.append('收益是用户报告的同口径分数或区间，无概率和实际效果保证。未指定权重时保留权衡；不会执行、保存或动用资金。')
    return dict(action=ACT,heading='方案比较',lines=lines)

class OptionGateway(Gateway):
    def __init__(self,hub,**kw):
        super().__init__(hub,**kw);self.anchor=hub._clock().astimezone(TZ).date()
    def _snapshot(self,b):
        f=norm(candidate(self._live(b),self.hub._clock(),self.anchor));return norm(dict(binding=b,version='pf13/1',frame=f,card=card(f)))
    def review(self,b):
        try:
            with self.lock,self.hub._lock:
                s=self._snapshot(b);f=s['frame']
                if f['status']!='COMPARISON':return no(f['status'],preview=f,review=s['card'])
                return no('REVIEW_REQUIRED',challenge=self._put('options',s),readback_sha256=hashval(s),preview=f,review=s['card'])
        except (ValueError,TypeError,KeyError,IndexError,PermissionError,OverflowError) as e:return no('UNKNOWN',reason=str(e))
    def accept(self,b,challenge,readback_sha256,action):
        try:
            with self.lock,self.hub._lock:
                x=self._item(challenge,'options',b,readback_sha256);req(action==ACT,'read_only_scope_required')
                del self.items[challenge];return no('READ_ONLY_COMPARISON',preview=deepcopy(x['snapshot']['frame']))
        except (ValueError,TypeError,KeyError,IndexError,PermissionError,OverflowError) as e:return no('UNKNOWN',reason=str(e))
