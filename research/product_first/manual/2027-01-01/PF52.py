"""PF52 synthetic public research NOT_ADMITTED. Run with PF50 and PF51 beside
this file, PYTHONPATH=src python PF52.py at CG13 b1cad245. No real operations.
"""
from PF50 import make,project,canonical,sha256
from PF51 import read,catalog,calculate
from dataclasses import replace
from itertools import permutations

# Each source is immutable in meaning. Receipt set supplied separately by mock host.
def event(scope,key,value,t=1,version=1,end=None,**kw):
    e,v=make(scope+'/'+key,value,version,t,**kw)
    return replace(e,expires=end),v

def snapshot(rows,receipts,scope,t,cap):
    p=project([e for e,v in rows],session='demo',at=t,host_receipts=receipts)
    if p['conflicts'] or p['identity_conflicts']:raise ValueError('conflict')
    facts=set(); used=set(); left=list(cap); trace={}
    for e,v in rows:
        if (not e.source.startswith(scope+'/') or e.receipt() not in receipts
            or e.received>t or e.session!='demo' or e.kind!='fact'
            or p['active'].get(e.source)!=e.event_id):continue
        if sha256(canonical([e.source,v]).encode()).hexdigest()!=e.raw_sha256:raise ValueError('binding')
        if e.source in trace:continue
        trace[e.source]=e.event_id
        if e.source.startswith(scope+'/rule/'):
            if v is True:facts.add(e.source.split('/')[-1])
        else:
            # Actual effects are independent of what was predicted. One attempt/action.
            name,cost,minutes,effects=v
            if name in used or any(type(n)!=int or n<0 for n in (cost,minutes)):raise ValueError('actual')
            used.add(name);left[0]-=cost;left[1]-=minutes;facts.update(effects)
    return facts,used,left,trace

def routes(cards,goals,state):
    facts,used,left,_=state
    found={}
    def visit(now,path):
        if goals<=now:
            found.setdefault(frozenset(path),path);return
        for name,(req,out,_,_) in cards.items():
            if name in used or name in path or not req<=now or not out-now:continue
            inputs=dict(costs={k:cards[k][2:] for k in path+[name]},limits=left)
            if not any(calculate(inputs,['deficit'])[0]['deficit']):
                visit(now|out,path+[name])
    if min(left)>=0:visit(facts,[])
    return {k:v for k,v in found.items() if not any(q<k for q in found)}

def reference(cards,goals,state):
    facts,used,(cash,time),_=state
    ok=set()
    for n in range(len(cards)+1):
        for seq in permutations(set(cards)-used,n):
            if any(q<=set(seq) for q in ok):continue
            have=set(facts);a,b=cash,time
            for k in seq:
                req,out,x,y=cards[k]
                if not req<=have:break
                have.update(out);a-=x;b-=y
            else:
                if min(a,b)>=0 and have>=goals:ok.add(frozenset(seq))
    return ok

def replay(scope,rows,cards,goals,cap,checks):
    receipts={e.receipt() for e,v in rows}
    for t,expected in enumerate(checks,1):
        state=snapshot(rows,receipts,scope,t,cap)
        assert state==snapshot(rows[::-1]+rows,receipts,scope,t,cap)
        plans=routes(cards,goals,state)
        print(scope,t,state[2],list(plans.values()))
        assert set(plans)==reference(cards,goals,state)
        assert set(plans)=={frozenset(p) for p in expected}
    return state

if __name__=='__main__':
    goals,cap,spans=read('本月想申请岗位和完成作品和搬家，预算1000元，有8小时')
    job=[event('A','rule/认可作品',True,end=3),
         event('B','rule/认可作品',True),
         event('A','actual/1',['做项目',0,240,['作品']],2),
         event('A','rule/认可作品',True,3,2,known=4),
         event('A','actual/2',['凭作品认证',100,60,[]],5),
         event('A','rule/资格',True,5,kind='forecast')]
    tail=['凭作品认证','递交申请','预约搬运并搬家']
    s=replay('A',job,catalog,goals,cap,[[['做项目']+tail],[tail],[],[tail],[]])
    assert s[2]==[900,180] and '资格' not in s[0]
    assert list(routes(catalog,{'已搬家'},s).values())==[['预约搬运并搬家']]
    # Different graph: parallel prerequisites converge. No actual file access.
    cards={'复制':({'有介质'},{'副本'},0,20),'列清单':(set(),{'清单'},0,10),
           '核验':({'副本','清单'},{'已核验'},0,10),'独立复核':({'副本'},{'已核验'},0,25)}
    backup=[event('C','rule/有介质',True),event('C','actual/1',['复制',0,20,['副本']],2),
            event('C','rule/有介质',True,3,2,withdrawn=True),
            event('C','actual/2',['列清单',0,10,['清单']],4),
            event('C','actual/3',['核验',0,10,[]],5),
            event('C','actual/4',['独立复核',0,25,['已核验']],6)]
    options=[['列清单','核验'],['独立复核']]
    replay('C',backup,cards,{'已核验'},[0,65],[[['复制']+p for p in options],options,options,
        [['核验'],['独立复核']],[['独立复核']],[[]]])

def recover(cards,goals,state):
    """Report every inclusion-maximal reachable goal set without choosing priorities."""
    from itertools import combinations
    result={}
    for size in range(len(goals),0,-1):
        for part in combinations(sorted(goals),size):
            g=frozenset(part)
            if any(g<=r for r in result):continue
            plans=routes(cards,g,state)
            if plans:result[g]=list(plans.values())
    return result

if __name__=='__main__':
    assert recover(catalog,goals,s)=={frozenset({'作品','已搬家'}):[['预约搬运并搬家']]}
    # Counterfactual alternative: observed successful certification instead of failure.
    other=job[:4]+[event('A','actual/2',['凭作品认证',100,60,['资格']],5)]
    alt=snapshot(other,{e.receipt() for e,v in other},'A',5,cap)
    assert alt[2]==s[2] and set(recover(catalog,goals,alt))=={frozenset(goals)}
    assert '资格' not in s[0]
    # Genuine tradeoff: neither goal may silently be chosen over the other.
    limited=(set(),set(),[900,240],{})
    assert set(recover(catalog,{'作品','已搬家'},limited))=={frozenset({'作品'}),frozenset({'已搬家'})}
    # Missing host receipt, wrong scope, expiry and delay cannot authorize a route.
    assert not routes(catalog,goals,snapshot(job,set(),'A',1,cap))
    print('partial recovery, equal-cost alternatives, preference neutrality verified')

"""
PF52 2027-01-01 研究归档。main 5c72340f1，PF50 d6217516a，PF51 93f21ae92。
五轨 M afe041740 T f0376080f D e21f539f0 N 21100c446 V 582c46b99。E 初始化。
单主体、单月、顺序执行、非负可加成本。规则以场景、来源、版本、发生与接收时间、
有效期及模拟回执限定。实际行动独立记录成本与已经观察到的结果。既成效果在本例
持续有效。C 中有介质专指能创建新副本，已建副本仍可读。仅模拟，无文件操作。
A 五次、C 六次状态与手工预期及全排列复算一致。A 的资格认证失败后，剩900元
180分钟，保留已做作品，搬家仍可行。相同费用下模拟成功可完成全部目标。
未选路径只是情景推演。目标冲突时只列出不能再扩大的可达目标集合，不隐含权重。
限制：知识和动作由作者提供，只有A使用PF51受限文本解析。无真实来源、因果识别、
概率学习、长期存储或独立验收。限小规模动作，每个动作一次，未处理结果失效。
"""
