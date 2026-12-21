"""Concurrency with separate SQLite connections and hard exit rollback."""
from atomic_portfolio import *
from portfolio_probe import fixture
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from multiprocessing import get_context
import os,time

def race(fn1,fn2):
    barrier=Barrier(2)
    def go(fn):
        barrier.wait(timeout=10)
        try:return {'ok':True,'result':fn()}
        except (Blocked,PermissionError) as e:return {'ok':False,'reason':str(e)}
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1=pool.submit(go,fn1);f2=pool.submit(go,fn2)
        return [f1.result(timeout=20),f2.result(timeout=20)]

def child_crash(path,tok,offer,point):
    class CrashPortfolio(Portfolio):
        def persist(self,db,owner,s,gen,head,event,*,active=True,_fault=None):
            if point=='after_state':
                db.execute('UPDATE owner SET state=?, generation=? WHERE owner=?',(canon(s),gen+1,owner))
            else:super().persist(db,owner,s,gen,head,event,active=active)
            os._exit(43)
    CrashPortfolio(path).commit('ownerA',tok,offer,True)

def main():
    cases=[];t0=time.perf_counter();owner='ownerA'
    with TemporaryDirectory() as td:
        for kind in ('shared_task','cash_competition','time_competition','edit_vs_commit','revoke_vs_commit','same_offer'):
            for i in range(12):
                path=Path(td)/f'{kind}{i}.sqlite'
                p,tok=fixture(path,opening=60 if kind=='cash_competition' else 150)
                if kind=='time_competition':
                    # Both distinct one-slot tasks need the exact same single available slot.
                    for ref,cost in (('distinct',15),('other',10)):
                        g=p.view(owner,tok)['generation']
                        p.edit(owner,tok,g,'define',dict(ref=ref,expected_rev=1,account='cashA',calendar='calA',modes=[dict(id='only',release=0,deadline=1,duration=1,cost=cost)],predecessors=[],evidence='fictional fixed window'),True)
                    for pid,ref,local in (('distinctplan','distinct','extra'),('otherplan','other','other')):
                        g=p.view(owner,tok)['generation'];p.edit(owner,tok,g,'plan',dict(pid=pid,expected_rev=1,options={local:ref},evidence='fictional reconfirm'),True)
                g=p.view(owner,tok)['generation']
                if kind=='shared_task':
                    a=p.preview(owner,tok,'a',0,{'learning':1});b=p.preview(owner,tok,'b',0,{'careerplan':1})
                elif kind=='cash_competition':
                    # Independent task holds 15 and 55 compete for cash 60.
                    a=p.preview(owner,tok,'a',0,{'learning':1});b=p.preview(owner,tok,'b',0,{'distinctplan':1})
                elif kind=='time_competition':
                    a=p.preview(owner,tok,'a',0,{'distinctplan':2});b=p.preview(owner,tok,'b',0,{'otherplan':2})
                else:
                    a=p.preview(owner,tok,'a',0,{'learning':1});b=a
                assert a['status']==b['status']=='READY'
                p2=Portfolio(path)
                fn1=lambda:p.commit(owner,tok,a,True)
                if kind=='edit_vs_commit':
                    fn2=lambda:p2.edit(owner,tok,g,'define',dict(ref='shared',expected_rev=1,account='cashA',calendar='calA',modes=[dict(id='changed',release=0,deadline=6,duration=2,cost=32)],predecessors=[],evidence='fictional changed'),True)
                elif kind=='revoke_vs_commit':
                    fn2=lambda:p2.revoke(owner,tok,g,True)
                else:fn2=lambda:p2.commit(owner,tok,b,True)
                rr=race(fn1,fn2);ok=sum(z['ok'] for z in rr)==1
                if kind=='revoke_vs_commit' and rr[1]['ok']:
                    try:p.view(owner,tok);ok=False
                    except PermissionError:pass
                else:
                    v=p.view(owner,tok);ok=ok and v['generation']==g+1 and v['amounts']['cash_remaining']>=0 and min(v['amounts']['time_remaining'])>=0
                    if kind in ('shared_task','cash_competition','time_competition'):
                        loser=b if rr[0]['ok'] else a
                        src=loser['body'];fresh=p.preview(owner,tok,src['bundle'],0,src['selected'])
                        expected='UNKNOWN' if kind=='shared_task' else 'INFEASIBLE'
                        ok=ok and fresh['status']==expected
                    if kind=='edit_vs_commit' and rr[1]['ok']:
                        ok=ok and p.preview(owner,tok,'a',0,{'learning':1})['status']=='UNKNOWN'
                    ok=ok and len(p.events(owner,tok))==v['generation']+1
                cases.append({'kind':kind,'trial':i,'passed':ok,'winner':0 if rr[0]['ok'] else 1,'loser_reason':next((z.get('reason') for z in rr if not z['ok']),None)})
        for point in ('after_state','after_audit'):
            for i in range(4):
                path=Path(td)/f'crash_{point}{i}.sqlite';p,tok=fixture(path);before=p.view(owner,tok)
                offer=p.preview(owner,tok,'crash',0,{'learning':1})
                proc=get_context('fork').Process(target=child_crash,args=(path,tok,offer,point));proc.start();proc.join(15)
                if proc.is_alive():proc.terminate();proc.join()
                reopen=Portfolio(path);same=reopen.view(owner,tok)==before and len(reopen.events(owner,tok))==1
                ok=proc.exitcode==43 and same
                if ok:
                    reopen.commit(owner,tok,offer,True);ok=reopen.view(owner,tok)['amounts']['cash_held']==55
                cases.append({'kind':'abrupt_exit_'+point,'trial':i,'passed':ok,'exitcode':proc.exitcode})
    by={}
    for row in cases:
        z=by.setdefault(row['kind'],{'passed':0,'count':0});z['passed']+=row['passed'];z['count']+=1
    print(json.dumps({'classification':'ACTUAL_SQLITE_CONCURRENT_CONNECTIONS_AND_PROCESS_EXIT_SYNTHETIC','passed':sum(x['passed'] for x in cases),'count':len(cases),'groups':by,'elapsed_seconds':round(time.perf_counter()-t0,3),'rows':cases},indent=2))
    assert all(x['passed'] for x in cases)
if __name__=='__main__':main()
