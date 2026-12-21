"""Research-only owner-scoped atomic canonical resource journal (SQLite stdlib).
No native code changes, bank calls, action execution, real credentials or product admission.
Explicit synthetic owner tokens; stable canonical resource IDs must be reconciled upstream.
"""
import sqlite3,json,secrets,hashlib,hmac,re
from datetime import date
from contextlib import contextmanager

def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def ident(x):
    require(isinstance(x,str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,80}',x),'canonical_identity_required');return x
def numeric(x,*,negative=False):
    require(type(x) is int and (-10**12 if negative else 0)<=x<=10**12,'exact_integer_required');return x
def day(x):
    require(isinstance(x,str) and date.fromisoformat(x).isoformat()==x,'civil_date_required');return x

class Journal:
    def __init__(self,path):
        self.path=str(path)
        with self.tx(True) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS owners(owner TEXT PRIMARY KEY,token TEXT NOT NULL,active INTEGER NOT NULL,gen INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS pools(owner TEXT NOT NULL,id TEXT NOT NULL,kind TEXT NOT NULL,unit TEXT NOT NULL,resource TEXT NOT NULL,day TEXT,as_of TEXT NOT NULL,capacity INTEGER NOT NULL,basis INTEGER NOT NULL,source TEXT NOT NULL,PRIMARY KEY(owner,id));
            CREATE TABLE IF NOT EXISTS pool_bases(owner TEXT NOT NULL,pool TEXT NOT NULL,source TEXT NOT NULL,PRIMARY KEY(owner,pool,source));
            CREATE TABLE IF NOT EXISTS plans(owner TEXT NOT NULL,id TEXT NOT NULL,rev INTEGER NOT NULL,status TEXT NOT NULL,alloc TEXT NOT NULL,forecast TEXT,PRIMARY KEY(owner,id));
            CREATE TABLE IF NOT EXISTS actuals(owner TEXT NOT NULL,pool TEXT NOT NULL,ref TEXT NOT NULL,plan TEXT NOT NULL,plan_rev INTEGER NOT NULL,rev INTEGER NOT NULL,amount INTEGER NOT NULL,basis INTEGER NOT NULL,PRIMARY KEY(owner,pool,ref));
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,owner TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL);
            """)
    @contextmanager
    def tx(self,write=False):
        db=sqlite3.connect(self.path,timeout=10,isolation_level=None);db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN');yield db
            if db.in_transaction:db.commit()
        except Exception:
            if db.in_transaction:db.rollback()
            raise
        finally:db.close()
    def grant(self,owner,confirmed):
        ident(owner);require(confirmed is True,'explicit_synthetic_owner_grant_required');token=secrets.token_hex(24)
        with self.tx(True) as db:
            prior=db.execute('SELECT 1 FROM owners WHERE owner=?',(owner,)).fetchone()
            if prior:db.execute('UPDATE owners SET token=?,active=1,gen=gen+1 WHERE owner=?',(digest(token),owner))
            else:db.execute('INSERT INTO owners VALUES(?,?,1,0)',(owner,digest(token)))
        return token
    def auth(self,db,owner,token):
        row=db.execute('SELECT token,active,gen FROM owners WHERE owner=?',(owner,)).fetchone()
        if not row or not row['active'] or not isinstance(token,str) or not hmac.compare_digest(row['token'],digest(token)):raise PermissionError('owner_authority_required')
        return row['gen']
    def event(self,db,owner,kind,payload):
        db.execute('INSERT INTO events(owner,kind,payload) VALUES(?,?,?)',(owner,kind,canon(payload)))
        db.execute('UPDATE owners SET gen=gen+1 WHERE owner=?',(owner,))
    def revoke(self,owner,token,confirmed):
        require(confirmed is True,'explicit_revocation_required')
        with self.tx(True) as db:
            self.auth(db,owner,token);db.execute('UPDATE owners SET active=0,gen=gen+1 WHERE owner=?',(owner,))
    def create_pool(self,owner,token,*,kind,resource,unit,on,as_of,capacity,source,confirmed):
        require(confirmed is True,'explicit_pool_binding_required');ident(resource);ident(source);day(as_of);numeric(capacity)
        require((kind=='cash' and unit in ('CNY','USD','EUR') and on is None) or (kind=='time' and unit=='min' and on is not None and day(on)>=as_of and capacity<=1440),'pool_kind_scope')
        pool=digest([owner,kind,resource,unit,on])[:32]
        with self.tx(True) as db:
            self.auth(db,owner,token);require(not db.execute('SELECT 1 FROM pools WHERE owner=? AND id=?',(owner,pool)).fetchone(),'pool_already_bound_do_not_clone')
            db.execute('INSERT INTO pools VALUES(?,?,?,?,?,?,?,?,?,?)',(owner,pool,kind,unit,resource,on,as_of,capacity,1,source))
            db.execute('INSERT INTO pool_bases VALUES(?,?,?)',(owner,pool,source))
            self.event(db,owner,'bind_pool',{'pool':pool,'kind':kind,'resource':resource,'unit':unit,'day':on,'as_of':as_of,'capacity':capacity,'source':source})
        return pool
    def _pools(self,db,owner):
        return {r['id']:dict(r) for r in db.execute('SELECT * FROM pools WHERE owner=?',(owner,))}
    def _plans(self,db,owner):
        rows={}
        for r in db.execute('SELECT * FROM plans WHERE owner=?',(owner,)):
            x=dict(r);x['alloc']=json.loads(x['alloc']);x['forecast']=json.loads(x['forecast']) if x['forecast'] else None;rows[x['id']]=x
        return rows
    @staticmethod
    def held(plans,exclude=None):
        out={}
        for id,p in plans.items():
            if id!=exclude and p['status']=='ACTIVE':
                for k,v in p['alloc'].items():out[k]=out.get(k,0)+v
        return out
    def _offer(self,db,owner,token,plan,expected_rev,alloc,as_of,prior_unused):
        gen=self.auth(db,owner,token);ident(plan);day(as_of)
        require(type(expected_rev) is int and expected_rev>=0 and isinstance(alloc,dict) and 1<=len(alloc)<=32,'plan_or_allocation_invalid')
        plans=self._plans(db,owner);pools=self._pools(db,owner);old=plans.get(plan)
        require((old is None and expected_rev==0) or (old and old['status']=='ACTIVE' and old['rev']==expected_rev),'stale_or_closed_plan')
        require(type(prior_unused) is bool,'explicit_prior_unused_flag')
        if old:
            require(prior_unused is True,'prior_commitment_usage_requires_reconciliation')
            for k in old['alloc']:
                require(k in pools,'missing_prior_pool')
                require(pools[k]['kind']!='time' or pools[k]['day']>=as_of,'elapsed_commitment_needs_reconciliation')
        other=self.held(plans,plan);rows=[]
        for k in sorted(alloc):
            v=alloc[k];require(numeric(v)>0 and k in pools,'positive_known_pool_required');pool=pools[k]
            require(pool['as_of']==as_of and (pool['day'] is None or pool['day']>=as_of),'current_pool_basis_required')
            cap=pool['capacity'];remain=cap-other.get(k,0)-v
            rows.append({'pool':k,'kind':pool['kind'],'unit':pool['unit'],'day':pool['day'],'basis':pool['basis'],'capacity':cap,'other_held':other.get(k,0),'requested':v,'remaining':remain})
        body={'owner':owner,'plan':plan,'expected_rev':expected_rev,'alloc':alloc,'as_of':as_of,'generation':gen,'prior_unused':prior_unused,'rows':rows}
        return {**body,'status':'READY' if all(x['remaining']>=0 for x in rows) else 'INSUFFICIENT','offer_sha256':digest(body),'authority':'NONE','execution':False}
    def prepare(self,owner,token,plan,expected_rev,alloc,as_of,prior_unused=False):
        with self.tx() as db:return self._offer(db,owner,token,plan,expected_rev,alloc,as_of,prior_unused)
    def commit(self,owner,token,offer,confirmed):
        require(confirmed is True,'explicit_joint_allocation_confirmation_required')
        with self.tx(True) as db:
            fresh=self._offer(db,owner,token,offer['plan'],offer['expected_rev'],offer['alloc'],offer['as_of'],offer['prior_unused'])
            require(fresh==offer and fresh['status']=='READY','stale_or_insufficient_joint_offer')
            plan=offer['plan'];rev=offer['expected_rev']+1;allocation=offer['alloc']
            # Old plan allocation replaced atomically. No release occurs if any new resource fails.
            db.execute('INSERT INTO plans VALUES(?,?,?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET rev=excluded.rev,status=excluded.status,alloc=excluded.alloc,forecast=excluded.forecast',(owner,plan,rev,'ACTIVE',canon(allocation),canon(allocation)))
            self.event(db,owner,'commit' if rev==1 else 'revise',{'plan':plan,'rev':rev,'allocation':allocation,'offer_sha256':offer['offer_sha256'],'forecast':allocation})
            return {'status':'RESERVED_RESEARCH_ONLY','plan':plan,'rev':rev,'authority':'NONE','execution':False}
    def release(self,owner,token,plan,rev,*,confirmed,no_actual_use):
        require(confirmed is True and no_actual_use is True,'explicit_unused_commitment_release_required')
        with self.tx(True) as db:
            self.auth(db,owner,token);p=self._plans(db,owner).get(plan);require(p and p['status']=='ACTIVE' and p['rev']==rev,'stale_or_closed_plan')
            db.execute('UPDATE plans SET status=?,rev=? WHERE owner=? AND id=?',('RELEASED',rev+1,owner,plan));self.event(db,owner,'release',{'plan':plan,'rev':rev+1,'no_actual_use':True})
    def refresh(self,owner,token,pool,*,basis,as_of,capacity,source,confirmed,actual_basis):
        require(confirmed is True and actual_basis is True,'confirmed_actual_basis_only');day(as_of);numeric(capacity,negative=True);ident(source)
        with self.tx(True) as db:
            self.auth(db,owner,token);p=self._pools(db,owner).get(pool);require(p and p['basis']==basis and as_of>=p['as_of'],'stale_or_unknown_pool_basis')
            require(p['kind']=='cash' or 0<=capacity<=1440 and as_of<=p['day'],'invalid_time_capacity')
            require(not db.execute('SELECT 1 FROM pool_bases WHERE owner=? AND pool=? AND source=?',(owner,pool,source)).fetchone(),'old_balance_basis_cannot_be_replayed')
            db.execute('INSERT INTO pool_bases VALUES(?,?,?)',(owner,pool,source))
            db.execute('UPDATE pools SET capacity=?,as_of=?,basis=?,source=? WHERE owner=? AND id=?',(capacity,as_of,basis+1,source,owner,pool));self.event(db,owner,'refresh',{'pool':pool,'basis':basis+1,'as_of':as_of,'capacity':capacity,'source':source})
    def settle(self,owner,token,plan,rev,actual,*,as_of,confirmed,closed):
        require(confirmed is True and closed is True,'actual_closure_confirmation_required');day(as_of)
        with self.tx(True) as db:
            self.auth(db,owner,token);p=self._plans(db,owner).get(plan);pools=self._pools(db,owner)
            require(p and p['status']=='ACTIVE' and p['rev']==rev and set(actual)==set(p['alloc']),'stale_or_incomplete_actual_scope')
            for k,x in actual.items():
                num=numeric(x['amount']);ref=ident(x['ref']);pool=pools[k]
                require(pool['as_of']==as_of and (pool['day'] is None or pool['day']<=as_of),'actual_date_or_basis_invalid')
                require(pool['kind']=='cash' or num<=1440,'actual_time_outside_civil_day')
                require(not db.execute('SELECT 1 FROM actuals WHERE owner=? AND pool=? AND ref=?',(owner,k,ref)).fetchone(),'actual_economic_identity_already_consumed')
                db.execute('INSERT INTO actuals VALUES(?,?,?,?,?,?,?,?)',(owner,k,ref,plan,rev,1,num,pool['basis']))
                db.execute('UPDATE pools SET capacity=capacity-? WHERE owner=? AND id=?',(num,owner,k))
            db.execute('UPDATE plans SET status=?,rev=? WHERE owner=? AND id=?',('SETTLED',rev+1,owner,plan))
            diff={k:actual[k]['amount']-v for k,v in p['forecast'].items()}
            self.event(db,owner,'settle',{'plan':plan,'action_rev':rev,'forecast':p['forecast'],'actual':actual,'difference':diff,'completion_effect':'UNKNOWN'})
            return {'status':'DESCRIPTIVE_SYNTHETIC_ONLY','forecast':p['forecast'],'difference':diff,'completion':'UNKNOWN','training_allowed':False}
    def correct_actual(self,owner,token,pool,ref,*,actual_rev,new_amount,confirmed):
        require(confirmed is True,'explicit_actual_correction_required');numeric(new_amount);ident(ref)
        with self.tx(True) as db:
            self.auth(db,owner,token);a=db.execute('SELECT * FROM actuals WHERE owner=? AND pool=? AND ref=?',(owner,pool,ref)).fetchone();p=self._pools(db,owner).get(pool)
            require(a and p and a['rev']==actual_rev and p['basis']==a['basis'],'stale_or_new_basis_requires_reconciliation')
            require(p['kind']=='cash' or new_amount<=1440,'actual_time_outside_civil_day')
            db.execute('UPDATE pools SET capacity=capacity+?-? WHERE owner=? AND id=?',(a['amount'],new_amount,owner,pool))
            db.execute('UPDATE actuals SET rev=?,amount=? WHERE owner=? AND pool=? AND ref=?',(actual_rev+1,new_amount,owner,pool,ref))
            self.event(db,owner,'correct_actual',{'plan':a['plan'],'action_rev':a['plan_rev'],'pool':pool,'ref':ref,'prior':a['amount'],'corrected':new_amount,'observation_rev':actual_rev+1})
    def feedback(self,owner,token,plan):
        with self.tx() as db:
            self.auth(db,owner,token);p=self._plans(db,owner).get(plan);require(p and p['status']=='SETTLED','no_closed_actual')
            a={r['pool']:r['amount'] for r in db.execute('SELECT * FROM actuals WHERE owner=? AND plan=? AND plan_rev=?',(owner,plan,p['rev']-1))}
            require(set(a)==set(p['forecast']),'actual_scope_mismatch')
            return {'status':'DESCRIPTIVE_SYNTHETIC_ONLY','forecast':p['forecast'],'actual':a,'difference':{k:a[k]-v for k,v in p['forecast'].items()},'completion':'UNKNOWN','training_allowed':False}
    def view(self,owner,token):
        with self.tx() as db:
            gen=self.auth(db,owner,token);plans=self._plans(db,owner);held=self.held(plans);pools=self._pools(db,owner)
            return {'generation':gen,'pools':{k:{**p,'held':held.get(k,0),'remaining':p['capacity']-held.get(k,0),'overcommitted':held.get(k,0)>p['capacity']} for k,p in pools.items()},'plans':plans,'events':db.execute('SELECT count(*) FROM events WHERE owner=?',(owner,)).fetchone()[0],'authority':'NONE'}
