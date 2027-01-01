"""PF48 public synthetic NOT_ADMITTED 2027-01-01. Run beside PF46, PF47.
Optional PYTHONPATH=src python PF48.py native on CG13 b1cad245.
"""
from itertools import product
from collections import Counter
from PF47 import margin,policies
import sys
pair=((50,30,45),(50,90,0))
limit=margin(40,75,pair)
assert limit==30 and not policies(40,75,pair)
def replay(trace):
    history=[]; by={'A':[],'B':[]}; log=[]
    for key,d in trace:
        if len(by[key])>=3:
            predictions=[15,sorted(history[-3:])[1],sorted(by[key][-3:])[1],max(by[key][-3:])]
            log.append((tuple(predictions),d))
        by[key].append(d);history.append(d)
    return log

def experiment(mode):
    c=Counter()
    for flips in product((0,1),repeat=8):
        seq=[]
        for i,f in enumerate(flips):
            for k in ('BA' if f else 'AB'):
                slow={'stable':k=='B','swap':(k=='B')^(i>=5),'shared':i>=5}[mode]
                seq.append((k,45 if slow else 15))
        log=replay(seq)
        assert len(log)==10
        for j,(pred,d) in enumerate(log,6):
            prior=[v for k,v in seq[:j] if k==seq[j][0]][-3:]
            assert (pred[2]<=limit)==(sum(v<=limit for v in prior)>=2)
            assert (pred[3]<=limit)==all(v<=limit for v in prior)
            for method,p in enumerate(pred):
                c[method,'late']+=int(p<=limit<d)
                c[method,'miss']+=int(d<=limit<p)
    return [(c[i,'late'],c[i,'miss']) for i in range(4)]

questions=[
'今天还剩75分钟，等消息要45分钟，收到后还得准备40分钟，今天来得及吗？',
'今天还剩75分钟，等消息要30分钟，收到后还得准备45分钟，今天来得及吗？',
'今天还剩75分钟，等消息要30分钟，收到后还得准备46分钟，今天来得及吗？',
'今天还剩75分钟，等消息要45分钟，期间可以同时准备40分钟，今天来得及吗？',
'今天还剩75分钟，过去三次等消息分别用了15分钟、15分钟和45分钟，收到后还需45分钟，最晚能等多久？']
def native():
    from psychohistory.local_desk import Desk
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        d=Desk(Path(tmp)/'demo')
        for i,t in enumerate(questions+[x.replace('还剩','可用') for x in questions]):
            s=d.run(dict(op='open'))
            q=d.run(dict(op='ask',session=s['session'],revision=s['revision'],text=t))['trial']
            m=q['dimensions']['minutes']
            print(i,q['status'],m['capacity'],m['required'],m['remaining'])
            assert not q['write']
            assert q['status']=='UNKNOWN'
            assert m['capacity']==(None if i<5 else 75)
            assert m['required']==[160,150,151,160,135,85,75,76,85,60][i]
if __name__=='__main__':
    for mode in ['stable','swap','shared']:print(mode,experiment(mode))
    if 'native' in sys.argv:native()

def advice(cap,prep,wait=None,parallel=False):
    # Confirmed contiguous window, uninterrupted preparation. Passive wait only.
    if any(type(n)!=int or n<0 for n in (cap,prep)):raise ValueError
    if type(parallel)!=bool:raise ValueError
    if prep>cap:return '仅准备时间就已超出可用时间。'
    deadline=cap if parallel else cap-prep
    if wait is None:return f'消息最迟要在{deadline}分钟内到。实际到达时间未知。'
    if type(wait)!=int or wait<0:raise ValueError
    left=cap-(max(wait,prep) if parallel else wait+prep)
    if left<0:return f'还缺{-left}分钟。'
    return f'还剩{left}分钟。' if left else '刚好完成，没有余量。'

if __name__=='__main__':
    for args in [(75,40,45),(75,45,30),(75,46,30),(75,40,45,True),(75,45)]:
        print(advice(*args))
    for cap,prep,w,parallel in product(range(0,91,5),range(0,91,5),range(0,91,5),(True,False)):
        # Reference by enumerating possible starts, wait and prep must both finish.
        ok=any((parallel or start>=w) and start+prep<=cap and w<=cap for start in range(cap+1))
        assert ok==advice(cap,prep,w,parallel).startswith(('还剩','刚好'))

# Each mode 256 within-round orderings x 10 scored events after six warmups.
# Late approvals / missed waits in fixed, pooled median, class median, class max order:
# stable 1280/0 960/960 0/0 0/0; swap 1280/0 960/960 512/512 256/768;
# common slowdown 1536/0 512/0 1024/0 512/0. No universal estimator.
# CG13 Desk subset 10 UNKNOWN, no writes. Above assertions characterize bugs only.
# Future acceptance: both phrasings must return same five advice outcomes.
# Require source spans for capacity, explicit ordering and past observations.
# No implied overlap. If ambiguous give both bounds and ask only if outcome changes.
# 13718 structured feasibility checks passed. No parser integration or independent V.
