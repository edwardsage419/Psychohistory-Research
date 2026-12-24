"""PF14 research: actual PF13 source trial -> explicitly saved forecast -> reported feedback.
No resource consumption, reservations, fact verification, production mutations or learning.
"""
from contextlib import contextmanager
from datetime import datetime,timezone
from copy import deepcopy
import hmac,json,secrets,sqlite3,threading,time
from option_trial import OptionGateway,hashval,norm
SAVE='仅保存所选方案及试算预测'
REPLACE='确认旧方案未执行，仅保存新版本预测'
REPORT='仅保存本人报告的实际结果'
CORRECT='仅更正本人报告的实际结果'
WITHDRAW='撤回本人报告的实际结果'
ACTIONS={'add':REPORT,'correct':CORRECT,'withdraw':WITHDRAW}
METRIC='USER_REPORTED_COMMON_0_100'
def need(ok,reason):
    if not ok:raise ValueError(reason)
def safe(status,**kw):return dict(status=status,authority='NONE',resource_ledger_write=False,execution=False,commitment=False,training=False,**kw)
def label(x):
    need(isinstance(x,str) and 0<len(x)<=120 and x.strip()==x,'explicit_identity_required');return x
def integer(x,lo=0,hi=10**9):
    need(type(x)is int and lo<=x<=hi,'invalid_quantity');return x
def stamp(x):
    d=datetime.fromisoformat(x);need(d.tzinfo is not None,'offset_required');return d
def canon(x):return json.dumps(norm(x),ensure_ascii=False,sort_keys=True,separators=(',',':'))
def feedback(forecast,observation):
    blank={'cost_delta_minor':None,'time_delta_minutes':None,'score_difference_interval':None,
           'assumed_opportunity_loss':None,'observed_counterfactual':None,'causal_effect':None}
    if not observation or observation['kind']=='withdraw':return blank
    v=observation['values'];p=forecast['prediction'];o=dict(blank)
    if v['minor'] is not None:o['cost_delta_minor']=v['minor']-p['minor']
    if v['minutes'] is not None:o['time_delta_minutes']=v['minutes']-p['minutes']
    a=v['score']
    if a is not None and p['benefit'] is not None:
        lo,hi=p['benefit'];o['score_difference_interval']=[a-hi,a-lo]
    # Original alternative assumptions only. Never assign an observed value to an unchosen plan.
    alts=[x for x in forecast['alternatives'] if x['id']!=forecast['selected']]
    if a is not None and alts and all(x['base']!='UNKNOWN' for x in alts):
        ids=[x for x in alts if x['base']=='FEASIBLE']
        if ids and all(x['benefit'] is not None for x in ids):
            o['assumed_opportunity_loss']={'bounds':[max(0,max(x['benefit'][0] for x in ids)-a),
                max(0,max(x['benefit'][1] for x in ids)-a)],'alternatives':[x['id'] for x in ids],
                'basis':'FROZEN_REPORTED_ALTERNATE_BOUNDS_NOT_OBSERVED'}
    return o
class Journal:
    """Local synthetic owner namespace. State row and append-only audit updated atomically."""
    def __init__(self,path):
        self.path=str(path)
        with self.tx(True) as db:
            db.execute('CREATE TABLE IF NOT EXISTS owners(id TEXT PRIMARY KEY, token TEXT, active INT, generation INT, state TEXT, head TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS events(owner TEXT, generation INT, previous TEXT, event TEXT, state_hash TEXT, head TEXT, PRIMARY KEY(owner,generation))')
    @contextmanager
    def tx(self,write=False):
        db=sqlite3.connect(self.path,timeout=10,isolation_level=None);db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db;db.commit()
        except BaseException:
            db.rollback();raise
        finally:db.close()
    def grant(self,owner,confirmed):
        label(owner);need(confirmed is True,'explicit_local_synthetic_record_grant_required')
        tok=secrets.token_hex(32);s={'records':{}};e={'kind':'grant','scope':'LOCAL_RESEARCH_RECORD_ONLY'};sh=hashval(s);head=hashval([owner,0,'GENESIS',e,sh])
        with self.tx(True) as db:
            need(db.execute('SELECT 1 FROM owners WHERE id=?',(owner,)).fetchone() is None,'owner_already_exists')
            db.execute('INSERT INTO owners VALUES(?,?,?,?,?,?)',(owner,hashval(tok),1,0,canon(s),head))
            db.execute('INSERT INTO events VALUES(?,?,?,?,?,?)',(owner,0,'GENESIS',canon(e),sh,head))
        return tok
    def read(self,db,owner,token):
        r=db.execute('SELECT * FROM owners WHERE id=?',(owner,)).fetchone()
        need(r and r['active']==1 and isinstance(token,str) and hmac.compare_digest(r['token'],hashval(token)),'record_grant_required')
        s=json.loads(r['state']);rows=db.execute('SELECT * FROM events WHERE owner=? ORDER BY generation',(owner,)).fetchall()
        prev='GENESIS'
        for i,x in enumerate(rows):
            need(x['generation']==i and x['previous']==prev and x['head']==hashval([owner,i,prev,json.loads(x['event']),x['state_hash']]),'audit_integrity')
            prev=x['head']
        need(len(rows)==r['generation']+1 and prev==r['head'] and hashval(s)==rows[-1]['state_hash'],'state_integrity')
        return s,r['generation'],r['head']
    def view(self,owner,token):
        with self.tx() as db:
            s,g,h=self.read(db,owner,token);return dict(state=s,generation=g,head=h)
    def write(self,db,owner,s,g,h,e,active=1):
        n=g+1;sh=hashval(s);head=hashval([owner,n,h,e,sh])
        r=db.execute('UPDATE owners SET state=?,generation=?,head=?,active=? WHERE id=? AND generation=? AND head=?',(canon(s),n,head,active,owner,g,h))
        need(r.rowcount==1,'stale_generation')
        db.execute('INSERT INTO events VALUES(?,?,?,?,?,?)',(owner,n,h,canon(e),sh,head))
        return n
    def revoke(self,owner,token,confirmed):
        need(confirmed is True,'explicit_revoke_required')
        with self.tx(True) as db:
            s,g,h=self.read(db,owner,token);self.write(db,owner,s,g,h,{'kind':'revoke'},active=0)
    def purge(self,owner,token,confirmed):
        need(confirmed is True,'explicit_delete_required')
        with self.tx(True) as db:
            self.read(db,owner,token);db.execute('DELETE FROM events WHERE owner=?',(owner,));db.execute('DELETE FROM owners WHERE id=?',(owner,))
        return safe('DELETED',record_write=True)
