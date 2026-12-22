"""PF10 read-only role confirmation gateway using actual CG11 live state.
Ephemeral in-process research challenge store, no production auth/persistence.
No external model, no ledger write or authorization/run/commit offer.
"""
import json, secrets, time, threading
from copy import deepcopy
from hashlib import sha256
from role_chart import propose, parse, Token, SEPS, scope, native_sources
from psychohistory.semantic_compiler import BOUNDED, scalar
from canonical_plan import digest, need, Blocked
from atomic_portfolio import load_registry

VERSION='pf10/1'
BOUND=('session_id','session_instance','revision')
LABEL={'cash':'资金','time':'时间'}
KIND=('CANDIDATE_FEASIBLE','CANDIDATE_INSUFFICIENT','CANDIDATE_FEEDBACK')
LIMIT=256
class Refused(ValueError): pass
def req(ok,reason):
    if not ok:raise Refused(reason)
def norm(x):return json.loads(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False))
def hashval(x):return sha256(json.dumps(norm(x),ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def no(status,**kw):return dict(status=status,authority='NONE',ledger_write=False,execution=False,schedule_authorized=False,handoff_eligible=False,**kw)
def ident(v):return {k:v[k] for k in BOUND}

def reconstruct(view,c):
    """Re-bind complete per-field quantity receipts, compute aggregate independently.
    The role interpretation itself reuses PF9 clause parser; this is not an independent NLP oracle.
    """
    src=native_sources(view);grouped={r['revision']:[] for _,r in src}
    for x in c['source_receipts']:
        req(x['revision'] in grouped,'unknown_receipt_revision');grouped[x['revision']].append(x)
    pool={};tasks={};pending=[];dependencies=set();observed={};past={};changes=[]
    for raw,r in src:
        rev=r['revision'];clauses=[];part=[];last=0
        for x in grouped[rev]:
            a,b=x['span'];req(type(a)is int and type(b)is int and last<=a<b<=len(raw) and raw[a:b]==x['surface'],'source_span_mismatch')
            gap=raw[last:a];req(all(z in SEPS+' \t\r' for z in gap),'unconsumed_source')
            if part and any(z in SEPS for z in gap):clauses.append(part);part=[]
            if x['role']=='Q':
                m=BOUNDED.fullmatch(raw[a:b]);req(m is not None,'invalid_quantity')
                q=scalar(m,100);req(q['amount']==x['amount'] and q['dimension']==x['dimension'] and q['amount'] is not None,'quantity_mismatch')
                req(q['dimension']==1 or q['currency']=='CNY','currency_mismatch')
            part.append(Token(x['role'],x['surface'],a,b,x.get('amount'),x.get('dimension')));last=b
        req(all(z in SEPS+' \t\r' for z in raw[last:]),'unconsumed_tail')
        if part:clauses.append(part)
        prev=None
        for clause in clauses:
            a=parse(clause);kind=a[0]
            def val(q):return {'amount':q.value,'source':q.receipt(rev)}
            if kind=='pool':
                for d,q in a[2].items():req(d not in pool,'duplicate_pool');pool[d]=val(q)
            elif kind=='task':
                req(a[1] not in tasks,'duplicate_task');tasks[a[1]]={d:val(q) for d,q in a[2].items()}
            elif kind=='pending':pending.append(val(a[1]))
            elif kind=='deps':dependencies.update(a[1])
            elif kind=='edit':
                n,q=a[1:];old=tasks[n][q.dim];new=val(q);tasks[n][q.dim]=new
                changes.append({'subject':n,'dimension':q.dim,'before':old,'after':new})
            elif kind=='past_plan':past[(a[2],a[3].dim)]=val(a[3])
            elif kind=='actual':
                n,q=a[1:];n=n or prev;req(n is not None and (n,q.dim) not in observed,'observation_identity')
                observed[n,q.dim]=val(q);prev=n;continue
            prev=None
    req(sum(x['amount'] for x in pending)==c['pending_excluded'],'pending_mismatch')
    req(sorted(dependencies)==[tuple(x) for x in c['dependencies']],'dependency_mismatch')
    req(len(changes)==len(c['revision_history']),'edit_count')
    for a,b in zip(changes,c['revision_history'],strict=True):
        req(a['subject']==b['subject'] and a['dimension']==b['dimension']
            and [a['before']['amount'],a['before']['source']]==list(b['before'])
            and [a['after']['amount'],a['after']['source']]==list(b['after']),'edit_mismatch')
    base=dict(period=c['period'],currency='CNY',money_unit='minor',duration_unit='minute',
              pending=pending,dependencies=sorted(dependencies),edits=changes,source_sha256=[r['raw_sha256'] for _,r in src])
    if c['status']=='CANDIDATE_FEEDBACK':
        rows=[]
        for (n,d),val in observed.items():
            planning=past.get((n,d)) or tasks[n][d]
            rows.append(dict(subject=n,dimension=d,planned=planning['amount'],observed=val['amount'],delta=val['amount']-planning['amount'],
                             plan_receipt=planning['source'],observation_receipt=val['source']))
        req(rows==c['observations'],'feedback_recompute_mismatch')
        return norm(dict(base,kind='FEEDBACK',observations=rows,outcome='UNKNOWN',plan_kind='RETROSPECTIVE_SELF_REPORT' if past else 'EARLIER_TRIAL_UNFROZEN',prospectively_frozen=False))
    req(set(pool)=={0,1} and tasks and all(set(x)=={0,1} for x in tasks.values()),'missing_parameters')
    resources={}
    for d,key in enumerate(('cash','time')):
        cap=pool[d]['amount'];total=sum(x[d]['amount'] for x in tasks.values())
        resources[key]={'capacity':cap,'demand':total,'gap':max(0,total-cap)}
    req(resources==c['resources'],'aggregate_recompute_mismatch')
    req((c['status']=='CANDIDATE_INSUFFICIENT')==any(x['gap'] for x in resources.values()),'aggregate_status_mismatch')
    return norm(dict(base,kind='AGGREGATE',pool=pool,tasks=tasks,resources=resources,capacity_semantics='USER_STATED_TRIAL_CAP_NOT_REAL_BALANCE'))

def _money(n):return f'{n//100}.{n%100:02d}元人民币'
def _amount(d,n):return _money(n) if d==0 else f'{n}分钟'
def card(frame):
    """All material parameters in explicit structured readback; human text for convenient review."""
    p=frame['period']
    if frame['kind']=='FEEDBACK':
        lines=[f'{x["subject"]}：计划{_amount(x["dimension"],x["planned"])}，报告实际{_amount(x["dimension"],x["observed"])}，差额{x["delta"]}'+('分' if x['dimension']==0 else '分钟') for x in frame['observations']]
        prefix='事后自述计划' if frame['plan_kind']=='RETROSPECTIVE_SELF_REPORT' else '先前临时试算'
        return {'heading':f'{p}复盘核对（{prefix}）','lines':lines+['效果未知，未冻结为事前预测，不保存实际记录。'],'action':'只核对这组计划与实际差额'}
    r=frame['resources'];lines=[f'试算上限：{_money(r["cash"]["capacity"])}，{r["time"]["capacity"]}分钟']
    lines.extend(f'{name}：{_money(q["0"]["amount"])}，{q["1"]["amount"]}分钟' for name,q in frame['tasks'].items())
    for task,pred in frame['dependencies']:lines.append(f'{task}需先完成{pred}')
    if frame['pending']:lines.append(f'未到账资金{_money(sum(x["amount"] for x in frame["pending"]))}不计入可用上限')
    for e in frame['edits']:lines.append(f'{e["subject"]}：{_amount(e["dimension"],e["before"]["amount"])}改为{_amount(e["dimension"],e["after"]["amount"])}')
    lines.append(f'合计{_money(r["cash"]["demand"])}，{r["time"]["demand"]}分钟；资金缺口{_money(r["cash"]["gap"])}，时间缺口{r["time"]["gap"]}分钟')
    lines.append('仅按列出的条件试算总量；实际余额、已承诺事项和具体时间段仍需核对。')
    return {'heading':f'{p}试算条件核对','lines':lines,'action':'只按这些条件试算'}

class Gateway:
    def __init__(self,hub,*,mono=time.monotonic,ttl=120):
        self.hub=hub;self.mono=mono;self.ttl=ttl;self.lock=threading.RLock();self.items={}
    def _live(self,b):
        req(set(b)==set(BOUND) and type(b['revision']) is int and b['revision']>0,'session_binding_required')
        # Internal CG11 lock/read/view seam; no public endpoint added.
        row=self.hub._read(b['session_id'],b['revision'],b['session_instance'],allow_query=True)
        v=deepcopy(self.hub._view(row))
        req(ident(v)==b and row.release,'wrong_live_binding')
        return v
    def _snapshot(self,b):
        v=self._live(b);c=propose(v);req(c['status'] in KIND,'unresolved_role:'+c.get('reason','unknown'))
        f=reconstruct(v,c)
        return norm(dict(version=VERSION,binding=b,as_of=self.hub._clock().isoformat()[:10],source_sha256=f['source_sha256'],
                         candidate_sha256=hashval(c),frame=f,card=card(f)))
    def _put(self,kind,snapshot,extra=None):
        now=self.mono()
        self.items={k:v for k,v in self.items.items() if v['expiry']>now}
        req(len(self.items)<LIMIT,'challenge_limit')
        nonce=secrets.token_urlsafe(24);item=dict(kind=kind,snapshot=deepcopy(snapshot),expiry=now+self.ttl,extra=extra)
        self.items[nonce]=item
        return nonce
    def _item(self,nonce,kind,b,seen_hash):
        req(isinstance(nonce,str) and nonce in self.items,'unknown_or_consumed_challenge')
        x=self.items[nonce];req(x['expiry']>self.mono(),'challenge_expired')
        req(x['kind']==kind and x['snapshot']['binding']==b,'wrong_challenge_scope')
        req(seen_hash==hashval(x['snapshot']),'readback_digest_mismatch')
        req(self._snapshot(b)==x['snapshot'],'source_changed')
        return x
    def review(self,b):
        try:
            with self.lock,self.hub._lock:
                s=self._snapshot(b);nonce=self._put('review',s)
                return no('REVIEW_REQUIRED',challenge=nonce,readback_sha256=hashval(s),review=deepcopy(s['card']),frame=deepcopy(s['frame']))
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return no('UNKNOWN',reason=str(e))
    def accept(self,b,challenge,readback_sha256,action):
        try:
            with self.lock,self.hub._lock:
                x=self._item(challenge,'review',b,readback_sha256)
                s=x['snapshot'];req(action==s['card']['action'],'explicit_scoped_action_required')
                del self.items[challenge]
                # Trial ticket is server-side ephemeral, permits review only, never save or commit.
                trial=self._put('trial',s)
                f=s['frame']
                if f['kind']=='AGGREGATE':
                    status='TRIAL_INSUFFICIENT' if any(v['gap'] for v in f['resources'].values()) else 'TRIAL_AGGREGATE_FEASIBLE'
                else:status='TRIAL_DESCRIPTIVE_FEEDBACK'
                return no(status,trial=trial,readback_sha256=hashval(s),frame=deepcopy(f),qualification='CONFIRMED_INTERPRETATION_ONLY')
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return no('UNKNOWN',reason=str(e))
    def current(self,b,trial,readback_sha256):
        try:
            with self.lock,self.hub._lock:self._item(trial,'trial',b,readback_sha256);return True
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError):return False
    def revoke(self,b,trial,readback_sha256):
        # Revokes trial and dependent plan challenges even if host source has since changed.
        with self.lock:
            x=self.items.get(trial)
            if x is None or x['kind']!='trial' or x['snapshot']['binding']!=b or hashval(x['snapshot'])!=readback_sha256:return False
            del self.items[trial]
            for k in list(self.items):
                if (self.items[k]['extra'] or {}).get('trial')==trial:del self.items[k]
            return True
    def _plan(self,s,p,owner,token,mapping):
        """Structured alternate scope; never pool other accounts or turn cap into cash."""
        f=s['frame'];req(f['kind']=='AGGREGATE' and not any(x['gap'] for x in f['resources'].values()),'no_aggregate_feasible_trial')
        req(set(mapping)=={'tasks','selected','account','calendar','basis','bundle','scope','evidence','window'},'mapping_fields_required')
        req(mapping['scope']=='NEW_TASKS_ONLY' and isinstance(mapping['evidence'],str) and bool(mapping['evidence'].strip()) and mapping['window']==f['period'],'explicit_new_task_window_mapping_required')
        v=p.view(owner,token);st=v['state'];reg=load_registry(st['registry'])
        req(st['registry']['owner']==owner and all(mapping[k]==st[k] for k in ('account','calendar','basis')),'resource_identity_mismatch')
        mp=mapping['tasks'];sel=mapping['selected']
        req(isinstance(mp,dict) and set(mp)==set(f['tasks']) and len(set(mp.values()))==len(mp),'explicit_unique_identity_mapping')
        roots=set()
        for pid,rev in sel.items():
            plan=reg.plans.get(pid);req(plan and plan['rev']==rev and type(rev)is int and plan['versions']==reg.versions(plan['options'].values()),'stale_plan')
            roots.update(plan['options'].values())
        req(set(reg.versions(roots))==set(mp.values()),'canonical_closure_mismatch')
        for n,ref in mp.items():
            reg.active(ref,'task');t=reg.tasks[ref];qs=f['tasks'][n]
            req(t['account']==st['account'] and t['calendar']==st['calendar'],'task_resource_mismatch')
            req(all(x['cost']==qs['0']['amount'] and x['duration']*st['block_minutes']==qs['1']['amount'] for x in t['modes']),'canonical_demand_mismatch')
            req(set(t['predecessors'])=={mp[b] for a,b in f['dependencies'] if a==n},'canonical_dependency_mismatch')
        req(not set(mp.values()) & set(st['actuals']),'observed_task_requires_explicit_reconciliation')
        offer=p.preview(owner,token,mapping['bundle'],0,sel)
        req(p.view(owner,token)==v,'resource_changed_during_read')
        if offer['status']!='READY':return norm({'status':offer['status'],'reason':offer.get('reason'),'portfolio_generation':v['generation'],'portfolio_head':v['head']})
        body=offer['body'];req(body['generation']==v['generation'] and body['state_hash']==digest(st) and not body['completed'],'portfolio_source_or_completed_mismatch')
        named={r:n for n,r in mp.items()}
        mins=sum((x['forecast']['end']-x['forecast']['start'])*st['block_minutes'] for x in body['items'].values())
        req(body['cash_cost']==f['resources']['cash']['demand'] and mins==f['resources']['time']['demand'],'solver_total_mismatch')
        return norm(dict(status='RELATIVE_PREVIEW',portfolio_generation=v['generation'],portfolio_head=v['head'],basis=st['basis'],
                         account=st['account'],calendar=st['calendar'],cash_minor=body['cash_cost'],minutes=mins,
                         placements=[{'task':named[ref],**item['forecast']} for ref,item in sorted(body['items'].items())],
                         dates_verified=False,calendar_period_mapping='USER_STATED_ONLY',resource_binding=offer['sha256']))
    def plan_review(self,b,trial,readback_sha256,p,owner,token,mapping):
        try:
            with self.lock,self.hub._lock:
                x=self._item(trial,'trial',b,readback_sha256);s=x['snapshot'];m=norm(mapping)
                a=self._plan(s,p,owner,token,m)
                if a['status']!='RELATIVE_PREVIEW':return no(a['status'],reason=a.get('reason'))
                extra=dict(trial=trial,owner=owner,portfolio_object=p,mapping=deepcopy(m),preview=deepcopy(a))
                nonce=self._put('plan',s,extra)
                return no('PLAN_REVIEW_REQUIRED',challenge=nonce,readback_sha256=hashval(s),plan_sha256=hashval({'mapping':m,'preview':a}),
                          mapping=m,preview=a,action='仅查看这些资源的相对排程')
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return no('UNKNOWN',reason=str(e))
    def plan_accept(self,b,challenge,readback_sha256,plan_sha256,action,p,owner,token):
        try:
            with self.lock,self.hub._lock:
                x=self._item(challenge,'plan',b,readback_sha256);e=x['extra']
                self._item(e['trial'],'trial',b,readback_sha256)
                req(action=='仅查看这些资源的相对排程' and owner==e['owner'] and p is e['portfolio_object'],'explicit_plan_scope_required')
                req(plan_sha256==hashval({'mapping':e['mapping'],'preview':e['preview']}),'plan_digest_mismatch')
                a=self._plan(x['snapshot'],p,owner,token,e['mapping'])
                req(a==e['preview'],'resource_or_plan_changed')
                del self.items[challenge]
                return no('READ_ONLY_RELATIVE_PLAN',preview=a,qualification='NO_DATED_SCHEDULE_OR_REAL_COMMITMENT')
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return no('UNKNOWN',reason=str(e))
    def _feedback(self,s,p,owner,token,mapping):
        """Compare a confirmed *reported* observation to a particular archived forecast.
        Matching amounts do not identify tasks, transactions or occurrence time.
        """
        f=s['frame']
        req(f['kind']=='FEEDBACK' and f['plan_kind']=='EARLIER_TRIAL_UNFROZEN','earlier_trial_feedback_required')
        req(set(mapping)=={'tasks','bundle','forecast_revision','basis','account','calendar','scope','evidence'},'feedback_mapping_fields')
        req(mapping['scope']=='COMPARE_REPORTED_ACTUAL_ONLY' and isinstance(mapping['evidence'],str) and bool(mapping['evidence'].strip())
            and type(mapping['forecast_revision'])is int and mapping['forecast_revision']>0,'explicit_feedback_mapping_required')
        v=p.view(owner,token);state=v['state'];reg=load_registry(state['registry'])
        req(state['registry']['owner']==owner and all(state[k]==mapping[k] for k in ('basis','account','calendar')),'feedback_basis_or_identity_mismatch')
        bundle=state['bundles'][mapping['bundle']]
        hs=[h for h in bundle['history'] if h['rev']==mapping['forecast_revision']]
        req(len(hs)==1 and digest(hs[0]['binding'])==hs[0]['readback'],'exact_archived_forecast_required')
        h=hs[0];body=h['binding'];req(body['owner']==owner and body['bundle']==mapping['bundle'] and body['basis']==mapping['basis'] and body['block_minutes']==state['block_minutes'],'forecast_scope_mismatch')
        mp=mapping['tasks'];req(isinstance(mp,dict) and set(mp)=={x['subject'] for x in f['observations']} and len(set(mp.values()))==len(mp),'unique_observation_task_mapping_required')
        rows=[]
        for q in f['observations']:
            ref=mp[q['subject']];reg.active(ref,'task');task=reg.tasks[ref];req(task['account']==state['account'] and task['calendar']==state['calendar'],'feedback_task_resource_scope')
            item=body['items'][ref];old=item['forecast'];d=q['dimension']
            planned=old['cost'] if d==0 else (old['end']-old['start'])*body['block_minutes']
            req(planned==q['planned'],'reported_plan_differs_from_archived_forecast')
            actual=state['actuals'].get(ref);stored=None;reconciliation=False
            if actual:
                # Stored actual may belong to another forecast instance. Do not associate by name.
                same=actual['bundle']==mapping['bundle'] and actual['bundle_rev']==mapping['forecast_revision'] and actual['forecast']==old
                if same:stored=actual['amount'] if d==0 else sum(actual['minutes'].values())
                reconciliation=not same or stored!=q['observed']
            rows.append(dict(subject=q['subject'],canonical_task=ref,dimension=d,archived_forecast=planned,
                reported_actual=q['observed'],difference=q['observed']-planned,stored_actual=stored,
                requires_reconciliation=reconciliation,observation_receipt=q['observation_receipt']))
        req(p.view(owner,token)==v,'feedback_basis_changed_during_read')
        return norm(dict(rows=rows,portfolio_generation=v['generation'],portfolio_head=v['head'],forecast_readback=h['readback'],
                         bundle=mapping['bundle'],forecast_revision=mapping['forecast_revision'],archive_frozen=True,
                         actual_occurrence_timing_verified=False,reported_not_saved=True,outcome='UNKNOWN'))
    def feedback_review(self,b,trial,readback_sha256,p,owner,token,mapping):
        try:
            with self.lock,self.hub._lock:
                x=self._item(trial,'trial',b,readback_sha256);s=x['snapshot'];m=norm(mapping);a=self._feedback(s,p,owner,token,m)
                e=dict(trial=trial,owner=owner,portfolio_object=p,mapping=deepcopy(m),preview=deepcopy(a))
                c=self._put('feedback',s,e)
                return no('FEEDBACK_REVIEW_REQUIRED',challenge=c,readback_sha256=hashval(s),
                          feedback_sha256=hashval({'mapping':m,'preview':a}),mapping=m,preview=a,action='只比较这份历史计划与报告结果')
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return no('UNKNOWN',reason=str(e))
    def feedback_accept(self,b,challenge,readback_sha256,feedback_sha256,action,p,owner,token):
        try:
            with self.lock,self.hub._lock:
                x=self._item(challenge,'feedback',b,readback_sha256);e=x['extra'];self._item(e['trial'],'trial',b,readback_sha256)
                req(action=='只比较这份历史计划与报告结果' and owner==e['owner'] and p is e['portfolio_object'],'explicit_feedback_scope_required')
                req(feedback_sha256==hashval({'mapping':e['mapping'],'preview':e['preview']}),'feedback_digest_mismatch')
                a=self._feedback(x['snapshot'],p,owner,token,e['mapping']);req(a==e['preview'],'feedback_resource_or_forecast_changed')
                del self.items[challenge]
                return no('ARCHIVED_FORECAST_COMPARISON_ONLY',preview=a,
                          qualification='REPORTED_OBSERVATION_NO_SETTLEMENT_NO_LEARNING_CLAIM')
        except (Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError) as e:return no('UNKNOWN',reason=str(e))
