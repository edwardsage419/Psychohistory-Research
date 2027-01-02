"""PF65 synthetic public research 2027-01-02 NOT_ADMITTED.
Run PYTHONPATH=src python PF65.py at CG13 b1cad245 beside PF50..64.
One trusted host, in-memory. No model training or disk records.
"""
from PF64 import Record,model,encode,deepcopy
from PF63 import decide,options
from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    owner:str
    context:str
    series:str

class Memory:
    def __init__(self):
        self.items={}
    def update(self,scope,case,record,revision,allow=False):
        if allow is not True or not isinstance(scope,Scope) or not all(
            isinstance(x,str) and x.strip() for x in (scope.owner,scope.context,scope.series,case)):
            return 'DENIED'
        key=(scope,case)
        old=self.items.get(key,(0,None))
        if type(revision)!=int or old[0]!=revision:return 'STALE'
        if record is None:
            self.items[key]=(revision+1,None)
            return 'REVOKED'
        if old[1] is None and revision:return 'CLOSED'
        r=Record.replay(record.dump())
        if old[1] is not None:
            if r.pin!=old[1].pin or r.events[:len(old[1].events)]!=old[1].events:return 'CONFLICT'
            if len(r.events)==len(old[1].events):return 'DUPLICATE'
        self.items[key]=(revision+1,r)
        return 'UPDATED'

    def samples(self,scope,current,record,action,allow):
        # Stable action ID plus exact preconditions, outcome, quoted cost and duration.
        if allow is not True:return []
        values=[]
        for (domain,case),(version,r) in self.items.items():
            if domain!=scope or case==current or r is None:continue
            if r.s.cards.get(action)!=record.s.cards[action]:continue
            active=set(model(r.s)['trace'].values())
            for e,v in r.s.rows:
                if e.event_id in active and '/actual/' in e.source and v[0]==action:
                    values.append((case,version,v[1],v[2],bool(v[3])))
        return values

def assess(s):
    status,info=decide(s,[(1,1,'flex')],1,1)
    (money,time),_,rows=options(s,'flex')
    info['feasible_paths']=[row for row in rows if row[1]<=money and row[2]<=time]
    return status,info

def advise(memory,scope,current,r,action,allow=False):
    # One action at a time. Replay paired costs and times, never mix episodes.
    base=assess(r.s)
    if action in model(r.s)['attempted']:return base,[]
    trials=[]
    for case,version,cost,minutes,success in memory.samples(scope,current,r,action,allow):
        trial=deepcopy(r.s)
        pre,out,_,_=trial.cards[action]
        if success:trial.cards[action]=pre,out,cost,minutes
        else:del trial.cards[action]
        trials.append((case,version,assess(trial)))
    return base,trials

def report(memory,scope,current,r,action,allow=False):
    base,trials=advise(memory,scope,current,r,action,allow)
    paths=lambda result:{p for p,y,t in result[1]['feasible_paths']}
    common=paths(base)
    for _,_,result in trials:common &= paths(result)
    return base[0],len(trials),sorted(common) if trials else None

def history(text,name,cash,minutes,ok=True):
    r=Record(text)
    status='已完成' if ok else '没成功'
    assert r.record(f'{name}{status}，实际花了{cash}元，用了{minutes}分钟',0,True)=='RECORDED'
    return r

if __name__=='__main__':
    from PF58 import trip
    scope=Scope('demo','weekday','ticket-v1')
    m=Memory(); action=('local','现场排队')
    now=Record(trip); frozen=now.dump()
    show=lambda:report(m,scope,'now',now,action,True)
    a=history(trip,'现场排队',30,40)
    assert m.update(scope,'a',a,0)=='DENIED'
    assert m.update(scope,'a',a,0,True)=='UPDATED'
    assert m.update(scope,'a',a,1,True)=='DUPLICATE'
    assert show()==('READY',1,[('网上预约',)])
    print('overtime',show())
    for different in [Scope('other','weekday','ticket-v1'),Scope('demo','weekend','ticket-v1'),Scope('demo','weekday','ticket-v2')]:
        assert report(m,different,'now',now,action,True)[1]==0
    assert report(m,scope,'now',now,action)[1]==0
    assert report(m,scope,'a',now,action,True)[1]==0
    assert report(m,scope,'now',Record(trip.replace('30元','31元')),action,True)[1]==0
    assert a.record('更正：现场排队已完成，实际花了30元，用了25分钟',1,True)=='RECORDED'
    assert m.update(scope,'a',a,0,True)=='STALE'
    assert m.update(scope,'a',a,1,True)=='UPDATED'
    assert show()==('READY',1,[('现场排队',),('网上预约',)])
    print('corrected',show())
    assert m.update(scope,'a',None,2,True)=='REVOKED'
    assert m.update(scope,'a',a,3,True)=='CLOSED'
    assert show()==('READY',0,None) and frozen==now.dump()
    print('revoked',show())
    # A strictly worse but feasible route remains feasible.
    costly=history(trip,'现场排队',60,25)
    assert m.update(scope,'b',costly,0,True)=='UPDATED'
    assert len(show()[2])==2
    assert len(advise(m,scope,'now',now,action,True)[1][0][2][1]['common'])==1
    failed=history(trip,'现场排队',0,10,False)
    assert m.update(scope,'c',failed,0,True)=='UPDATED'
    assert show()==('READY',2,[('网上预约',)]) and frozen==now.dump()
    # Validate replayed eligibility on two input adapters in two domains.
    # Exhaustive fixed scenario grid, no population or prediction metrics.
    backup='我想核验备份，预算0元，有40分钟'
    b=Record(backup)
    assert b.record('确认有备用存储设备',0,True)=='RECORDED'
    pin=b.dump()
    count=0
    for y in [0,30,60,61]:
        for t in [5,10,20,25,30,31]:
            for text,name,key,target,domain in [
                (trip,'现场排队',action,now,scope),
                (backup,'复制',('PF52/1','复制'),b,Scope('demo','desk','backup-v1'))]:
                if text==trip:past=history(text,name,y,t)
                if text==backup:
                    past=Record(text)
                    assert past.record('确认有备用存储设备',0,True)=='RECORDED'
                    assert past.record(f'复制已完成，实际花了{y}元，用了{t}分钟',1,True)=='RECORDED'
                test=Memory()
                assert test.update(domain,'prior',past,0,True)=='UPDATED'
                _,_,common=report(test,domain,'current',target,key,True)
                if text==trip:
                    assert (('现场排队',) in common)==(y<=60 and t<=30)
                    assert ('网上预约',) in common
                else:
                    assert bool(common)==(y==0 and t+10+10<=40)
                count+=1
    assert now.dump()==frozen and b.dump()==pin
    print('two-domain checks',count)

"""
PF65 2027-01-02 main 5c72340f1，PF64 e7fdabcd2，CG13 #81，E def4e9bbd。
M 4018c39dd T 8d65c61cc D 5ec3f5721 V 1dfa8d18d。本轮采用T32的因果边界。
仅在模拟主机确认过去记录、授权及同情境的前提下，用已观察成本和用时替换一个
行动做逐条敏感性试算。失败情景只问该路径不可用时有哪些替代，不预测重试成败。
保留基准与当前账本，所有情景均可行的路径只按资源检查，排序另算。
两种输入路径、两个合成问题、48组费用用时变体。不验证真实预测或用户偏好。
限制：可信主机保证历史在先、身份和情境正确；未实现可信时钟、授权服务、持久化、
全局撤回和多行动联合经验。撤回仅清除此内存索引内容并保留版本标记。
"""
