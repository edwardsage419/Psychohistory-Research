"""Research-only single transaction identity + resource + feedback aggregate.
Synthetic explicit owner, fixed one-account/one-calendar basis, bounded slot clock.
No external action, no production data, no changes to native runtime.
"""
import contextlib,copy,hmac,json,secrets,sqlite3
from canonical_plan import Registry,Blocked,need,key,integer,digest,proof
from psychohistory.decision_joint_schedule import (
    ScheduleProblem,ScheduleTask,ScheduleMode,solve_joint_schedule,ScheduleSearchLimit)

def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def clone(x):return json.loads(canon(x))
def export_registry(r):
    return clone({'owner':r.owner,'gen':r.gen,'entities':r.entities,'external':[[a,b,v] for (a,b),v in sorted(r.external.items())],
                  'tasks':r.tasks,'plans':r.plans,'history':r.history,'actual':r.actual,'events':r.events})
def load_registry(s):
    r=Registry(s['owner'])
    for k in ('gen','entities','tasks','plans','history','actual','events'):setattr(r,k,copy.deepcopy(s[k]))
    r.external={(a,b):v for a,b,v in s['external']}
    return r

class InjectedFailure(RuntimeError):pass

class Portfolio:
    def __init__(self,path):
        self.path=str(path)
        with self.tx(True) as db:
            db.execute('CREATE TABLE IF NOT EXISTS owner(owner TEXT PRIMARY KEY, token_hash TEXT NOT NULL, active INT NOT NULL, state TEXT NOT NULL, generation INT NOT NULL, head TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS audit(owner TEXT NOT NULL, generation INT NOT NULL, prev TEXT NOT NULL, event TEXT NOT NULL, state_hash TEXT NOT NULL, hash TEXT NOT NULL, PRIMARY KEY(owner,generation))')
    @contextlib.contextmanager
    def tx(self,write=False):
        db=sqlite3.connect(self.path,timeout=15,isolation_level=None);db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA busy_timeout=15000');db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db;db.commit()
        except BaseException:
            db.rollback();raise
        finally:db.close()
    def bootstrap(self,r,account,calendar,basis,opening_minor,block_minutes,capacity,confirmed):
        need(confirmed is True,'explicit_synthetic_owner_grant_required')
        r.active(account,'account');r.active(calendar,'calendar');proof(basis)
        need(not r.actual,'imported_actual_needs_separate_reconciliation')
        integer(opening_minor);integer(block_minutes,1,1440)
        need(isinstance(capacity,list) and 1<=len(capacity)<=12,'bounded_calendar_required')
        for x in capacity:integer(x,0,1440)
        s={'registry':export_registry(r),'account':account,'calendar':calendar,'basis':basis,'opening_minor':opening_minor,
           'block_minutes':block_minutes,'capacity':capacity,'now':0,'bundles':{},'actuals':{},'receipts':{},'receipt_aliases':{},'observations':{}}
        owner=r.owner;token=secrets.token_hex(24);event={'op':'bootstrap','basis':basis,'authority':'NONE'};state_hash=digest(s)
        head=digest([owner,0,'GENESIS',event,state_hash])
        with self.tx(True) as db:
            need(not db.execute('SELECT 1 FROM owner WHERE owner=?',(owner,)).fetchone(),'owner_already_initialized')
            db.execute('INSERT INTO owner VALUES(?,?,?,?,?,?)',(owner,digest(token),1,canon(s),0,head))
            db.execute('INSERT INTO audit VALUES(?,?,?,?,?,?)',(owner,0,'GENESIS',canon(event),state_hash,head))
        return token
    def auth(self,db,owner,token):
        row=db.execute('SELECT * FROM owner WHERE owner=?',(owner,)).fetchone()
        if not row or not row['active'] or not isinstance(token,str) or not hmac.compare_digest(row['token_hash'],digest(token)):
            raise PermissionError('owner_authorization_required')
        s=json.loads(row['state'])
        last=db.execute('SELECT * FROM audit WHERE owner=? AND generation=?',(owner,row['generation'])).fetchone()
        need(last and digest(s)==last['state_hash'] and row['head']==last['hash'] and
             digest([owner,row['generation'],last['prev'],json.loads(last['event']),last['state_hash']])==last['hash'],'state_integrity_mismatch')
        return s,row['generation'],row['head']
    def persist(self,db,owner,s,gen,head,event,*,active=True,_fault=None):
        if _fault=='before_state':raise InjectedFailure(_fault)
        n=gen+1;hs=digest(s);newhead=digest([owner,n,head,event,hs])
        z=db.execute('UPDATE owner SET state=?,generation=?,head=?,active=? WHERE owner=? AND generation=? AND head=?',
                     (canon(s),n,newhead,int(active),owner,gen,head))
        need(z.rowcount==1,'generation_compare_and_swap_failed')
        if _fault=='after_state':raise InjectedFailure(_fault)
        db.execute('INSERT INTO audit VALUES(?,?,?,?,?,?)',(owner,n,head,canon(event),hs,newhead))
        if _fault=='after_audit':raise InjectedFailure(_fault)
        return n
    @staticmethod
    def require_version(gen,expected,confirmed):
        need(confirmed is True,'explicit_confirmation_required')
        need(type(expected) is int and gen==expected,'stale_portfolio_generation')
    @staticmethod
    def active_items(s,exclude=None):
        return [(bid,ref,item) for bid,b in s['bundles'].items() if bid!=exclude for ref,item in b['items'].items() if item['status']=='HELD']
    @staticmethod
    def amounts(s,exclude=None):
        items=Portfolio.active_items(s,exclude);held=sum(item['forecast']['cost'] for _,_,item in items)
        time=[0]*len(s['capacity']);use=[0]*len(time)
        for _,_,item in items:
            for slot in range(item['forecast']['start'],item['forecast']['end']):time[slot]+=s['block_minutes']
        for a in s['actuals'].values():
            for slot,v in a['minutes'].items():use[int(slot)]+=v
        consumed=sum(a['amount'] for a in s['actuals'].values())
        return {'cash_open':s['opening_minor'],'cash_actual':consumed,'cash_held':held,
                'cash_remaining':s['opening_minor']-consumed-held,'time_held':time,'time_actual':use,
                'time_remaining':[cap-h-u for cap,h,u in zip(s['capacity'],time,use)]}
    @staticmethod
    def actual_valid(s,r,ref,seen=None):
        seen=set() if seen is None else set(seen)
        if ref in seen:return False
        seen.add(ref);a=s['actuals'].get(ref);t=r.tasks.get(ref)
        if not a or not t:return False
        try:
            if a['versions']!=r.versions([ref]) or a['basis']!=s['basis']:return False
        except Blocked:return False
        for pred in t['predecessors']:
            p=s['actuals'].get(pred)
            if not p or p['finish']>a['start'] or not Portfolio.actual_valid(s,r,pred,seen):return False
        return True
    @staticmethod
    def risks(s):
        r=load_registry(s['registry']);a=Portfolio.amounts(s);issues=[]
        if a['cash_remaining']<0:issues.append('CASH_OVERCOMMITTED')
        if any(x<0 for x in a['time_remaining']):issues.append('TIME_OVERCOMMITTED')
        for ref in s['actuals']:
            if not Portfolio.actual_valid(s,r,ref):issues.append('ACTUAL_DEPENDENCY_CONFLICT:'+ref)
        for bid,ref,item in Portfolio.active_items(s):
            if item['forecast']['start']<s['now']:issues.append('ELAPSED_HELD:'+bid+':'+ref)
            for pred in r.tasks[ref]['predecessors']:
                a=s['actuals'].get(pred)
                if a and (not Portfolio.actual_valid(s,r,pred) or a['finish']>item['forecast']['start']):
                    issues.append('HELD_DEPENDENCY_CONFLICT:'+bid+':'+ref)
        return sorted(set(issues))
    def view(self,owner,token):
        with self.tx() as db:
            s,g,h=self.auth(db,owner,token)
            return {'generation':g,'head':h,'state':s,'amounts':self.amounts(s),'risks':self.risks(s),'authority':'NONE'}
    def events(self,owner,token):
        with self.tx() as db:
            s,g,h=self.auth(db,owner,token);rows=db.execute('SELECT * FROM audit WHERE owner=? ORDER BY generation',(owner,)).fetchall()
            prev='GENESIS';result=[]
            for i,row in enumerate(rows):
                e=json.loads(row['event']);need(row['generation']==i and row['prev']==prev and
                    row['hash']==digest([owner,i,prev,e,row['state_hash']]),'audit_chain_invalid')
                prev=row['hash'];result.append({'generation':i,'event':e,'state_hash':row['state_hash'],'hash':prev})
            need(len(result)==g+1 and prev==h,'audit_head_invalid');return result
    def edit(self,owner,token,expected,op,args,confirmed,*,_fault=None):
        need(op in ('bind','attach_source','define','plan','retire'),'unsupported_identity_edit')
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed);r=load_registry(s['registry'])
            if op in ('define','retire'):
                ref=args['ref']
                # Do not change any version in a held or completed closure, or retire active resource basis.
                protected={k for _,_,item in self.active_items(s) for k in item['versions']}|{k for a in s['actuals'].values() for k in a['versions']}
                need(ref not in protected,'held_or_observed_identity_requires_reconciliation')
                need(not(op=='retire' and ref in (s['account'],s['calendar'])),'basis_resource_retirement_requires_reconciliation')
            if op=='plan':
                need(not any(args['pid'] in b['selected'] and any(i['status']=='HELD' for i in b['items'].values()) for b in s['bundles'].values()),'active_plan_membership_requires_bundle_reconciliation')
            getattr(r,op)(owner,r.gen,**args,confirmed=True)
            s['registry']=export_registry(r)
            return self.persist(db,owner,s,g,h,{'op':'identity_'+op,'args':clone(args)},_fault=_fault)
    def alias_receipt(self,owner,token,expected,alias,canonical,evidence,confirmed,*,_fault=None):
        """Confirmed scoped economic equivalence; no automatic fuzzy merge.
        Once an identity has been consumed or used as another alias root, a
        competing rebind requires separate historical reconciliation.
        """
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed);proof(evidence)
            need(isinstance(alias,(list,tuple)) and len(alias)==2 and isinstance(canonical,(list,tuple)) and len(canonical)==2,'receipt_identity_pair_required')
            a=canon([key(alias[0]),key(alias[1])]);c=canon([key(canonical[0]),key(canonical[1])])
            aliases=s['receipt_aliases'];c=aliases.get(c,c)
            need(a!=c and a not in aliases and a not in aliases.values() and a not in s['receipts'],'receipt_identity_reconciliation_required')
            aliases[a]=c
            return self.persist(db,owner,s,g,h,{'op':'receipt_alias','alias':a,'canonical':c,'evidence':evidence},_fault=_fault)
    def advance(self,owner,token,expected,now,confirmed):
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed);integer(now,s['now']+1,len(s['capacity']))
            s['now']=now;return self.persist(db,owner,s,g,h,{'op':'clock_advance','now':now})
    def _offer(self,s,g,owner,bundle,expected_rev,selected,prior_unused,scope):
        key(bundle);integer(expected_rev);need(type(prior_unused) is bool,'explicit_prior_unused_required')
        need(scope=='CONFIRMED_NEW_OR_UNUSED_REPLACEMENT','demand_scope_unknown')
        old=s['bundles'].get(bundle)
        need((not old and expected_rev==0 and prior_unused is False) or (old and old['rev']==expected_rev and old['status']=='ACTIVE' and prior_unused is True),'stale_or_closed_bundle')
        if old:
            need(all(i['status']=='HELD' and i['forecast']['start']>=s['now'] for i in old['items'].values()),'prior_usage_requires_reconciliation')
        need(isinstance(selected,dict) and 1<=len(selected)<=12,'explicit_plan_selection_required')
        r=load_registry(s['registry']);roots=set()
        for pid,rev in selected.items():
            p=r.plans.get(pid);need(p and type(rev) is int and p['rev']==rev,'stale_plan_revision')
            need(p['versions']==r.versions(p['options'].values()),'stale_plan_dependency_versions');roots.update(p['options'].values())
        versions=r.versions(roots);pending=[];done=[]
        for ref in versions:
            t=r.tasks[ref];need(t['account']==s['account'] and t['calendar']==s['calendar'],'resource_identity_mismatch')
            if ref in s['actuals']:
                need(self.actual_valid(s,r,ref),'actual_completion_requires_reconciliation');done.append(ref)
            else:pending.append(ref)
        holders={ref:bid for bid,ref,_ in self.active_items(s,exclude=bundle)}
        if set(pending)&holders.keys():
            return {'status':'UNKNOWN','reason':'task_already_committed_in_another_bundle','blocked_tasks':sorted(set(pending)&holders.keys()),'authority':'NONE'}
        if not pending:return {'status':'NO_NEW_COMMITMENT','completed':done,'authority':'NONE'}
        need(len(pending)<=6,'bounded_task_count_exceeded')
        amounts=self.amounts(s,exclude=bundle)
        if amounts['cash_remaining']<0 or any(v<0 for v in amounts['time_remaining']):
            return {'status':'INFEASIBLE','reason':'existing_resource_overcommit','authority':'NONE'}
        occupied=tuple(i for i in range(len(s['capacity'])) if i<s['now'] or amounts['time_held'][i] or amounts['time_actual'][i] or amounts['time_remaining'][i]<s['block_minutes'])
        tasks=[]
        for i,ref in enumerate(pending):
            t=r.tasks[ref];modes=[]
            for m in t['modes']:
                need(m['deadline']<=len(s['capacity']),'task_outside_horizon')
                modes.append(ScheduleMode(m['id'],m['release'],m['deadline'],m['duration'],m['cost'],1<<i))
            tasks.append(ScheduleTask(ref,tuple(modes),tuple(p for p in t['predecessors'] if p not in done)))
        problem=ScheduleProblem(len(s['capacity']),amounts['cash_remaining'],(1<<len(tasks))-1,tuple(tasks),occupied)
        try:w=solve_joint_schedule(problem)
        except (ValueError,ScheduleSearchLimit):return {'status':'UNKNOWN','reason':'solver_out_of_scope','authority':'NONE'}
        if not w:return {'status':'INFEASIBLE','reason':'cash_time_or_dependency','authority':'NONE'}
        by_id={t.task_id:t for t in tasks};items={}
        for p in w.placements:
            mode=next(m for m in by_id[p.task_id].modes if m.mode_id==p.mode_id)
            items[p.task_id]={'forecast':{'cost':mode.cost,'start':p.start,'end':p.end,'mode':p.mode_id},
                              'versions':r.versions([p.task_id]),'status':'HELD'}
        body={'owner':owner,'generation':g,'bundle':bundle,'expected_rev':expected_rev,'selected':dict(selected),'prior_unused':prior_unused,
              'scope':scope,'basis':s['basis'],'state_hash':digest(s),'versions':versions,'completed':done,
              'items':items,'cash_cost':w.cost,'block_minutes':s['block_minutes'],'cash_available':amounts['cash_remaining'],'fixed_slots':list(occupied)}
        return {'status':'READY','body':body,'sha256':digest(body),'authority':'NONE','execution':False}
    def preview(self,owner,token,bundle,expected_rev,selected,*,prior_unused=False,scope='CONFIRMED_NEW_OR_UNUSED_REPLACEMENT'):
        with self.tx() as db:
            s,g,h=self.auth(db,owner,token)
            try:return self._offer(s,g,owner,bundle,expected_rev,selected,prior_unused,scope)
            except Blocked as e:return {'status':'UNKNOWN','reason':str(e),'authority':'NONE'}
    def commit(self,owner,token,offer,confirmed,*,_fault=None):
        need(confirmed is True,'explicit_commitment_confirmation_required')
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);need(offer.get('status')=='READY','ready_readback_required')
            b=offer['body'];fresh=self._offer(s,g,owner,b['bundle'],b['expected_rev'],b['selected'],b['prior_unused'],b['scope'])
            need(fresh==offer and fresh['status']=='READY','stale_or_changed_readback')
            bid=b['bundle'];old=s['bundles'].get(bid);rev=b['expected_rev']+1
            history=copy.deepcopy(old['history']) if old else []
            history.append({'rev':rev,'binding':clone(b),'readback':offer['sha256']})
            s['bundles'][bid]={'rev':rev,'status':'ACTIVE','selected':clone(b['selected']),'items':clone(b['items']),'history':history}
            a=self.amounts(s)
            need(a['cash_remaining']>=0 and min(a['time_remaining'])>=0,'atomic_commit_capacity_violation')
            n=self.persist(db,owner,s,g,h,{'op':'commit' if not old else 'replace_unused','bundle':bid,'revision':rev,'readback':offer['sha256']},_fault=_fault)
            return {'status':'RESERVED_RESEARCH_ONLY','generation':n,'revision':rev,'authority':'NONE','execution':False}
    def cancel(self,owner,token,expected,bundle,revision,confirmed,no_actual_use,*,_fault=None):
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed)
            b=s['bundles'].get(bundle);need(b and type(revision) is int and b['rev']==revision and b['status']=='ACTIVE','stale_or_closed_bundle')
            need(no_actual_use is True,'explicit_remaining_unused_required')
            for i in b['items'].values():
                if i['status']=='HELD':need(i['forecast']['start']>=s['now'],'elapsed_hold_requires_reconciliation')
            for i in b['items'].values():
                if i['status']=='HELD':i['status']='CANCELED'
            b['rev']+=1;b['status']='CANCELED'
            return self.persist(db,owner,s,g,h,{'op':'cancel_remaining','bundle':bundle,'prior_revision':revision},_fault=_fault)
    @staticmethod
    def observation(s,r,ref,item,amount,minutes,start,finish,receipt,obs,evidence,*,prior=None):
        integer(amount);integer(start,0,len(s['capacity'])-1);integer(finish,start+1,s['now']);proof(evidence)
        need(isinstance(receipt,(list,tuple)) and len(receipt)==2,'receipt_namespace_and_id_required')
        receipt=[key(receipt[0]),key(receipt[1])];key(obs)
        # Full explicit zero for every originally scheduled slot; actual extras allowed only elapsed.
        need(isinstance(minutes,dict),'actual_time_scope_required')
        norm={}
        for k,v in minutes.items():
            need(isinstance(k,str) and k.isdigit() and str(int(k))==k,'canonical_slot_required')
            slot=integer(int(k),0,s['now']-1);integer(v,0,1440)
            need(not v or start<=slot<finish,'actual_minutes_outside_observed_span');norm[k]=v
        need(set(map(str,range(item['forecast']['start'],item['forecast']['end'])))<=norm.keys(),'missing_explicit_planned_slot_actual')
        need(any(norm.values()),'completion_requires_observed_work')
        receipt_key=canon(receipt);receipt_root=s['receipt_aliases'].get(receipt_key,receipt_key)
        if prior:
            need(receipt==prior['receipt'] and receipt_root==prior['receipt_canonical'] and obs==prior['observation'],'correction_must_preserve_economic_identity')
        else:
            need(receipt_root not in s['receipts'] and obs not in s['observations'],'duplicate_economic_or_observation_identity')
        for pred in r.tasks[ref]['predecessors']:
            p=s['actuals'].get(pred)
            need(p and Portfolio.actual_valid(s,r,pred) and p['finish']<=start,'actual_predecessor_unverified')
        return {'task':ref,'amount':amount,'minutes':norm,'start':start,'finish':finish,'receipt':receipt,'receipt_canonical':receipt_root,'observation':obs,
                'evidence':evidence,'versions':item['versions'],'basis':s['basis'],'revision':prior['revision']+1 if prior else 1}
    def settle(self,owner,token,expected,bundle,revision,ref,amount,minutes,start,finish,receipt,obs,evidence,confirmed,closed,*,_fault=None):
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed);need(closed is True,'explicit_actual_closure_required')
            b=s['bundles'].get(bundle);need(b and b['status']=='ACTIVE' and b['rev']==revision,'stale_or_closed_bundle')
            i=b['items'].get(ref);need(i and i['status']=='HELD' and ref not in s['actuals'],'task_not_held_or_already_observed')
            r=load_registry(s['registry']);need(i['versions']==r.versions([ref]),'stale_task_dependency_versions')
            a=self.observation(s,r,ref,i,amount,minutes,start,finish,receipt,obs,evidence)
            a.update(bundle=bundle,bundle_rev=revision,forecast=clone(i['forecast']))
            s['actuals'][ref]=a;s['receipts'][a['receipt_canonical']]=ref;s['observations'][obs]=ref
            i['status']='SETTLED';b['rev']+=1
            if all(x['status']=='SETTLED' for x in b['items'].values()):b['status']='SETTLED'
            n=self.persist(db,owner,s,g,h,{'op':'actual_close','task':ref,'actual':clone(a)},_fault=_fault)
            return {'status':'OBSERVED_RESEARCH_ONLY','generation':n,'bundle_revision':b['rev'],'risks':self.risks(s),'authority':'NONE'}
    def correct(self,owner,token,expected,ref,actual_rev,amount,minutes,start,finish,receipt,obs,evidence,confirmed,*,_fault=None):
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed)
            a=s['actuals'].get(ref);need(a and type(actual_rev) is int and a['revision']==actual_rev and a['basis']==s['basis'],'stale_actual_or_basis')
            b=s['bundles'][a['bundle']];i=b['items'][ref];r=load_registry(s['registry'])
            n=self.observation(s,r,ref,i,amount,minutes,start,finish,receipt,obs,evidence,prior=a)
            n.update(bundle=a['bundle'],bundle_rev=a['bundle_rev'],forecast=clone(a['forecast']))
            s['actuals'][ref]=n
            gen=self.persist(db,owner,s,g,h,{'op':'actual_correct','task':ref,'prior':clone(a),'corrected':clone(n)},_fault=_fault)
            return {'status':'CORRECTED_RESEARCH_ONLY','generation':gen,'risks':self.risks(s),'authority':'NONE'}
    def feedback(self,owner,token,ref):
        with self.tx() as db:
            s,g,h=self.auth(db,owner,token);a=s['actuals'].get(ref);need(a,'no_observed_actual')
            f=a['forecast'];minutes=sum(a['minutes'].values())
            return {'forecast':clone(f),'actual_revision':a['revision'],'actual_cost':a['amount'],'actual_minutes':minutes,
                    'cash_error':a['amount']-f['cost'],'time_error':minutes-(f['end']-f['start'])*s['block_minutes'],
                    'completion_valid':self.actual_valid(s,load_registry(s['registry']),ref),'training_allowed':False,'authority':'NONE'}
    def revoke(self,owner,token,expected,confirmed):
        with self.tx(True) as db:
            s,g,h=self.auth(db,owner,token);self.require_version(g,expected,confirmed)
            return self.persist(db,owner,s,g,h,{'op':'revoke'},active=False)
