"""PF55 synthetic integration 2027-01-01 NOT_ADMITTED.
Run beside PF50,51,52,54 using PYTHONPATH=src python PF55.py at CG13 b1cad245.
No storage, authentication, or execution. Host receipts simulated separately.
"""
from PF54 import compile_text,packs
from PF52 import event,snapshot,routes,recover,reference
from itertools import combinations

class Session:
    def __init__(self,text,scope):
        parsed=compile_text(text,packs)
        if not parsed or not scope.isalnum():raise ValueError('review')
        self.text=text
        self.goals,self.cap,self.spans,self.cards,self.tests=parsed
        self.scope=scope
        self.rows=[]
        self.receipts=set()
        self.versions={}
    def add(self,key,value,base,consent,**kw):
        if consent is not True or base!=len(self.rows):raise ValueError('permission or revision')
        version=self.versions.get(key,0)+1
        row=event(self.scope,key,value,base+1,version,**kw)
        self.rows.append(row)
        self.receipts.add(row[0].receipt())
        self.versions[key]=version
    def answer(self,key,value,base,consent,end=None):
        if key not in self.tests or type(value)!=bool:raise ValueError('condition')
        self.add('rule/'+repr(key).encode().hex(),value,base,consent,end=end)
    def observe(self,action,cash,minutes,effects,base,consent):
        if action not in self.cards or not set(effects)<=self.cards[action][1]:raise ValueError('effect')
        if any(type(v)!=int or v<0 for v in [cash,minutes]):raise ValueError('cost')
        self.add('actual/'+repr(action),[action,cash,minutes,sorted(effects)],base,consent)
    def view(self,t=None):
        if t is None:t=len(self.rows)
        if not 0<=t<=len(self.rows):raise ValueError('time')
        facts,used,left,trace=snapshot(self.rows,self.receipts,self.scope,t,self.cap)
        known={k for k in self.tests if self.scope+'/rule/'+repr(k).encode().hex() in trace}
        active={k for k in known if repr(k).encode().hex() in facts}
        state=(active|{v for v in facts if isinstance(v,tuple)},used,left,trace)
        def solve(extra):
            trial=(state[0]|extra,used,left,trace)
            plans=routes(self.cards,self.goals,trial)
            assert set(plans)==reference(self.cards,self.goals,trial)
            return list(plans.values())
        ready=solve(set())
        missing=sorted(self.tests.keys()-known)
        conditional={}
        if not ready:
            for n in range(1,len(missing)+1):
                for group in combinations(missing,n):
                    if any(k<=set(group) for k in conditional):continue
                    p=solve(set(group))
                    if p:conditional[frozenset(group)]=p
        partial={} if ready else recover(self.cards,self.goals,state)
        status=('DONE' if ready==[[]] else 'READY' if ready else 'ASK' if conditional
                else 'PARTIAL' if partial else 'BLOCKED')
        return status,left,ready,conditional,partial,trace

if __name__=='__main__':
    s=Session('本月想完成作品和分享读书笔记，预算20元，有350分钟','demo')
    book='PF54/1'; job='PF51/1'; backup='PF52/1'
    open_key=(book,'开放')
    s.answer(open_key,True,0,True,end=3)
    s.observe((book,'报名'),20,10,{(book,'已报名')},1,True)
    s.observe((job,'做项目'),0,260,{(job,'作品')},2,True)
    frozen=s.view()
    s.observe((job,'做项目'),0,240,{(job,'作品')},3,True)
    s.observe((book,'参会'),0,60,{(book,'已参会')},4,True)
    s.observe((book,'准备笔记'),0,30,{(book,'笔记')},5,True)
    s.observe((book,'分享'),0,10,{(book,'已分享')},6,True)
    assert s.view(3)==frozen
    for t,status in enumerate(['ASK','READY','READY','PARTIAL','READY','READY','READY','DONE']):
        v=s.view(t)
        print(t,v[:3])
        assert v[0]==status
    assert s.view(3)[1]==[0,80] and s.view(4)[1]==[0,100]
    assert s.view(3)[4]=={frozenset({(job,'作品')}):[[]]}
    assert s.view()[1]==[0,0]
    for base,auth in [(6,True),(7,False)]:
        try:s.answer(open_key,False,base,auth)
        except ValueError:pass
        else:raise AssertionError
    assert len(s.rows)==7
    b=Session('我希望核验备份，预算0元，有65分钟','backup')
    b.answer((backup,'有介质'),False,0,True)
    b.answer((backup,'有介质'),True,1,True)
    for i,(name,time,out) in enumerate([('复制',20,'副本'),('列清单',10,'清单'),('核验',10,None),('独立复核',25,'已核验')],2):
        b.observe((backup,name),0,time,{(backup,out)} if out else set(),i,True)
    assert [b.view(i)[0] for i in range(7)]==['ASK','BLOCKED','READY','READY','READY','READY','DONE']
    assert b.view(5)[2]==[[(backup,'独立复核')]]
    print('backup verified')

