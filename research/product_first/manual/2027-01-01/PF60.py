"""PF60 2027-01-01 public synthetic research NOT_ADMITTED.
At CG13 b1cad245, PYTHONPATH=src python PF60.py with PF50..59 alongside.
Exact role matching on static PF58 inputs. No user history or execution.
"""
from itertools import permutations,combinations
from PF59 import Trial,base,trip,lab
from PF52 import reference
from PF58 import parse

def graph(text):
    goals,known,cap,cards,_=parse(text)
    facts=goals|known|set().union(*(a|b for a,b,_,_ in cards.values()))
    # Fact nodes with identical incidence remain distinct via tuple multiplicity.
    def form(order):
        return tuple(sorted((x in goals,x in known,
            tuple((x in cards[k][0],x in cards[k][1]) for k in order)) for x in facts))
    forms=[(form(order),order) for order in permutations(cards)]
    best=min(f for f,_ in forms)
    return (len(cards),best),[o for f,o in forms if f==best]

def mappings(source,target):
    (a,orders),(b,others)=graph(source),graph(target)
    if a!=b:return []
    return [dict(zip(orders[0],o)) for o in others]

def structural(text):
    # Enumerate prerequisite closures independently of budget and time.
    goals,known,_,cards,_=parse(text)
    paths=[]
    for n in range(len(cards)+1):
        for chosen in combinations(cards,n):
            if any(set(p)<=set(chosen) for p in paths):continue
            have=known.copy(); seq=[]
            for _ in chosen:
                for k in chosen:
                    if k not in seq and cards[k][0]<=have:
                        seq.append(k);have.update(cards[k][1])
            if goals<=have:paths.append(seq)
    return paths

def roles(text):
    paths=structural(text)
    if not paths:return None
    return {k:'required' if all(k in p for p in paths) else
            'alternative' if any(k in p for p in paths) else 'unused'
            for k in parse(text)[3]}

def reuse(source,target):
    maps=mappings(source,target)
    if not maps:return 'DIFFERENT',None
    paths=structural(source)
    if not paths:return 'CHECK_FACTS',None
    goals,known,limits,cards,_=parse(target)
    plans={}
    for mapping in maps:
        for path in paths:
            have=known.copy();cost=[0,0];seq=[]
            for k in path:
                a=mapping[k];pre,out,y,m=cards[a]
                if not pre<=have:raise ValueError('invalid transfer')
                have.update(out);seq.append(a)
                cost[0]+=y;cost[1]+=m
            if not goals<=have:raise ValueError('goal')
            if all(x<=y for x,y in zip(cost,limits)):
                plans[frozenset(seq)]=(seq,cost)
    assert set(plans)==reference(cards,goals,(known,set(),limits,{}))
    return ('READY' if plans else 'NO_FIT'),plans

media='我想拿到播客和字幕，预算90元，可用80分钟，录音花30元用40分钟得到音轨，有了音轨才能剪辑花40元用30分钟得到播客，有了音轨才能转写花20元用10分钟得到字幕'
access='我想拿到资料，预算20元，可用30分钟，邮寄花40元用10分钟得到资料，自取花10元用30分钟得到资料'
chain='我想拿到海报和展签，预算80元，可用60分钟，排版花20元用30分钟得到版稿，有了版稿才能印刷花40元用20分钟得到海报，有了海报才能制签花20元用10分钟得到展签'
if __name__=='__main__':
    # Shared inputs, alternative producers, or external prerequisite.
    for src,dst in [(base,media),(trip,access),(base,chain),(lab,lab),(base,media+'，我已有音轨')]:
        print(len(mappings(src,dst)),reuse(src,dst),Trial(dst).report()['status'])
    assert len(mappings(base,media))==2
    assert {m['排版'] for m in mappings(base,media)}=={'录音'}
    assert {m['印刷'] for m in mappings(base,media)}=={'转写','剪辑'}
    assert reuse(base,chain)[0]=='DIFFERENT'
    assert reuse(base,media+'，我已有音轨')[0]=='DIFFERENT'
    assert reuse(lab,lab)[0]=='CHECK_FACTS'
    assert set(reuse(trip,access)[1])=={frozenset(['自取'])}
    assert roles(media+'，我已有音轨')['录音']=='unused'
    # An extra producer changes necessity, not merely cost.
    extended=media+'，下载花50元用20分钟得到音轨'
    assert roles(extended)==dict(录音='alternative',下载='alternative',剪辑='required',转写='required')
    assert reuse(base,extended)[0]=='DIFFERENT'
    assert len(Trial(extended).report()['plans'][frozenset()])==1
    print(roles(extended))
    n=wrong=0
    for src,dst,amount,minutes in [(base,media,90,80),(trip,access,20,30)]:
        for y in [0,10,20,40,89,90,100]:
            for t in [0,10,29,30,79,80,90]:
                text=dst.replace(f'预算{amount}元',f'预算{y}元').replace(f'可用{minutes}分钟',f'可用{t}分钟')
                status,plans=reuse(src,text)
                actual=Trial(text).report()
                assert (status=='READY')==(actual['status']=='READY')
                wrong+=int(status=='NO_FIT')
                n+=1
    print(n,wrong)

def requirements(text):
    """Facts and actions common to all minimal paths, then to feasible paths."""
    goals,known,cap,cards,_=parse(text)
    paths=structural(text)
    def summarize(ps):
        if not ps:return None
        shared=set.intersection(*(set(p) for p in ps))
        inputs=set.intersection(*(set().union(*(cards[k][0] for k in p)) for p in ps))
        return shared,inputs,inputs-known
    fits=[p for p in paths if all(sum(cards[k][i+2] for k in p)<=cap[i] for i in (0,1))]
    return summarize(paths),summarize(fits)

if __name__=='__main__':
    for money,time,expected in [(90,80,{'录音'}),(110,60,{'下载'}),(110,80,set()),(90,60,None)]:
        text=extended.replace('预算90元',f'预算{money}元').replace('可用80分钟',f'可用{time}分钟')
        general,local=requirements(text)
        assert general==({'剪辑','转写'},{'音轨'},{'音轨'})
        assert local==(None if expected is None else (general[0]|expected,{'音轨'},{'音轨'}))
        print(money,time,local)
    assert requirements(extended+'，我已有音轨')[0]==({'剪辑','转写'},{'音轨'},set())

"""
2027-01-01 main 5c72340f1，承接 PF59 f83590d03，五轨与 E 未变化。
PF58 受限句式图按目标、初始事实、前置关系与产出角色规范化。忽略名称与成本，
只复用无资源上限的结构路径，目标侧重验约束。多重映射不能证明语义同义。
两个公开结构族各49个资源变体，与PF52枚举和PF59可行性对照。36可行、62不可行。
wrong 是直接照搬可行结论的反例数。替换供应路径后另测四种资源条件和已持有情形。
结果仅针对可复用事实、非负成本、串行、确定效果、单次行动与小图。精确匹配
不覆盖近似类比或开放语言，不推断未出现的选项。未做持久化、训练或独立评价。
"""
