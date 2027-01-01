"""PF38, 2027-01-01. Original public synthetic research NOT_ADMITTED.
Run PYTHONPATH=check python PF38.py with PF37 c5e72ba9 and its dependencies.
One simulated user, two ordered future days, same CNY account balances across days.
Fixed identities, no transfer or day-specific receipts. Temporary history only.
"""
import re,json,sqlite3,tempfile
from itertools import product
from collections import Counter
from PF37 import funds,Plan,solve

def parse(t):
    m=re.fullmatch(r'A卡([0-9]+)元，B卡([0-9]+)元，A卡已付([0-9]+)元，该笔退款([0-9]+)元(未到账|已到账)，(周六|周日)印刷用([AB])卡([0-9]+)元，(周六|周日)装订用([AB])卡([0-9]+)元，各1小时，(印刷在先|顺序不限)',t)
    if not m:return None
    a,b,p,r,s,d,x,u,e,y,v,k=m.groups()
    return dict(source=[t],opening={'A':int(a)*100,'B':int(b)*100},
        events=[['paid','A',-int(p)*100,'settled',None],
        ['refund','A',int(r)*100,'pending' if s=='未到账' else 'settled','paid']],
        jobs={'印刷':[d,x,int(u)*100],'装订':[e,y,int(v)*100]},ordered=k=='印刷在先')

def edit(old,t):
    data=json.loads(json.dumps(old))
    m=re.fullmatch(r'(印刷|装订)(?:改用([AB])卡|改到(周六|周日)|改为([0-9]+)元)',t)
    if m:
        name,a,d,c=m.groups()
        j=data['jobs'][name]
        if a:j[1]=a
        if d:j[0]=d
        if c:j[2]=int(c)*100
    elif t in ('顺序不限','印刷在先'):data['ordered']=t=='印刷在先'
    else:return None
    data['source'].append(t)
    return data

def evaluate(d):
    if not d:return 'UNKNOWN',{}
    cash=funds(d['opening'],d['events'],dict(A=0,B=0))
    if cash is None:return 'UNKNOWN',{}
    windows=[];jobs=[]
    for day in ('周六','周日'):
        # Partition shared balance into exact dated needs, never copy daily funds.
        needs={'A':0,'B':0}
        for name,(when,account,cost) in d['jobs'].items():
            if day!=when:continue
            cash[account]-=cost
            needs[account]+=cost
            jobs.append(dict(name=name,days=[day],account=account,cash=cost,minutes=60,
                after=['印刷'] if d['ordered'] and name=='装订' else []))
        windows.append(dict(day=day,start=540,end=660,funds=needs))
    if min(cash.values())<0:return 'SHORT',cash
    return solve(Plan(currency='CNY',windows=windows,jobs=jobs))['status'],cash

def save(db,review,current,consent):
    if consent is not True or review!=current:return False
    version,body=current
    if evaluate(json.loads(body))[0]!='SCHEDULED':return False
    with db:
        db.execute('begin immediate')
        if db.execute('select count(*) from log').fetchone()[0]!=version:return False
        obj=json.loads(body)
        history=obj['source']
        if version:
            prior=json.loads(db.execute('select body from log where v=?',(version,)).fetchone()[0])
            if history[:len(prior['source'])]!=prior['source']:return False
        replay=parse(history[0])
        for change in history[1:]:
            if not replay:return False
            replay=edit(replay,change)
        if replay!=obj:return False
        db.execute('insert into log values (?,?)',(version+1,body))
    return True

if __name__=='__main__':
    def sentence(s,x,y,d,e,k):
        return f'A卡500元，B卡200元，A卡已付240元，该笔退款60元{s}，{d}印刷用{x}卡120元，{e}装订用{y}卡150元，各1小时，{k}'
    counts=Counter()
    for s,x,y,d,e,k in product(('未到账','已到账'),'AB','AB','六日','六日',('印刷在先','顺序不限')):
        data=parse(sentence(s,x,y,'周'+d,'周'+e,k))
        got,net=evaluate(data)
        # Direct independent inequalities for these fixed amounts.
        shortage=x==y and (x=='B' or s=='未到账')
        backwards=d=='日' and e=='六' and k=='印刷在先'
        expected='SHORT' if shortage else 'INFEASIBLE' if backwards else 'SCHEDULED'
        assert got==expected
        counts[got]+=1
    print(counts)
    original=parse(sentence('未到账','A','A','周六','周日','印刷在先'))
    assert evaluate(original)==('SHORT',{'A':-1000,'B':20000})
    ok=edit(original,'装订改用B卡')
    assert evaluate(ok)==('SCHEDULED',{'A':14000,'B':5000})
    assert evaluate(edit(ok,'装订改为201元'))[0]=='SHORT'
    conflict=edit(edit(ok,'印刷改到周日'),'装订改到周六')
    assert evaluate(conflict)[0]=='INFEASIBLE'
    revised=edit(conflict,'顺序不限')
    assert evaluate(revised)[0]=='SCHEDULED'
    assert edit(ok,'它改用A卡') is None
    assert original['events']==revised['events']
    with tempfile.TemporaryDirectory() as tmp:
        path=tmp+'/test.db'
        db=sqlite3.connect(path)
        db.execute('create table log(v integer primary key,body text)')
        first=(0,json.dumps(ok))
        second=(1,json.dumps(revised))
        assert not save(db,first,first,False)
        assert not save(db,first,(0,second[1]),True)
        assert save(db,first,first,True)
        assert not save(db,first,first,True)
        blocked=(1,json.dumps(conflict))
        assert not save(db,blocked,blocked,True)
        fake=(1,json.dumps(dict(revised,opening={'A':99999,'B':99999})))
        assert not save(db,fake,fake,True)
        assert save(db,second,second,True)
        db.close()
        db=sqlite3.connect(path)
        assert [json.loads(x[0]) for x in db.execute('select body from log order by v')]==[ok,revised]
        db.close()
    print('revision and reopen passed')
# 64 synthetic cases: 35 scheduled, 24 short, 5 precedence conflicts.
# Controlled templates only. Consent simulated; no real ledger authentication.