class History:
    def __init__(self,hub,journal,*,owns_session,mono=time.monotonic,ttl=120):
        need(callable(owns_session),'trusted_session_owner_resolver_required');self.owns_session=owns_session;self.hub=hub;self.j=journal;self.options=OptionGateway(hub);self.mono=mono;self.ttl=ttl;self.items={};self.lock=threading.RLock()
    def issue(self,kind,body,card):
        now=self.mono();self.items={k:v for k,v in self.items.items() if v['expiry']>now}
        need(len(self.items)<64,'challenge_limit')
        nonce=secrets.token_urlsafe(24);self.items[nonce]={'kind':kind,'body':deepcopy(body),'expiry':now+self.ttl}
        return safe('REVIEW_REQUIRED',challenge=nonce,digest=hashval(body),review=deepcopy(card),record_write=False)
    def take(self,kind,nonce,digest,owner,action):
        x=self.items.get(nonce);need(x and x['kind']==kind and x['expiry']>self.mono(),'unknown_consumed_or_expired')
        b=x['body'];need(b['owner']==owner and digest==hashval(b) and action==b['action'],'wrong_review_binding')
        return deepcopy(b)
    def select_body(self,s,g,owner,record,prior,binding,chosen,action):
        label(record);integer(prior);need(self.owns_session(owner,binding) is True,'source_session_owner_not_verified');need(action==(SAVE if prior==0 else REPLACE),'separate_save_or_replace_action')
        snap=self.options._snapshot(binding);f=snap['frame'];need(f['status']=='COMPARISON','incomplete_live_comparison')
        match=[x for x in f['rows'] if x['id']==chosen];need(len(match)==1,'explicit_selected_plan_required')
        r=match[0];need(r['base']=='FEASIBLE' and r['base_result']['status']=='FEASIBLE' and bool(r['base_result']['placements']),'current_reported_feasibility_required')
        session=[binding['session_id'],binding['session_instance']]
        old=s['records'].get(record)
        need(all(x['session']!=session for k,x in s['records'].items() if k!=record),'session_already_has_record')
        if old:
            need(old['session']==session and len(old['versions'])==prior,'wrong_record_or_revision')
            prev=old['versions'][-1];need(not prev['observations'],'prior_report_requires_reconciliation')
            need(stamp(f['as_of'])<stamp(prev['forecast']['first_start']),'prior_possible_use_requires_reconciliation')
        else:need(prior==0,'record_missing')
        state=f['state'];alternatives=[{k:x[k] for k in ('id','minor','minutes','benefit','base','conditional')} for x in f['rows']]
        placements=r['base_result']['placements']
        # PF11 placements use dated ISO instants.
        first=min(x['start'] for x in placements)
        pred={k:r[k] for k in ('minor','minutes','benefit')}
        forecast=dict(selected=chosen,metric=METRIC,prediction=pred,alternatives=alternatives,as_of=f['as_of'],
                      first_start=first,through=r['problem']['through'],tasks=state['plans'][chosen],
                      retained=chosen in f['base']['retained'],source_sha256=f['source_sha256'],trial_digest=hashval(snap),
                      qualification='REPORTED_FORECAST_ONLY',binding=deepcopy(binding))
        if old:need(hashval(forecast)!=hashval(old['versions'][-1]['forecast']),'duplicate_forecast')
        return dict(owner=owner,record=record,prior=prior,generation=g,action=action,forecast=norm(forecast)),snap['card']
    def select_review(self,owner,token,record,prior,binding,chosen,action):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token);b,card=self.select_body(s,g,owner,record,prior,binding,chosen,action)
                return self.issue('select',b,dict(action=action,record=record,version=prior+1,selected=chosen,
                    prediction=b['forecast']['prediction'],stored_fields='所选方案、任务、预测、各方案原报告的比较值、时间窗口、来源摘要及会话版本；不存原始对话和余额明细',qualified='仅本地保存预测，无资金或时间预留，不证明实际执行',trial=card))
        except sqlite3.Error:return safe('UNKNOWN',reason='local_storage_transaction_failed',record_write=False)
        except (ValueError,KeyError,TypeError,PermissionError,IndexError,OverflowError) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def select_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('select',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token);f=b['forecast']
                fresh,_=self.select_body(s,g,owner,b['record'],b['prior'],f['binding'],f['selected'],action)
                need(fresh==b,'source_or_journal_changed')
                row=s['records'].setdefault(b['record'],{'session':[f['binding']['session_id'],f['binding']['session_instance']],'versions':[]})
                row['versions'].append({'forecast':f,'forecast_hash':hashval(f),'observations':[]})
                n=self.j.write(db,owner,s,g,h,{'kind':'forecast','record':b['record'],'revision':b['prior']+1,'forecast_hash':hashval(f)})
            self.items.pop(nonce,None)
            return safe('SAVED_FORECAST_ONLY',record_write=True,generation=n,revision=b['prior']+1)
        except sqlite3.Error:return safe('UNKNOWN',reason='local_storage_transaction_failed',record_write=False)
        except (ValueError,KeyError,TypeError,PermissionError,IndexError,OverflowError) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def observation_body(self,s,g,owner,record,rev,prior,kind,obs,values,at,evidence):
        label(record);label(obs);label(evidence);integer(rev,1);integer(prior);need(kind in ACTIONS,'unsupported_report_action')
        r=s['records'].get(record);need(r and len(r['versions'])==rev,'historical_selection_requires_reconciliation')
        v=r['versions'][-1];f=v['forecast'];hist=v['observations'];need(hashval(f)==v['forecast_hash'],'forecast_integrity')
        need(len(hist)==prior,'stale_report_revision')
        if kind=='add':
            need(not hist,'existing_report_requires_correction')
            need(not any(y['id']==obs for rr in s['records'].values() for vv in rr['versions'] for y in vv['observations']),'duplicate_observation_identity')
        else:need(hist and hist[-1]['id']==obs and hist[-1]['kind']!='withdraw','current_report_identity_required')
        now=self.hub._clock();d=stamp(at)
        need(stamp(f['first_start'])<=d<=now,'actual_time_outside_observed_window')
        if kind=='withdraw':
            need(values is None and at==hist[-1]['at'],'withdraw_exact_observation_required')
        else:
            need(isinstance(values,dict) and set(values)=={'minor','minutes','score','score_metric'},'full_report_fields_required')
            for k in ('minor','minutes','score'):
                x=values[k]
                if x is not None:integer(x,0,100 if k=='score' else 10**9)
            need(values['score_metric']==(f['metric'] if values['score'] is not None else None),'actual_score_metric_mismatch')
            need(any(values[k] is not None for k in ('minor','minutes','score')),'no_observation')
        o=dict(id=obs,kind=kind,values=values,at=at,evidence=evidence,scope='USER_REPORTED_SELECTED_PLAN_TOTAL')
        return norm(dict(owner=owner,record=record,revision=rev,prior=prior,generation=g,action=ACTIONS[kind],observation=o,forecast_hash=v['forecast_hash']))
    def feedback_review(self,owner,token,record,rev,prior,kind,obs,values,at,evidence):
        try:
            with self.lock,self.j.tx() as db:
                s,g,_=self.j.read(db,owner,token);b=self.observation_body(s,g,owner,record,rev,prior,kind,obs,values,at,evidence)
                f=s['records'][record]['versions'][-1]['forecast']
                return self.issue('feedback',b,dict(action=b['action'],record=record,revision=rev,report=b['observation'],comparison=feedback(f,b['observation']),qualification='用户报告，未核实；不会记账或改写预测'))
        except sqlite3.Error:return safe('UNKNOWN',reason='local_storage_transaction_failed',record_write=False)
        except (ValueError,KeyError,TypeError,PermissionError,IndexError,OverflowError) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def feedback_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('feedback',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token);o=b['observation']
                fresh=self.observation_body(s,g,owner,b['record'],b['revision'],b['prior'],o['kind'],o['id'],o['values'],o['at'],o['evidence'])
                need(fresh==b,'journal_changed')
                v=s['records'][b['record']]['versions'][-1];v['observations'].append(o)
                n=self.j.write(db,owner,s,g,h,{'kind':'feedback','record':b['record'],'forecast_revision':b['revision'],'report_revision':b['prior']+1,'report_hash':hashval(o)})
                result=feedback(v['forecast'],o)
            self.items.pop(nonce,None)
            return safe('SAVED_REPORTED_FEEDBACK_ONLY',record_write=True,generation=n,comparison=result)
        except sqlite3.Error:return safe('UNKNOWN',reason='local_storage_transaction_failed',record_write=False)
        except (ValueError,KeyError,TypeError,PermissionError,IndexError,OverflowError) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
