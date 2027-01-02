"""PF64 2027-01-02 public synthetic integration NOT_ADMITTED.
Run beside PF49..63 with PYTHONPATH=src python PF64.py at CG13 b1cad245.
Memory only. Replay assumes trusted host log. No real authorization or persistence.
"""
import json
from copy import deepcopy
from hashlib import sha256
from PF55 import Session
from PF59 import Trial
from PF57 import candidates
from PF63 import decide,options,example
from PF52 import snapshot
from PF56 import query
from psychohistory.decision_hub import DecisionHub

def encode(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def open_problem(text):
    parsed=[]
    for factory in [lambda:Session(text,'demo'),lambda:Trial(text)]:
        try:s=factory()
        except ValueError:continue
        s.initial=getattr(s,'initial',set())
        parsed.append(s)
    if len(parsed)!=1:raise ValueError('review input')
    s=parsed[0]
    if len({k[1] for k in s.cards})!=len(s.cards):raise ValueError('action collision')
    return s

# Keep qualified IDs and the action order. Snapshot includes exactly observed effects.
def model(s):
    facts,used,left,trace=snapshot(s.rows,s.receipts,s.scope,len(s.rows),s.cap)
    return dict(schema='PF64/1',text=s.text,spans=s.spans,goals=sorted(s.goals),
        initial=sorted(s.initial),limits=s.cap,units=['CNY','minute'],
        actions=[(k,sorted(pre),sorted(out),cost,time) for k,(pre,out,cost,time) in s.cards.items()],
        conditions=sorted(s.tests.items()),observed=sorted(v for v in facts if isinstance(v,tuple)),
        attempted=sorted(used),remaining=left,trace=trace,
        evidence=[(e.event_id,e.raw_sha256,v) for e,v in s.rows])

class Record:
    def __init__(self,text):
        self.s=open_problem(text); self.events=[]
        self.pin=sha256(encode(model(self.s)).encode()).hexdigest()
    def record(self,text,rev,consent=False):
        if type(rev)!=int or rev!=len(self.events):return 'STALE'
        hits=candidates(text,self.s)
        if len(hits)!=1:return 'REVIEW'
        method,data=hits[0]
        if method in ('reference','compare'):return 'REFERENCE_ONLY'
        draft=deepcopy(self.s)
        if method=='condition':draft.answer(*data,rev,True)
        elif method=='actual':
            k,edit,done,cost,mins=data
            exists='actual/'+repr(k) in draft.versions
            if exists!=edit:return 'IDENTITY'
            outputs=draft.cards[k][1]
            if len(outputs)!=1:return 'CHECK_EFFECT'
            if edit:
                old=[v for e,v in draft.rows if e.source.endswith('/actual/'+repr(k))][-1]
                if bool(old[3])!=done:return 'RECONCILE'
            draft.observe(k,cost,mins,outputs if done else set(),rev,True)
        else:return 'REVIEW'
        if consent is not True:return 'PREVIEW'
        self.s=draft; self.events.append(text)
        return 'RECORDED'
    def dump(self):
        return encode([self.pin,self.events,model(self.s)])
    @classmethod
    def replay(cls,raw):
        pin,events,expected=json.loads(raw)
        obj=cls(expected['text'])
        if obj.pin!=pin:raise ValueError('changed interpretation')
        for i,t in enumerate(events):
            if obj.record(t,i,True)!='RECORDED':raise ValueError('event')
        if obj.dump()!=raw:raise ValueError('replay mismatch')
        return obj

def gate(rec):
    # Compare all unconditional minimal candidate resource checks to native Hub.
    s=rec.s
    left,_,rows=options(s,'flex')
    if not rows or not rows[0][0]:return []
    state=dict(decision_id=rec.pin[:32],revision=len(rec.events)+1,question=s.text,
        confirmed=True,constraints_confirmed=True,deadline='合成单期',
        objectives=[dict(id='g',label='完成全部目标',unit='项',direction='max')],
        constraints=[],options=[])
    for i,unit in enumerate(['元','分钟']):
        state['constraints'].append(dict(id='c'+str(i),label=unit,unit=unit,operator='<=',threshold=left[i],source='PF64 synthetic'))
    for i,(path,y,m) in enumerate(rows):
        data={'c'+str(j):dict(unit=unit,kind='synthetic',lower=n,upper=n,source='PF64 synthetic')
              for j,(unit,n) in enumerate(zip(['元','分钟'],[y,m]))}
        state['options'].append(dict(id='p'+str(i),label='，'.join(path) or '目标已完成',measurements=data))
    if len(rows)==1:
        if __name__=='__main__':
            comparison=DecisionHub().analyze(state)
            assert not comparison['feasibility'] and any(q['field']=='options' for q in comparison['questions'])
        from psychohistory.decision_registry import Context
        from psychohistory.decision_feasibility import evaluate
        from psychohistory.decision_state import DecisionState
        checks=evaluate(Context(DecisionState.model_validate(state)))["feasibility"]
    else:
        checks=DecisionHub().analyze(state)['feasibility']
    got={v['option_id']:v['status'] for v in checks}
    assert got=={'p'+str(i):'ACCEPT' if y<=left[0] and m<=left[1] else 'REJECT'
                 for i,(_,y,m) in enumerate(rows)}
    return list(got.values())

if __name__=='__main__':
    from PF58 import lab
    fixtures=[
      ('我想核验备份，预算0元，有65分钟',['确认有备用存储设备','复制已完成，实际花了0元，用了20分钟','列清单已完成，实际花了0元，用了10分钟','核验没成功，实际花了0元，用了10分钟','独立复核已完成，实际花了0元，用了25分钟'],
       'ASK_CONDITION READY READY READY READY DONE'),
      (lab,['确认有借用证','录制已完成，实际花了10元，用了70分钟','更正：录制已完成，实际花了10元，用了60分钟','剪辑已完成，实际花了40元，用了30分钟'],
       'ASK_CONDITION READY NO_FULL_PLAN READY DONE'),
      (example,['排版已完成，实际花了20元，用了30分钟','印刷已完成，实际花了40元，用了20分钟','制签已完成，实际花了20元，用了10分钟'],
       'READY READY READY DONE')]
    for text,events,expected in fixtures:
        r=Record(text)
        for i,want in enumerate(expected.split()):
            if i:
                old=r.dump()
                assert r.record(events[i-1],i-1)=='PREVIEW'
                assert r.record(events[i-1],i-2,True)=='STALE' and old==r.dump()
                assert r.record(events[i-1],i-1,True)=='RECORDED'
            assert Record.replay(r.dump()).dump()==r.dump()
            status=decide(r.s,[(1,1,'flex')],1,1)[0]
            print(i,status,gate(r))
            assert status==want
        old=r.dump()
        assert r.record('2024年美国全体的工作人均每天多久？',len(events),True)=='REFERENCE_ONLY'
        assert old==r.dump()
        bad=json.loads(old);bad[2]['remaining'][0]+=1
        try:Record.replay(encode(bad))
        except ValueError:pass
        else:raise AssertionError

"""
2027-01-02 main 5c72340f1，PF63 3f9af12bb，E def4e9bbd，CG13 #81 草案。
T32 8d65c61cc 提醒观察记录不推出因果；未将成功反馈外推为其他方案效果。
M 4018c39dd D 5ec3f5721 V 1dfa8d18d。两种入口映射到同一内存记录格式。
三段作者会话15个状态逐版重放一致。6个双方案状态经DecisionHub核验12项；
4个单方案状态比较入口均询问补充选项，改用C028直接检查4项。合计13通过3拒绝。
2次缺条件和3次目标完成不参与比较。12次预览与过期版本保护、3次快照差异检测。
回放需要同版本解析器和可信事件日志，散列仅检测差异，不能证明授权。只支持单效果反馈，
不处理多成果部分交付或成败撤回，未接跨端持久化、独立验证、真实使用或模型训练。
"""
