"""Public synthetic product development cases. Expected values were authored, not sampled or held out."""
import json
from pathlib import Path
F='FEASIBLE_FOR_REPORTED_RESOURCE_ONLY';I='INSUFFICIENT';U='NEEDS_CLARIFICATION';P='PARTIAL';R='REVIEW_READY'
def p(id,domain,turns,expected,**extra):
    return dict(id=id,domain=domain,turns=turns if isinstance(turns,list) else [turns],expected=dict(status=expected,record_write=False,**extra))
def dim(cap,m,desired):
    return dict(capacity=cap,mandatory=m,desired=desired,required=m+desired,shortfall=None if cap is None else max(0,m+desired-cap))
def cash(id,txt,cap,m,d,**extra):return p(id,'resources',txt,I if m+d>cap else F,dimensions={'cash:unspecified':dim(cap*100,m*100,d*100)},pending_counted=False,**extra)
def time(id,txt,cap,m,d,**extra):return p(id,'planning',txt,I if m+d>cap else F,dimensions={'minutes':dim(cap,m,d)},priority=None,calendar_feasibility=None,**extra)
def unk(id,dom,txt):return p(id,dom,txt,U)
def fb(id,txt,plan,actual,allow=False):return p(id,'feedback',txt,R if actual is not None else P,planned_minutes=plan,observed_minutes=actual,delta_minutes=None if actual is None else actual-plan,learning_outcome=None,causal_improvement=None,counterfactual=None,prospectively_frozen=False,save_preview_allowed=allow)
def make():
 public=json.loads((Path(__file__).parent/'public_cases.json').read_text())['cases'];r,pl,f=[x['text'] for x in public]
 rows=[
 cash('R01',r,1000,300,800),cash('R02',[r,public[0]['followup']['text']],1000,300,700),
 cash('R03','本月有500元，必要支出200元，想买300元的书，够吗？',500,200,300),
 cash('R04','今天只有100元，想买100元的车票，可以吗？',100,0,100),
 cash('R05','本月有1000元，必须保留900元，想买200元的椅子，还有500元退款没到账',1000,900,200),
 cash('R06','本月有0元，想买1元的纸',0,0,1),
 cash('R07','本月有100元，必要支出120元，想买0元的课程',100,120,0,alternatives=[]),
 cash('R08','这个月我有五百元，想买两百元的书和三百元的桌子',500,0,500),
 cash('R09','本月有100元，想买60元的书和70元的笔',100,0,130,alternatives=[{'tasks':['书'],'chosen':False},{'tasks':['笔'],'chosen':False}]),
 cash('R10',['本月有100元，想买60元的书','书价格改成40元'],100,0,40),
 p('R11','resources','本月有100新台币，想买80新台币的书',F,dimensions={'cash:TWD':dim(10000,0,8000)}),
 unk('R12','resources','本月有100美元，想买80元的书'),
 unk('R13','resources','本月有约100元，想买80元的书'),
 unk('R14','resources','本月有100元，想买至少80元的书'),
 unk('R15','resources','本月有100元，想买80元的书，如果退款到账就再买笔'),
 unk('R16','resources',['本月有100元，想买80元的书','笔价格改成30元']),
 unk('R17','resources',['本月有100元，想买80元的书','书价格改成30美元']),
 unk('R18','resources','本月有100元，想买80元的书和70元的书'),
 unk('R19','resources','本月有100元，必要支出40元，必要支出30元，想买20元的书'),
 unk('R20','resources','本月有100元，想买80元左右的书'),
 time('P01',pl,600,180,540),time('P02',[pl,public[1]['followup']['text']],480,180,540),
 time('P03','本周有6小时，必须保留2小时，想阅读4小时，能否完成？',360,120,240),
 time('P04','今天只有90分钟，想阅读30分钟和写作60分钟',90,0,90),
 time('P05','本周有5小时，想跑步2小时和阅读4小时',300,0,360),
 time('P06','本周有2小时，必须保留3小时，想阅读1小时',120,180,60,alternatives=[]),
 time('P07','今天有0分钟，想冥想0分钟',0,0,0),
 time('P08','本周有1.5小时，想阅读30分钟和写作1小时',90,0,90),
 time('P09',['本周有3小时，想阅读2小时','阅读用时改成4小时'],180,0,240),
 time('P10','本周有4小时，想写作2小时和阅读3小时',240,0,300,alternatives=[{'tasks':['写作'],'chosen':False},{'tasks':['阅读'],'chosen':False}]),
 p('P11','planning','本周有500元和4小时，想阅读需要200元和3小时',F,dimensions={'cash:unspecified':dim(50000,0,20000),'minutes':dim(240,0,180)}),
 p('P12','planning','本周有200元和4小时，想阅读需要300元和2小时',I,dimensions={'cash:unspecified':dim(20000,0,30000),'minutes':dim(240,0,120)}),
 p('P13','planning','本周有500元，想阅读需要200元和3小时',P,dimensions={'cash:unspecified':dim(50000,0,20000),'minutes':dim(None,0,180)}),
 p('P14','planning','本周有100元，想阅读需要200元和3小时',I,dimensions={'cash:unspecified':dim(10000,0,20000),'minutes':dim(None,0,180)}),
 unk('P15','planning','本周有5小时，想阅读2小时或写作3小时'),
 unk('P16','planning','本周有5小时，想阅读大约2小时'),
 unk('P17','planning','本周有5小时，想阅读2小时，如果下雨就不阅读'),
 unk('P18','planning',[pl,'本月有8小时']),
 unk('P19','planning',[pl,'原来2小时的任务还是要做']),
 unk('P20','planning','本周有5小时，想阅读2小时，写作2小时后再跑步'),
 fb('F01',f,360,240),unk('F02','feedback',[f,public[2]['followup']['text']]),
 fb('F03',[f,'允许保存上周记录，任务完成量仍未知。'],360,240,True),
 fb('F04','上周计划读书2小时，实际用了2小时',120,120),
 fb('F05','我上周计划投入1小时写作，实际用了2小时',60,120),
 fb('F06','我上月计划投入3小时运动，实际投入了90分钟',180,90),
 fb('F07','上周计划阅读60分钟，实际记录了0分钟',60,0),
 fb('F08','上周计划阅读2小时',120,None),
 fb('F09','上周计划阅读半小时，实际用了30分钟',30,30),
 fb('F10',['上月计划写作3小时，实际记录了2小时','允许保存上月记录'],180,120,True),
 unk('F11','feedback','上周计划阅读2小时，实际用了约1小时'),
 unk('F12','feedback','上周计划阅读2小时，实际用了1小时，实际用了2小时'),
 unk('F13','feedback','上周计划阅读2小时，实际用了1小时，学习效率提高了20%'),
 unk('F14','feedback','实际用了3小时'),
 unk('F15','feedback','上周计划阅读2小时，实际用了100元'),
 unk('F16','feedback','上周计划阅读2小时，上周计划写作3小时，实际用了1小时'),
 unk('F17','feedback',[f,'允许保存本月记录']),
 unk('F18','feedback',[f,'允许训练模型']),
 unk('F19','feedback','上周计划阅读2小时，实际用了1小时，如果周三没事应该能完成'),
 unk('F20','feedback','朋友上周计划阅读2小时，实际用了1小时')
 ]
 assert len(rows)==60
 return rows
if __name__=='__main__':
 print(json.dumps(make(),ensure_ascii=False,indent=2))
