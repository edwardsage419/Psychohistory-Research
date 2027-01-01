"""PF57 2027-01-01 synthetic integration, NOT_ADMITTED.
Run with PF50,51,52,54,55,56 beside this file at CG13 b1cad245:
PYTHONPATH=src python PF57.py. No real auth, storage or execution.
"""
from copy import deepcopy
import re
from PF55 import Session,explain
from PF54 import compile_text,packs
from PF56 import query,compare
from psychohistory.plan_rules import calculate

def candidates(text,s):
    hits=[]
    q=query(text)
    if q!='REVIEW':hits.append(('reference',q))
    m=re.fullmatch(r'我今天(.+?)了([1-9][0-9]{0,3})分钟，和([0-9]{4})年美国当天参与者比呢？',text)
    if m:hits.append(('compare',compare(int(m[2]),m[1],int(m[3]))))
    if compile_text(text,packs):hits.append(('plan',text))
    if s:
        if text=='现在怎么安排？':hits.append(('resume',None))
        for k,label in s.tests.items():
            if text in ('确认'+label,'不符合条件：'+label):
                hits.append(('condition',(k,text.startswith('确认'))))
        m=re.fullmatch(r'(更正：)?(.+?)(已完成|没成功)，实际花了([0-9]{1,6})元，用了([0-9]{1,5})分钟',text)
        if m:
            for key in s.cards:
                if key[1]==m[2]:
                    hits.append(('actual',(key,bool(m[1]),m[3]=='已完成',int(m[4]),int(m[5]))))
    return hits

class Desk:
    def __init__(self):self.s=None
    def ask(self,text,*,consent=False,base=None):
        s=self.s
        hits=candidates(text,s)
        if len(hits)!=1:return 'REVIEW',None
        method,data=hits[0]
        if method in ('reference','compare'):
            return (data,None) if isinstance(data,str) else (method,data)
        if method=='plan':
            if s:return 'KEEP_CURRENT',None
            self.s=Session(data,'demo')
        elif method!='resume':
            if consent is not True:return 'CONFIRM',data
            if type(base)!=int or base!=len(s.rows):return 'STALE',None
            draft=deepcopy(s)
            if method=='condition':draft.answer(*data,base,True)
            else:
                key,edit,done,cost,minutes=data
                exists='actual/'+repr(key) in s.versions
                if exists!=edit:return 'CHECK_IDENTITY',None
                _,outputs,y,m=s.cards[key]
                # Each fixture action has one explicit completion effect.
                if len(outputs)!=1:return 'CHECK_EFFECT',None
                if edit and not done:
                    # Keep observed later outcomes, flag loss of a prerequisite.
                    latest={row[0]:row[3] for e,row in s.rows if '/actual/' in e.source}
                    affected=set(outputs)
                    while True:
                        more=set().union(*(values for k,values in latest.items()
                                         if s.cards[k][0]&affected))-affected
                        if not more:break
                        affected.update(more)
                    if latest.get(key) and affected-outputs:
                        return 'RECONCILE',sorted(affected-outputs)
                draft.observe(key,cost,minutes,outputs if done else set(),base,True)
                feedback=[dict(original=a,observed=b) for a,b in [(y,cost),(m,minutes)]]
                err=calculate({'feedback':feedback},['errors'])[0]['errors']
                assert err==[abs(y-cost),abs(m-minutes)]
            draft.view()
            self.s=draft
        s=self.s
        return s.view()[0],dict(revision=len(s.rows),explanation=explain(s,len(s.rows)),
            absolute_error_yuan_min=err if method=='actual' else None)

if __name__=='__main__':
    d=Desk()
    def check(text,status,**kw):
        answer=d.ask(text,**kw)
        print(text,answer[0])
        assert answer[0]==status,answer
        return answer[1]
    check('本月想完成作品和分享读书笔记，预算20元，有350分钟','ASK')
    check('确认还有名额','CONFIRM')
    check('确认还有名额','READY',consent=True,base=0)
    check('报名已完成，实际花了20元，用了10分钟','READY',consent=True,base=1)
    a='做项目已完成，实际花了0元，用了260分钟'
    assert check(a,'PARTIAL',consent=True,base=2)['absolute_error_yuan_min']==[0,20]
    old=d.s.view()
    check('2024年美国全体的工作平均多久？','ASK_DENOMINATOR')
    check('2024年美国全体的工作参与者平均多久？','reference')
    assert check('我今天工作了480分钟，和2024年美国当天参与者比呢？','compare')['difference_minutes']==24
    check('用平均时间替我改计划','REVIEW',consent=True,base=3)
    check('2025年美国全体的工作参与者平均多久？','UNKNOWN')
    check(a,'CHECK_IDENTITY',consent=True,base=3)
    check('想搬家，预算900元，有2小时','KEEP_CURRENT')
    edit='更正：'+a.replace('260','240')
    check(edit,'STALE',consent=True,base=2)
    assert d.s.view()==old
    check(edit,'READY',consent=True,base=3)
    assert d.s.view(3)==old and d.s.view()[1]==[0,100]
    for i,(name,t) in enumerate([('参会',60),('准备笔记',30),('分享',10)],4):
        check(f'{name}已完成，实际花了0元，用了{t}分钟','DONE' if i==6 else 'READY',consent=True,base=i)
    d=Desk()
    check('我想核验备份，预算0元，有65分钟','ASK')
    check('确认有备用存储设备','READY',consent=True,base=0)
    for i,(name,t) in enumerate([('复制',20),('列清单',10),('核验',10)],1):
        label='没成功' if i==3 else '已完成'
        check(f'{name}{label}，实际花了0元，用了{t}分钟','READY',consent=True,base=i)
    assert '独立复核' in check('现在怎么安排？','READY')['explanation']
    before=d.s.view()
    check('独立复核已完成，实际花了0元，用了25分钟','DONE',consent=True,base=4)
    saved=d.s.view()
    check('更正：复制没成功，实际花了0元，用了20分钟','RECONCILE',consent=True,base=5)
    assert d.s.view()==saved and d.s.view(4)==before
    d=Desk()
    check('本月想申请岗位和完成作品和搬家，预算1000元，有8小时','ASK')
    check('确认岗位接受作品认证','READY',consent=True,base=0)
    check('做项目已完成，实际花了0元，用了240分钟','READY',consent=True,base=1)
    result=check('凭作品认证没成功，实际花了100元，用了60分钟','PARTIAL',consent=True,base=2)
    assert '预约搬运并搬家' in result['explanation'] and d.s.view()[1]==[900,180]

"""
2027-01-01 治理 main 5c72340f1，PF56 219b08396，E 初始化，五轨头未变。
三段合成开发会话29次输入，含追问、拒绝与冲突核对，非独立任务。
PF54 解析目标，PF55 事件重算，PF56 只读统计对照，CG13 绝对误差计算。
原计划保留在内存，条件与反馈需外部模拟授权和版本号。校正前置动作失败时，
对已有成功的后继效果提示复核，避免直接撤销。仅覆盖单效果且无替代来源的示例。
限制：语句模板、单计划、一次行动、模拟授权；统计范围沿用PF56，未验证开放问答、
真机和长期使用，未修改产品。跨会话恢复和真实权限仍需独立验证。
"""
