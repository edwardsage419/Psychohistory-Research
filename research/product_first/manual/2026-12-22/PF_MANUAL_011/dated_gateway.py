"""PF11 research source-bound dated portfolio review.
SQLite stores explicit synthetic basis snapshots only, not user consent or actual ledger.
The gateway never calls create/revise/revoke or an execution operation.
"""
import sqlite3,secrets,hmac,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from contextlib import contextmanager
from copy import deepcopy
from dated_accounts import compile_problem,solve,clock,digest,Unknown
from readback import Gateway,req,no,norm,hashval,Refused
from canonical_plan import Blocked

class BasisStore:
    def __init__(self,path):
        self.path=str(path)
        with self.tx(True) as db:
            db.executescript('CREATE TABLE IF NOT EXISTS basis(owner TEXT PRIMARY KEY, token_hash TEXT NOT NULL, rev INTEGER NOT NULL, active INTEGER NOT NULL, head TEXT NOT NULL); CREATE TABLE IF NOT EXISTS history(owner TEXT NOT NULL,rev INTEGER NOT NULL,body TEXT NOT NULL,prev TEXT NOT NULL,head TEXT NOT NULL,PRIMARY KEY(owner,rev));')
    @contextmanager
    def tx(self,write=False):
        db=sqlite3.connect(self.path,isolation_level=None,timeout=10);db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN');yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()
    @staticmethod
    def _snapshot(db,owner,token):
        row=db.execute('SELECT * FROM basis WHERE owner=?',(owner,)).fetchone()
        if row is None or row['active']!=1 or not isinstance(token,str) or not hmac.compare_digest(row['token_hash'],digest(token)):raise PermissionError('basis_authorization_required')
        prev='GENESIS';last=None
        for x in db.execute('SELECT * FROM history WHERE owner=? ORDER BY rev',(owner,)):
            body=json.loads(x['body'])
            req(x['rev']==(1 if last is None else last['rev']+1) and x['prev']==prev and x['head']==digest([owner,x['rev'],prev,body]),'basis_history_integrity')
            prev=x['head'];last={'rev':x['rev'],'head':prev,'problem':body}
        req(last is not None and last['rev']==row['rev'] and last['head']==row['head'],'basis_head_integrity')
        return last
    def create(self,owner,p,confirmed):
        req(confirmed is True and isinstance(owner,str) and bool(owner.strip()),'explicit_synthetic_basis_consent')
        compile_problem(p);p=norm(p);token=secrets.token_urlsafe(32);head=digest([owner,1,'GENESIS',p])
        with self.tx(True) as db:
            db.execute('INSERT INTO basis VALUES(?,?,1,1,?)',(owner,digest(token),head))
            db.execute('INSERT INTO history VALUES(?,?,?,?,?)',(owner,1,json.dumps(p,ensure_ascii=False),'GENESIS',head))
        return token
    def view(self,owner,token):
        with self.tx() as db:return self._snapshot(db,owner,token)
    def revise(self,owner,token,expected,p,confirmed):
        req(confirmed is True and type(expected)is int,'explicit_synthetic_revision')
        compile_problem(p);p=norm(p)
        with self.tx(True) as db:
            old=self._snapshot(db,owner,token);req(old['rev']==expected,'stale_basis_revision')
            prior=old['problem'];req(set(prior['accounts'])==set(p['accounts']),'account_identity_change_requires_reconciliation')
            used={a['basis'] for x in db.execute('SELECT body FROM history WHERE owner=?',(owner,)) for a in json.loads(x['body'])['accounts'].values()}
            cutoff_changed=clock(prior['as_of'])!=clock(p['as_of'])
            for a,q in p['accounts'].items():
                past=prior['accounts'][a]
                need_fresh=cutoff_changed or q['opening']!=past['opening'] or q['currency']!=past['currency']
                req(not need_fresh or q['basis']!=past['basis'],'opening_change_requires_fresh_basis')
                req(q['basis']==past['basis'] or q['basis'] not in used,'historic_basis_reuse_blocked')
            rev=expected+1;head=digest([owner,rev,old['head'],p])
            db.execute('INSERT INTO history VALUES(?,?,?,?,?)',(owner,rev,json.dumps(p,ensure_ascii=False),old['head'],head))
            db.execute('UPDATE basis SET rev=?,head=? WHERE owner=?',(rev,head,owner))
        return rev
    def revoke(self,owner,token,expected,confirmed):
        req(confirmed is True and type(expected)is int,'explicit_synthetic_revoke')
        with self.tx(True) as db:
            old=self._snapshot(db,owner,token);req(old['rev']==expected,'stale_basis_revision')
            db.execute('UPDATE basis SET active=0 WHERE owner=?',(owner,))
    def history(self,owner,token):
        with self.tx() as db:
            self._snapshot(db,owner,token)
            return [dict(rev=x['rev'],head=x['head'],problem=json.loads(x['body'])) for x in db.execute('SELECT * FROM history WHERE owner=? ORDER BY rev',(owner,))]

