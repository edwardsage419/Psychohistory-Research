"""PF61 2027-01-01 public synthetic research NOT_ADMITTED.
PYTHONPATH=src python PF61.py beside PF50..60 at CG13 b1cad245.
Static trial only. No generated premise may enter the target graph.
"""
from itertools import permutations,combinations
from PF60 import base,media,chain,access,trip,parse,mappings,structural,reference

def patterns(text):
    # Connected action fragments. Keep shared inputs and outputs but leave
    # external conditions, goals, names and amounts for target validation.
    goals,known,cap,c,_=parse(text)
    result={}
    for size in range(2,len(c)+1):
        for order in permutations(c,size):
            facts=set().union(*(c[k][0]|c[k][1] for k in order))
            vectors=[tuple(int(x in c[k][0])+2*int(x in c[k][1]) for k in order) for x in facts]
            links=tuple(sorted(v for v in vectors if sum(map(bool,v))>=2))
            seen={0}
            for _ in order:
                for v in links:
                    if any(v[i] for i in seen):seen.update(i for i in range(size) if v[i])
            if len(seen)==size:result.setdefault(links,[]).append(order)
    return result

def match(src,dst):
    a,b=patterns(src),patterns(dst)
    keys=a.keys()&b.keys()
    best=max(map(lambda k:len(k[0]),keys),default=0)
    return {tuple(sorted(zip(p,q))) for k in keys if len(k[0])==best for p in a[k] for q in b[k]}

def replay(target,seq):
    goals,have,left,c,_=parse(target)
    for k in seq:
        pre,out,y,m=c[k]
        if not pre<=have:return 'NEEDS',pre-have
        have.update(out);left[0]-=y;left[1]-=m
    if goals-have:return 'RESIDUAL',goals-have
    if min(left)<0:return 'LIMIT',tuple(max(0,-v) for v in left)
    return 'READY',tuple(left)

def solve(src,dst):
    goals,known,limits,c,_=parse(dst)
    links=match(src,dst)
    hints=set()
    for pair in links:
        mapping=dict(pair)
        for order in structural(src):
            hint=tuple(mapping[k] for k in order if k in mapping)
            if len(hint)>=2:hints.add(hint)
    # Hints order candidates only. Always explore paths outside matched fragment.
    paths={}
    for n in range(len(c)+1):
        def favored(seq):
            return any(tuple(k for k in seq if k in h)==h for h in hints)
        for seq in sorted(permutations(c,n),key=lambda p:not favored(p)):
            if any(plan<=set(seq) for plan in paths):continue
            if replay(dst,seq)[0]=='READY':paths[frozenset(seq)]=seq
    assert set(paths)==reference(c,goals,(known,set(),limits,{}))
    return hints,paths

if __name__=='__main__':
    expanded=media.replace('播客和字幕','播客和字幕和封面').replace('90元','100元').replace('80分钟','90分钟')+'，绘图花10元用10分钟得到封面'
    gated=media.replace('录音花','有了许可才能录音花')
    alternate=gated+'，下载花20元用30分钟得到音轨'
    for t in [expanded,gated,gated+'，我已有许可',alternate,media.replace('90元','89元'),chain]:
        assert bool(mappings(base,t))==(t==media.replace('90元','89元'))
        hints,paths=solve(base,t)
        print(hints,paths)
    assert replay(expanded,('录音','剪辑','转写'))==('RESIDUAL',{'封面'})
    assert replay(gated,('录音','剪辑','转写'))==('NEEDS',{'许可'})
    assert not solve(base,gated)[1]
    assert len(solve(base,gated+'，我已有许可')[1])==1
    assert set(solve(base,alternate)[1])=={frozenset(['下载','剪辑','转写'])}
    assert replay(media.replace('90元','89元'),('录音','剪辑','转写'))==('LIMIT',(1,0))
    assert not match(base,access)

def first_probe(text,hints,order):
    # Count full candidate validations, excluding pattern construction.
    count=0
    for n in range(len(order)+1):
        def preferred(p):
            return any(tuple(k for k in p if k in h)==h for h in hints)
        for seq in sorted(permutations(order,n),key=lambda p:not preferred(p)):
            count+=1
            if replay(text,seq)[0]=='READY':return count
    return count

if __name__=='__main__':
    # New direct path shares no action with the source. Prioritizing a
    # misleading two-step hint can delay the valid two-step alternative.
    trap='我想拿到成品和封套，预算50元，可用50分钟，有了许可才能录音花5元用5分钟得到音轨，有了音轨才能混音花5元用5分钟得到成品，采购花10元用10分钟得到封套，制作花10元用10分钟得到成品'
    for src,t in [(base,expanded),(base,alternate),(base,trap)]:
        hints,plans=solve(src,t)
        delta=[first_probe(t,set(),order)-first_probe(t,hints,order) for order in permutations(parse(t)[3])]
        print('earlier/equal/later, net fewer probes',sum(d>0 for d in delta),delta.count(0),sum(d<0 for d in delta),sum(delta))
        # Reject fragments requiring unreachable facts, not valid plans.
        _,known,_,cards,_=parse(t)
        for _ in cards:
            for req,out,_,_ in cards.values():
                if req<=known:known.update(out)
        filtered={h for h in hints if all(cards[k][0]<=known for k in h)}
        safe=[first_probe(t,set(),o)-first_probe(t,filtered,o) for o in permutations(cards)]
        print('filtered',sum(d>0 for d in safe),safe.count(0),sum(d<0 for d in safe),sum(safe))
        if t==trap:assert plans and not filtered and not any(safe)

"""
2027-01-01 main 5c72340f1，接续 PF60 53c46cc60，五轨与E未变。
抽取连通动作片段，按共享前置和结果对齐。外部条件、剩余目标及成本均由目标侧复核。
三组人工构造图各24个输入排列。第三组最初两条路径结构均可匹配，未形成反例。
改为两个独立行动后出现误导，16个排列延迟。检查前置可达性后，三组共38个
更早找到可行路径，34个持平，0个更迟。仅统计到首个解的候选验证次数，
不含匹配构建成本。过滤为观察反例后设计，仅在first_probe对照中测试，
未接入solve或工程。非独立评价，无运行加速或普遍有效性结论。
组合规模限PF58最多6动作，完整回退枚举保留。无跨域事实、因果或权限迁移。
"""
