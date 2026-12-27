"""Author-created public development journeys; expected status, gaps and preference predeclared."""
from workspace24 import FORM_SCOPE, FORM_ACTION, PREF_SCOPE, draft
from copy import deepcopy
def item(id,caption,c=None,t=None):return dict(id=id,label=caption,cash_minor=c,minutes=t)
def form(turns,cp,tp,cm,tm,items,dims=('cash_minor','minutes'),currency='CNY',pending=None,period='本周'):
    return dict(scope=FORM_SCOPE,source_hash=draft(turns)['source_hash'],period=period,currency=currency,dimensions=list(dims),
       capacity=dict(cash_minor=cp,minutes=tp),mandatory=dict(cash_minor=cm,minutes=tm),items=items,pending_cash_minor=pending)
def pref(ids,vals,loss):
    return dict(scope=PREF_SCOPE,metric='本人同口径比较分',tasks={k:dict(benefit=v,delay_loss=l) for k,v,l in zip(ids,vals,loss)})
def cases():
    # First 12: an ambiguous or previously incomplete user request is retained, user explicitly supplies scoped fields.
    raw=[
      ('R-approx','本月大约有1000元，课程大约450元，工具350元。',100000,None,30000,None,[item('course','课程',45000),item('tool','工具',35000)],['cash_minor'],'INSUFFICIENT',{'cash_minor':10000}),
      ('R-receipt','如果退款到账就买工具，当前有五百元。',50000,None,20000,None,[item('tool','工具',35000)],['cash_minor'],'INSUFFICIENT',{'cash_minor':5000}),
      ('R-mixed-scope','有100美元和300元，想买一本80美元的书。',10000,None,0,None,[item('book','书',8000)],['cash_minor'],'FEASIBLE_FOR_LISTED_TOTALS',{'cash_minor':0}),
      ('R-duplicate','本月500元，必要支出100元和另100元，买书250元。',50000,None,20000,None,[item('book','书',25000)],['cash_minor'],'FEASIBLE_FOR_LISTED_TOTALS',{'cash_minor':0}),
      ('R-unknown-cost','有一百元，工具价格还没确定。',10000,None,0,None,[item('tool','工具')],['cash_minor'],'PARTIAL',{'cash_minor':0}),
      ('R-known-gap','现金100元，必须付120元，其他项目价格未知。',10000,None,12000,None,[item('tool','工具')],['cash_minor'],'INSUFFICIENT',{'cash_minor':2000}),
      ('P-alternatives','这周阅读两小时或写作三小时，剩余3小时。',None,180,None,0,[item('read','阅读',None,120),item('write','写作',None,180)],['minutes'],'INSUFFICIENT',{'minutes':120}),
      ('P-condition','如果周末下雨，就安排两个小时阅读，另有三小时写作。',None,240,None,0,[item('read','阅读',None,120),item('write','写作',None,180)],['minutes'],'INSUFFICIENT',{'minutes':60}),
      ('P-partial','本周有500元，阅读需要200元和3小时。',50000,None,0,0,[item('read','阅读',20000,180)],['cash_minor','minutes'],'PARTIAL',{'cash_minor':0,'minutes':None}),
      ('P-unknown-gap','本周只有100元，阅读要200元和3小时。',10000,None,0,0,[item('read','阅读',20000,180)],['cash_minor','minutes'],'INSUFFICIENT',{'cash_minor':10000,'minutes':None}),
      ('P-dependency','先读完材料，才能写作，今天有5小时。',None,300,None,60,[item('read','阅读',None,120),item('write','写作',None,120)],['minutes'],'FEASIBLE_FOR_LISTED_TOTALS',{'minutes':0}),
      ('J-two-dim','本周只有700人民币和5小时，想阅读、写作。',70000,300,0,0,[item('read','阅读',40000,180),item('write','写作',50000,120)],['cash_minor','minutes'],'INSUFFICIENT',{'cash_minor':20000,'minutes':0}),
    ]
    out=[]
    for id,text,c,t,mc,mt,items,dims,status,gap in raw:
        ts=[text];f=form(ts,c,t,mc,mt,items,dims,currency='USD' if id=='R-mixed-scope' else 'CNY',pending=50000 if id=='R-receipt' else None,period='今天' if id=='P-dependency' else '本月' if id in ('R-approx','R-duplicate') else '本周')
        out.append(dict(id=id,turns=ts,form=f,expected_status=status,expected_lower_gaps=gap,confirmation='simulated explicit correction/completion, not autonomous recovery'))
    return out
if __name__=='__main__':
    import json
    print(json.dumps(cases(),ensure_ascii=False,indent=2))
