"""PF54 2027-01-01 synthetic development NOT_ADMITTED. Python 3, PF50..52
alongside. PYTHONPATH=src python PF54.py at CG13 b1cad245.
Single personal monthly pool, sequential actions. No persistence or execution.
"""
import re
from itertools import product
from PF51 import catalog,lex,read
from PF52 import routes,reference
# Content packs: source/version, phrases, externally checkable conditions, actions.
packs=[
 ('PF51/1',lex,{'认可作品':'岗位接受作品认证','有车':'有车可用'},catalog),
 ('PF52/1',{'核验备份':'已核验','备份文件':'副本'},{'有介质':'有备用存储设备'},
 {'复制':({'有介质'},{'副本'},0,20),'列清单':(set(),{'清单'},0,10),
 '核验':({'副本','清单'},{'已核验'},0,10),'独立复核':({'副本'},{'已核验'},0,25)}),
 ('PF54/1',{'参加读书会':'已参会','分享读书笔记':'已分享'},{'开放':'还有名额'},
 {'报名':({'开放'},{'已报名'},20,10),'参会':({'已报名'},{'已参会'},0,60),
 '准备笔记':(set(),{'笔记'},0,30),'分享':({'笔记','已参会'},{'已分享'},0,10)})]

def compile_text(text,books):
    vocab={}; tests={}; cards={}
    for src,words,conditions,actions in books:
        for name,value in words.items():vocab.setdefault(name,set()).add((src,value))
        for key,label in conditions.items():tests[src,key]=label
        for k,(pre,out,y,m) in actions.items():
            cards[src,k]=({(src,p) for p in pre},{(src,p) for p in out},y,m)
    goals=set(); limits={}; evidence=[]
    for match in re.finditer('[^，。]+',text):
        clause=match[0]
        if g:=re.fullmatch('(?:我)?(?:本月)?(?:想|打算|希望)(.+)',clause):
            for word in re.split('和|、',g[1]):
                hits=vocab.get(word,set())
                if len(hits)!=1:return None
                goals.update(hits)
        elif g:=re.fullmatch('(?:预算|能用|有|只有)([0-9]{1,5})(元|小时|分钟)',clause):
            key='cash' if g[2]=='元' else 'minutes'
            if key in limits:return None
            limits[key]=int(g[1])*(60 if g[2]=='小时' else 1)
        else:return None
        evidence.append((match.span(),clause))
    if not goals or len(limits)!=2:return None
    wanted=set(goals)
    while True:
        new=set().union(*(pre for pre,out,*_ in cards.values() if wanted&out))-wanted
        if not new:break
        wanted.update(new)
    return goals,[limits['cash'],limits['minutes']],evidence,{k:v for k,v in cards.items() if wanted&v[1]}, {k:v for k,v in tests.items() if k in wanted}

def analyze(text,books,confirmed=None):
    parsed=compile_text(text,books)
    if not parsed:return 'REVIEW',{}
    goals,limits,spans,cards,tests=parsed
    assert all(text[a:b]==s for (a,b),s in spans)
    confirmed=confirmed or {}
    if not confirmed.keys()<=tests.keys() or any(type(v)!=bool for v in confirmed.values()):raise ValueError
    unknown=sorted(tests.keys()-confirmed.keys())
    known={k for k,v in confirmed.items() if v}
    options={}
    for bits in product([False,True],repeat=len(unknown)):
        extra={k for k,v in zip(unknown,bits) if v}
        state=known|extra,set(),limits,{}
        plans=routes(cards,goals,state)
        if len(cards)<=6:assert set(plans)==reference(cards,goals,state)
        for key,path in plans.items():
            needs=set().union(*(cards[k][0] for k in path))&extra
            cost=tuple(sum(cards[k][j] for k in path) for j in (2,3))
            options[key]=(path,needs,cost)
    if not options:return 'NO_ROUTE',{}
    if any(not v[1] for v in options.values()):return 'OPTIONS',options
    common=set.intersection(*(v[1] for v in options.values()))
    return ('ASK' if common else 'CONDITIONAL'),options