def civil_window(s,p,now):
    """Fixed offset civil period only. No DST/locale inference.
    As-of must match host's current minute (research design, not real bank freshness proof).
    """
    begin=datetime.fromisoformat(p['as_of']);end=datetime.fromisoformat(p['through'])
    req(begin.tzinfo is not None and end.utcoffset()==begin.utcoffset(),'fixed_offset_window_required')
    req(clock(p['as_of'])==now.astimezone(timezone.utc).replace(second=0,microsecond=0),'basis_cutoff_not_current_minute')
    day=begin.replace(hour=0,minute=0,second=0,microsecond=0)
    period=s['frame']['period']
    if period=='本周':
        lo=day-timedelta(days=day.weekday());hi=lo+timedelta(days=7)
    elif period=='本月':
        lo=day.replace(day=1);hi=(lo.replace(day=28)+timedelta(days=4)).replace(day=1)
    elif period=='今天':lo=day;hi=day+timedelta(days=1)
    else:raise Refused('unsupported_current_civil_period')
    req(lo<=begin<end<=hi,'dated_horizon_outside_source_period')
    return {'period':period,'timezone_offset':str(begin.utcoffset()),'period_start':lo.isoformat(),'period_end_exclusive':hi.isoformat()}

class DatedGateway(Gateway):
    def _dated(self,s,store,owner,token,mapping):
        f=s['frame'];req(f['kind']=='AGGREGATE' and not any(x['gap'] for x in f['resources'].values()),'aggregate_trial_not_feasible')
        req(set(mapping)=={'tasks','pending','period','account_scope','calendar','scope','scenario','evidence'},'dated_mapping_fields')
        req(mapping['scope']=='NEW_TASKS_EXPLICIT_DATED_BASIS' and mapping['period']==f['period'] and type(mapping['scenario'])is bool and isinstance(mapping['evidence'],str) and bool(mapping['evidence'].strip()),'dated_mapping_scope')
        v=store.view(owner,token);p=v['problem'];w=civil_window(s,p,self.hub._clock())
        req(mapping['calendar']==p['calendar'] and isinstance(mapping['account_scope'],list) and sorted(mapping['account_scope'])==sorted(p['accounts']) and len(mapping['account_scope'])==len(p['accounts']),'account_calendar_scope_mismatch')
        mp=mapping['tasks'];req(isinstance(mp,dict) and set(mp)==set(f['tasks']) and len(set(mp.values()))==len(mp) and set(mp.values())==set(p['tasks']),'canonical_task_mapping_required')
        for label,ref in mp.items():
            q=p['tasks'][ref];req(q['scope']=='NEW_UNCOMMITTED_TASK' and q['minor']==f['tasks'][label]['0']['amount'] and q['minutes']==f['tasks'][label]['1']['amount'],'mapped_task_quantity_or_scope')
        req(sorted([mp[a],mp[b]] for a,b in f['dependencies'])==sorted(p['dependencies']),'mapped_dependency_mismatch')
        # Explicit bijection of every pending receipt in source to a basis external receipt.
        # Proposed internal transfers are a separate visible conditional premise.
        receipts={r['id']:r for r in p['receipts']};pending=mapping['pending']
        req(isinstance(pending,list) and len(pending)==len(f['pending'])==len(receipts) and len(set(pending))==len(pending) and set(pending)==set(receipts),'pending_receipt_mapping_required')
        for x,k in zip(f['pending'],pending,strict=True):req(x['amount']==receipts[k]['minor'],'pending_receipt_amount_mismatch')
        result=solve(p,False)
        conditional=solve(p,True) if mapping['scenario'] else None
        req(store.view(owner,token)==v,'basis_changed_during_solve')
        return norm({'basis_rev':v['rev'],'basis_head':v['head'],'problem':p,'civil_window':w,
                'base':result,'conditional':conditional,'qualification':'EXPLICIT_SYNTHETIC_DATED_PREMISES_NOT_ACTUAL_FUNDS'})
    def dated_review(self,b,trial,readback_sha256,store,owner,token,mapping):
        try:
            with self.lock,self.hub._lock:
                x=self._item(trial,'trial',b,readback_sha256);s=x['snapshot'];m=norm(mapping);a=self._dated(s,store,owner,token,m)
                e=dict(trial=trial,owner=owner,store=store,mapping=deepcopy(m),preview=deepcopy(a))
                nonce=self._put('dated',s,e)
                return no('DATED_REVIEW_REQUIRED',challenge=nonce,readback_sha256=hashval(s),
                          dated_sha256=hashval({'mapping':m,'preview':a}),mapping=m,preview=a,action='仅查看日期与账户条件试算')
        except (Unknown,Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError,sqlite3.Error) as e:return no('UNKNOWN',reason=str(e))
    def dated_accept(self,b,challenge,readback_sha256,dated_sha256,action,store,owner,token):
        try:
            with self.lock,self.hub._lock:
                x=self._item(challenge,'dated',b,readback_sha256);e=x['extra'];self._item(e['trial'],'trial',b,readback_sha256)
                req(action=='仅查看日期与账户条件试算' and owner==e['owner'] and store is e['store'],'explicit_dated_scope_required')
                req(dated_sha256==hashval({'mapping':e['mapping'],'preview':e['preview']}),'dated_digest_mismatch')
                a=self._dated(x['snapshot'],store,owner,token,e['mapping']);req(a==e['preview'],'dated_basis_or_result_changed')
                del self.items[challenge]
                return no('DATED_READ_ONLY_COMPARISON',preview=a,qualification='DATED_PREMISE_TRIAL_NO_REAL_CASH_OR_CALENDAR_AUTHORITY')
        except (Unknown,Refused,Blocked,ValueError,PermissionError,KeyError,TypeError,IndexError,sqlite3.Error) as e:return no('UNKNOWN',reason=str(e))
