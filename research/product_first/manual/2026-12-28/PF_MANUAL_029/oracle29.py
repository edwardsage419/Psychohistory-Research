"""Separate finite enumeration of task removal/restoration and exact residual resource arithmetic.
Author-generated public fixtures, never an independent holdout.
"""
from itertools import product
from copy import deepcopy
from pathlib import Path
import json
from product23 import hashval
from goal25 import SCOPE
from reconcile29 import make_packet,transform,ACTION,F
IDS=['a','b','c'];EDGES=[('a','b'),('a','c'),('b','c')]
def scenario(flags):
    return dict(scope=SCOPE,as_of='2027-01-01',timezone_offset_minutes=480,currency='CNY',
                periods=[dict(id='p',start='2027-01-01',end='2027-02-01',kind='CURRENT_REPORTED',capacity=dict(cash_minor=1000,minutes=100),mandatory=dict(cash_minor=0,minutes=0))],
                goals=[dict(id='g',label='Goal',metric='count',unit='items',target=3,deadline='p')],
                tasks=[dict(id=k,label=k,cash_minor=(i+1)*10,minutes=(i+1)*2,earliest='p',latest='p',predecessors=[a for (a,b),flag in zip(EDGES,flags) if b==k and flag]) for i,k in enumerate(IDS)],
                paths=[dict(id='path',goal='g',tasks=IDS.copy(),expected_value=3)])
def version(s,n,lineage=None):
    b=dict(revision=n,scenario=s,chosen=['path'])
    if lineage is not None:b['reconciliation29']=lineage
    return dict(body=b,digest=hashval(b))
def report(mask,digest_tag):
    b=dict(id='r',revision=1,report=dict(goal='g',observed_at='2027-01-01T09:00:00+08:00',completed_tasks=[k for k,v in zip(IDS,mask) if v]))
    return dict(body=b,digest=hashval([b,digest_tag]))
def active(mask,tag):
    return {} if mask is None else {'r':report(mask,tag)}
PATCH=[dict(field=['periods','p','capacity','cash_minor'],value=1000),dict(field=['periods','p','capacity','minutes'],value=100),
       dict(field=['periods','p','mandatory','cash_minor'],value=7),dict(field=['periods','p','mandatory','minutes'],value=3)]
def expected(flags,mask):
    done=set() if mask is None else {k for k,v in zip(IDS,mask) if v};remain=[k for k in IDS if k not in done]
    deps={k:[a for (a,b),v in zip(EDGES,flags) if b==k and v and a not in done] for k in remain}
    return done,remain,deps,7+sum((i+1)*10 for i,k in enumerate(IDS) if k in remain),3+sum((i+1)*2 for i,k in enumerate(IDS) if k in remain)
def check(result,flags,mask):
    done,remain,deps,c,t=expected(flags,mask);s=result['scenario'];r=result['projection']
    return r['status']==F and set(x['id'] for x in s['tasks'])==set(remain) and all(x['predecessors']==deps[x['id']] for x in s['tasks']) and set(s['paths'][0]['tasks'])==set(remain) and set(x['task'] for x in result['lineage']['retired'])==done and r['usage'][0]['dimensions']['cash_minor']['required']==c and r['usage'][0]['dimensions']['minutes']['required']==t and result['lineage']['actual_ledger_delta'] is None
def main():
    masks=list(product([False,True],repeat=3));first=0;revisions=0;fails=[]
    for flags in masks:
        for m1 in masks:
            sc=scenario(flags);v=version(sc,1);a=active(m1,1);r=dict(versions=[v],reports=list(a.values()))
            p=make_packet('goal',r,a,1,'2027-01-01',['fixture'])['packet'];done=sorted(expected(flags,m1)[0]);z=transform(p,done,PATCH,ACTION)
            first+=1
            if not check(z,flags,m1):fails.append(dict(stage=1,flags=flags,mask=m1))
            v2=version(z['scenario'],2,z['lineage'])
            for m2 in masks+[None]:
                a2=active(m2,2);r2=dict(versions=[v,v2],reports=list(a2.values()));p2=make_packet('goal',r2,a2,2,'2027-01-01',['fixture'])['packet']
                zz=transform(p2,sorted(expected(flags,m2)[0]),PATCH,ACTION);revisions+=1
                if not check(zz,flags,m2):fails.append(dict(stage=2,flags=flags,mask1=m1,mask2=m2))
    res=dict(initial_graph_checks=first,revision_restore_checks=revisions,combined_checks=first+revisions,failures=fails)
    print(json.dumps(res));(Path(__file__).parent/'oracle29.json').write_text(json.dumps(res,indent=2));assert not fails
if __name__=='__main__':main()