def explain(session,t):
    status,(cash,minutes),paths,conditions,partial,_=session.view(t)
    budget=f'剩余{cash}元、{minutes}分钟。'
    if cash<0 or minutes<0:return '已记录的支出或用时超出原计划，需重新核对可用资源。'
    if status=='DONE':return '目标已完成。'+budget
    if status=='ASK':
        prompts=['且'.join(session.tests[x] for x in sorted(group)) for group in conditions]
        return '请确认是否'+'或'.join(prompts)+'。'+budget
    if status=='PARTIAL':
        labels={'作品':'完成作品','已搬家':'搬家','已申请':'申请岗位','已分享':'分享笔记','已参会':'参加读书会','已核验':'核验备份','副本':'备份文件'}
        lines=[]
        for targets,plans in partial.items():
            goals='、'.join(labels[x[1]] for x in sorted(targets))
            todo='或'.join('、'.join(x[1] for x in path) for path in plans)
            lines.append('可保留目标“'+goals+'”。'+('尚需'+todo+'。' if todo else '这些目标已完成。'))
        return '全部目标暂时无法兼顾。'+budget+''.join(lines)
    if status=='BLOCKED':return '已知方案均无法完成目标。'+budget
    return budget+'可选路径为'+'或'.join('、'.join(x[1] for x in path) for path in paths)+'。'

if __name__=='__main__':
    for sess,t in [(s,0),(s,3),(s,4),(b,5),(b,6)]:print(explain(sess,t))
    j=Session('本月想申请岗位和完成作品和搬家，预算1000元，有8小时','career')
    assert list(j.view()[3])==[frozenset({(job,'认可作品')})]
    j.answer((job,'认可作品'),True,0,True)
    j.observe((job,'做项目'),0,240,{(job,'作品')},1,True)
    j.observe((job,'凭作品认证'),100,60,set(),2,True)
    assert j.view()[1]==[900,180]
    assert j.view()[4]=={frozenset({(job,'作品'),(job,'已搬家')}):[[(job,'预约搬运并搬家')]]}
    assert [j.view(i)[0] for i in range(4)]==['ASK','READY','READY','PARTIAL']
    print(explain(j,3))

"""
PF55 2027-01-01。治理 main 5c72340f1，PF54 7cee82dc7，E 初始化。
M afe041740 T f0376080f D e21f539f0 N 21100c446 V 582c46b99。
合成连续会话，三个情节各8、7、4状态。首句经 PF54 解析，后续为结构化模拟输入。
PF52 来源按斜杠取末段，故条件键编码避免版本路径截断。
原生事件投影按当时所知回放，PF52 路径用全排列对照。修订覆盖同一行动的
上次记录，已报名后无需重新确认名额。显式拒绝写入和过时版本均不追加。
局限：仅内存；授权布尔值和回执均为模拟。每行动一次，重复行动与更正未区分。
不处理目标变更或跨月。没有自然语言追答、自动学习、真机或独立测试证据。
"""