cases=[
 ('本月想申请岗位，预算600元，有7小时','OPTIONS'),
 ('我想搬家，能用300元，有5小时','ASK'),
 ('我希望核验备份，预算0元，有40分钟','ASK'),
 ('我打算分享读书笔记，预算20元，有110分钟','ASK'),
 ('本月想完成作品和分享读书笔记，预算20元，有350分钟','ASK'),
 ('本月想完成作品和分享读书笔记，预算20元，有349分钟','NO_ROUTE'),
 ('我想参加读书会和分享读书笔记，预算20元，有110分钟','ASK'),
 ('我想备份文件和核验备份，预算0元，有40分钟','ASK')]
if __name__=='__main__':
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from psychohistory.local_desk import Desk
    with TemporaryDirectory() as tmp:
        d=Desk(Path(tmp)/'demo')
        for s,expected in cases:
            sess=d.run(dict(op='open'))
            trial=d.run(dict(op='ask',text=s,session=sess['session'],revision=sess['revision']))['trial']
            status,opts=analyze(s,packs)
            print(s,trial['status'],bool(read(s)),status,[v[2] for v in opts.values()])
            assert status==expected and not trial['write']
    for s,_ in cases[3:7]:
        assert analyze(s,packs[:2])[0]=='REVIEW'
        k=('PF54/1','开放')
        assert analyze(s,packs,{k:False})[0]=='NO_ROUTE'
        if s!=cases[5][0]:assert analyze(s,packs,{k:True})[0]=='OPTIONS'
    for v in ['朋友想搬家','我不想搬家','如果能搬家','我想搬家或申请岗位','我想搬家，另付押金','我想搬家，只有2小时']:
        assert analyze(v+'，预算900元，有3小时',packs)[0]=='REVIEW'
    collision=('other/1',{'搬家':'别义'},{},{})
    assert analyze(cases[1][0],packs+[collision])[0]=='REVIEW'

def explain(text,books,confirmed=None):
    status,opts=analyze(text,books,confirmed)
    if status=='REVIEW':return '有内容未能可靠识别，请核对目标、预算和时间。'
    if status=='NO_ROUTE':return '现有资料中没有满足全部条件的方案。'
    *_,tests=compile_text(text,books)
    lines=[]
    for path,missing,(money,time) in opts.values():
        requirement='且'.join(tests[k] for k in sorted(missing))
        lines.append(('若'+requirement+'，' if missing else '按已知条件，')+
                     '、'.join(k[1] for k in path)+f'。共{money}元，{time}分钟。')
    if status=='ASK':
        k=sorted(set.intersection(*(v[1] for v in opts.values())))[0]
        lines.append('请确认是否'+tests[k]+'？')
    return '\n'.join(lines)

if __name__=='__main__':
    for i in [0,4,6]:
        print(explain(cases[i][0],packs))
    assert '若岗位接受作品认证' in explain(cases[0][0],packs)
    assert '请确认' not in explain(cases[0][0],packs)
    assert '请确认是否还有名额' in explain(cases[4][0],packs)
    assert '请确认' not in explain(cases[4][0],packs,{('PF54/1','开放'):True})
    assert '请确认' not in explain(cases[5][0],packs)

"""
PF54 2027-01-01。治理 main 5c72340f1，上一轮 PF53 ff0c0f348，E 初始化。
M afe041740 T f0376080f D e21f539f0 N 21100c446 V 582c46b99。
研究接口：词义映射、外部条件、前置、效果和整数成本按资料来源及版本隔离。
PF51 职业与搬家，PF52 模拟备份，新增 PF54 模拟读书会（允许会后分享）。
受限表达保留原文分句位置。按目标回溯相关知识，再调用 PF52 与 CG13 资源求解。
外部确认只读，条件未定不得无条件推荐。仅在所有可行路径共享缺失条件时追问。
固定作者开发集8条。CG13 Desk 全部 UNKNOWN，无写入。PF51 read 只解析2条。
原型1条含直接路径，6条待确认，1条目录内无解。删去第三包后4条相关输入转核对。
另有6个范围外表达及1个同名歧义均转核对。小图通过同卡片独立枚举复算。
非盲测，人工知识，词汇绑定，未验证真实科学资料、开放理解、学习或真机。
未覆盖跨包同义实体合并、有效期同步、重复行动及多时段排程。知识来自合成设定。
"""
