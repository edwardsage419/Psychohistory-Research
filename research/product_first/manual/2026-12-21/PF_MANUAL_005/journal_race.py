"""Independent SQLite connections race on same canonical cash and time pools."""
import tempfile,json,random,time
from pathlib import Path
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from journal_probe import setup,D,O
from shared_journal import Journal
def main():
    rng=random.Random(50521);rows=[]
    with tempfile.TemporaryDirectory() as d:
        for mode in ('oversubscribe','fit'):
            for i in range(12):
                path=Path(d)/f'{mode}{i}.sqlite';primary,t,c,m=setup(path)
                journals=[Journal(path),Journal(path)];amount,minutes=(8000,45) if mode=='oversubscribe' else (4000,25)
                offers=[j.prepare(O,t,f'p{k}',0,{c:amount,m:minutes},D) for k,j in enumerate(journals)]
                barrier=Barrier(2);delays=[rng.uniform(0,0.003) for _ in range(2)]
                def run(k):
                    barrier.wait();time.sleep(delays[k])
                    try:journals[k].commit(O,t,offers[k],True);return k,True
                    except ValueError:return k,False
                with ThreadPoolExecutor(max_workers=2) as pool:res=list(pool.map(run,(0,1)))
                winners=[k for k,ok in res if ok];losers=[k for k,ok in res if not ok]
                if len(winners)!=1:rows.append({'mode':mode,'run':i,'winner_count':len(winners),'pass':False});continue
                loser=losers[0];retry=journals[loser].prepare(O,t,f'p{loser}',0,{c:amount,m:minutes},D)
                if mode=='fit' and retry['status']=='READY':journals[loser].commit(O,t,retry,True)
                state=primary.view(O,t);actual=[state['pools'][x]['remaining'] for x in (c,m)]
                expected=[2000,15] if mode=='oversubscribe' else [2000,10]
                ok=actual==expected and retry['status']==('INSUFFICIENT' if mode=='oversubscribe' else 'READY')
                rows.append({'mode':mode,'run':i,'winner':winners[0],'retry':retry['status'],'remaining':actual,'pass':ok})
    print(json.dumps({'classification':'TWO_SQLITE_CONNECTIONS_RESEARCH_RACE','tests':len(rows),'passed':sum(x['pass'] for x in rows),'rows':rows},indent=2))
if __name__=='__main__':main()
