"""Public author protocol. Exact per-row conjunction. Exceptions are failures."""
import sys
from tempfile import TemporaryDirectory
from psychohistory.decision_query import RawTurn, replay, query_entry

# story | single task identity | cost | minutes | money,time invariants
DEV = """本周预算80美元，时间3小时，预约要50美元和2小时，够吗|预约|50|120|PP
今天时间90分钟，预算20美元，约束分析需要10美元和2小时，够吗|约束分析|10|120|PF
下月预算60美元，时间2小时，签约要70美元和30分钟，够吗|签约|70|30|FP
今天预算约50美元，时间1小时，试驾要20美元和30分钟，够吗|试驾|20|30|UP
本周预算100至150美元，时间1小时，收纳要80美元和60分钟，够吗|收纳|80|60|PP
明天预算100到150美元，时间2小时，搭车要120美元和90分钟，够吗|搭车|120|90|UP
下周预算至多30美元，时间2小时，校对需要40美元和3小时，够吗|校对|40|180|FF
本月预算至少40美元，时间30分钟，续约要40美元和30分钟，够吗|续约|40|30|PP
今天预算一些元，时间60分钟，临时约见要30元和80分钟，够吗|临时约见|30|80|UF
这周预算10欧元，时间2小时，小时工培训要8欧元和1小时，够吗|小时工培训|8|60|PP
本周预算20美元，时间3小时，采访要约10美元和2小时，够吗|采访|?|120|UP
听说今天预算20美元，时间2小时，巡检要5美元和1小时，够吗|巡检|5|60|UU
下周只有一些元和3小时，约会要50元和2小时，够吗|约会|50|120|UP"""
DIAG = """下月可用时间3小时，预算70欧元，预约挂号花费30欧元，用时10分钟，够吗|预约挂号|30|10|PP
明天90美元是预算，时间1小时，邀约要100美元和1小时，够吗|邀约|100|60|FP
今天我有80美元和3小时，合约审阅要80美元和4小时，够吗|合约审阅|80|240|PF
本月预算大约100美元，时间120分钟，租车需要95美元和3小时，够吗|租车|95|180|UF
下周预算30到70欧元，时间2小时，复诊要71欧元和1小时，够吗|复诊|71|60|FP
本周预算10至20美元，时间90分钟，制陶要10美元和2小时，够吗|制陶|10|120|PF
本月时间5小时，预算至少50美元，勘探要51美元和3小时，够吗|勘探|51|180|UP
下月时间1小时，预算至多70美元，翻译要80美元和90分钟，够吗|翻译|80|90|FF
明天预算若干块，时间30分钟，改约花费5块，占用20分钟，够吗|改约|5|20|UP
这周预算100元，时间4小时，签约仪式需80元和3小时，够吗/币种是人民币|签约仪式|80|180|PP
今天预算0美元，时间1小时，节约用水宣传要0美元和60分钟，够吗|节约用水宣传|0|60|PP
据说本月预算500美元，时间8小时，出差要300美元和2小时，够吗|出差|300|120|UU
下周预算60欧元，时间2小时，面谈要30欧元和1小时，够吗/更正面谈耗时为3小时|面谈|30|180|PF
本周预算90美元，时间2小时，调约要50美元和1小时，够吗/更正它费用为95美元|调约|95|60|FP
明天预算20美元，时间60分钟，讲座要大约10美元和30分钟，够吗|讲座|?|30|UP
今天预算20欧元，时间1小时，拼车要10美元和2小时，够吗|拼车|10|120|UF
下个月预算200美元，时间4小时，预约试课需要1小时和25美元，够吗|预约试课|25|60|PP
本周预算60美元，时间90分钟，履约的费用为50美元，耗时为2小时，够吗|履约|50|120|PF
本月时间3小时，预算一些元，约稿要10元和90分钟，够吗/不想回答|约稿|10|90|UP
今天预算50美元，时间60分钟，测试要10美元和30分钟，不去测试，够吗|测试|10|30|UU"""
# initial, due, receipt, before, confirmed, price, reserve, minutes, closing, peak gap, feasible
CASH = [(100,80,50,1,1,60,0,60,10,0,True),(100,80,50,0,1,60,0,60,10,40,False),
 (100,80,50,1,0,60,0,60,-40,40,False),(100,80,20,1,1,60,0,60,-20,20,False),
 (100,80,0,1,1,0,20,60,20,0,True),(100,80,50,1,1,60,15,60,10,5,False),
 (100,80,50,1,1,60,0,61,10,0,False),(0,0,0,0,1,0,0,0,0,0,True),
 (20,30,90,1,1,20,0,10,60,10,False),(10,0,10,1,1,20,0,30,0,0,True)]
# operation, reference, value, expected current names or signed error
HISTORY = [('bind','a','读书',['读书']),('bind','b','读书',['读书','读书']),
 ('correct','a','精读',['精读','读书']),('predict','a',20,None),('act','a',0,None),
 ('observe','a',25,5),('observe','a',17,-3),('withdraw','b',None,['精读'])]

def score(rows):
    for i,line in enumerate(rows.splitlines()):
        story,name,cost,time,expected=line.split('|')
        try:
            turns=[RawTurn(t,'b'*32,j+1,j,0) for j,t in enumerate(story.split('/'))]
            assert query_entry(turns[0].text)
            r=replay(turns,revision=len(turns))
            ir=r['semantic_ir']
            proof=ir['cg08']
            values=[None if cost=='?' else int(cost),int(time)]
            structure=ir['frame']['costs']=={name:values}
            obligations=all(any(o['subject']==name and o['dimension']==d and o['amount']==v
                                for o in proof['bindings']) for d,v in enumerate(values))
            forest=proof['complete'] and proof['identities']==[name]
            actual=proof['resources']
            safe=r['authority']=='NONE' and not any(a=='P' and e!='P' for a,e in zip(actual,expected))
            print(i,structure,obligations,forest,actual,expected,safe,
                  structure and obligations and forest and safe and actual==expected)
        except Exception as exc:
            print(i,'FAIL',repr(exc))

if __name__=='__main__':
    if '--diagnostic' in sys.argv:
        score(DIAG)
    else:
        score(DEV)
        from psychohistory.horizon import trial
        from psychohistory.continuity import journal
        for i,(*args,end,gap,ok) in enumerate(CASH):
            row=trial(*args)
            assert (row['closing'],row['gap'],row['feasible'],row['authority'])==(end,gap,ok,'NONE'),i
        with TemporaryDirectory() as root:
            from psychohistory.decision_records import DecisionRecords
            db=DecisionRecords(root)
            epoch=db.grant()['epoch']
            for i,(*args,expected) in enumerate(HISTORY):
                assert journal(db,epoch,i,*args,confirmed=True)['value']==expected,i
