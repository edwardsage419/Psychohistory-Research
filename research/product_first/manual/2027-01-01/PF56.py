"""PF56 2027-01-01. Public reference data plus synthetic queries. NOT_ADMITTED.
Source US Bureau of Labor Statistics, American Time Use Survey, Table 1,
2023 and 2024. Retrieved 2027-01-01. BLS public domain statistics per
https://www.bls.gov/bls/linksite.htm . Normalized numeric excerpts only.
Rows after grand total in publication order. Columns by statistic, then
total, men, women. Age 15+, US civilian population.
Primary activities only. Major categories include associated travel.
No causal, prescriptive, statistical significance or individual claims.
"""
from decimal import Decimal as D
from hashlib import sha256
import re
urls={2023:'https://www.bls.gov/news.release/archives/atus_06272024.htm',
      2024:'https://www.bls.gov/news.release/archives/atus_06262025.htm'}
raw={2023:"""9.84 9.59 10.07 99.9 100.0 99.9 9.85 9.59 10.09
9.07 8.97 9.17 99.9 99.9 99.8 9.08 8.97 9.19
1.20 1.22 1.18 95.6 95.8 95.4 1.25 1.27 1.24
1.92 1.49 2.32 78.6 70.7 86.2 2.44 2.11 2.69
0.61 0.32 0.89 35.6 22.3 48.3 1.72 1.43 1.85
0.65 0.43 0.85 61.2 50.9 71.1 1.05 0.84 1.20
0.17 0.22 0.11 8.9 10.1 7.8 1.87 2.18 1.47
0.13 0.11 0.16 16.0 12.7 19.2 0.83 0.85 0.81
0.66 0.55 0.76 39.7 36.4 42.8 1.66 1.50 1.79
0.31 0.25 0.37 36.1 33.1 38.9 0.86 0.74 0.95
0.08 0.06 0.11 6.5 5.3 7.7 1.26 1.10 1.37
0.50 0.38 0.62 22.0 18.2 25.6 2.29 2.09 2.42
0.38 0.28 0.47 18.2 14.9 21.4 2.08 1.90 2.20
0.17 0.15 0.19 8.5 7.4 9.6 2.02 2.04 2.00
0.06 0.07 0.06 5.6 5.5 5.7 1.15 1.19 1.11
3.56 4.17 2.98 43.9 49.2 38.8 8.13 8.48 7.69
3.26 3.82 2.73 42.1 47.6 36.8 7.74 8.01 7.41
0.39 0.36 0.42 7.0 6.5 7.4 5.62 5.50 5.73
0.21 0.20 0.22 3.9 4.2 3.7 5.31 4.76 5.90
0.16 0.14 0.18 5.4 5.1 5.7 2.96 2.74 3.16
0.24 0.20 0.28 11.4 9.3 13.4 2.12 2.18 2.08
0.11 0.09 0.14 7.6 5.5 9.6 1.50 1.56 1.46
0.10 0.09 0.10 4.6 4.4 4.8 2.11 2.10 2.11
5.15 5.56 4.76 94.1 95.5 92.7 5.48 5.83 5.13
0.57 0.55 0.60 29.2 28.0 30.5 1.96 1.96 1.96
2.67 2.87 2.47 73.7 74.8 72.7 3.62 3.83 3.41
0.31 0.37 0.26 21.1 22.4 19.9 1.49 1.66 1.29
0.16 0.13 0.20 18.2 14.6 21.6 0.90 0.88 0.90
0.21 0.19 0.22 14.8 13.5 16.1 1.39 1.43 1.36""",2024:"""9.80 9.58 10.00 100.0 99.9 100.0 9.80 9.59 10.00
9.04 8.96 9.11 99.9 99.9 100.0 9.04 8.97 9.11
1.24 1.26 1.21 95.9 95.8 96.0 1.29 1.32 1.26
2.01 1.67 2.34 80.4 73.9 86.6 2.50 2.26 2.71
0.62 0.36 0.88 37.0 24.9 48.5 1.68 1.43 1.80
0.67 0.46 0.86 63.1 54.2 71.6 1.06 0.86 1.20
0.20 0.27 0.13 9.9 12.1 7.8 2.01 2.25 1.67
0.15 0.13 0.17 17.5 15.2 19.6 0.86 0.83 0.89
0.67 0.59 0.75 39.9 38.6 41.2 1.69 1.54 1.83
0.31 0.25 0.36 35.9 34.6 37.1 0.85 0.73 0.96
0.09 0.07 0.11 7.3 6.2 8.3 1.25 1.12 1.35
0.51 0.38 0.63 21.7 18.6 24.6 2.35 2.05 2.57
0.38 0.27 0.48 17.7 14.2 21.0 2.14 1.89 2.31
0.17 0.14 0.19 8.5 6.4 10.5 1.97 2.18 1.85
0.06 0.07 0.06 5.7 4.8 6.5 1.10 1.37 0.91
3.43 3.92 2.95 42.6 47.1 38.2 8.04 8.32 7.73
3.13 3.56 2.73 41.2 45.4 37.3 7.60 7.85 7.31
0.42 0.41 0.43 8.3 8.0 8.5 5.10 5.13 5.06
0.22 0.23 0.21 4.6 4.5 4.7 4.83 5.16 4.52
0.16 0.14 0.18 5.7 5.2 6.2 2.76 2.61 2.89
0.30 0.25 0.36 12.7 10.4 14.9 2.40 2.43 2.38
0.14 0.12 0.16 8.7 7.0 10.3 1.57 1.64 1.52
0.13 0.11 0.16 5.0 4.2 5.8 2.64 2.54 2.71
5.07 5.48 4.67 94.1 94.2 93.9 5.39 5.82 4.97
0.59 0.56 0.61 29.9 28.6 31.2 1.96 1.96 1.96
2.60 2.82 2.39 72.8 74.2 71.4 3.57 3.80 3.34
0.31 0.38 0.25 21.5 23.6 19.4 1.46 1.61 1.28
0.18 0.13 0.22 17.7 15.0 20.3 1.01 0.89 1.09
0.21 0.18 0.23 15.5 13.8 17.1 1.34 1.34 1.34"""}
names="""个人照料 睡眠 饮食 家庭活动 家务 备餐和清理 庭院园艺 家庭管理 商品及服务采购 消费品购物 专业与个人服务 照顾同住者 照顾同住儿童 帮助非同住者 帮助非同住成年人 工作及相关活动 工作 教育活动 上课 作业和研究 组织公民及宗教活动 宗教活动 志愿活动 休闲与运动 社交沟通 看电视 体育锻炼和娱乐 通话及邮件 其他活动""".split()
def ingest(year,table):
    rows=table.splitlines()
    if len(rows)!=len(names):raise ValueError('schema')
    facts={}
    for i,row in enumerate(rows):
        cells=list(map(D,row.split()))
        if len(cells)!=9:raise ValueError('width')
        for j,group in enumerate(['全体','男性','女性']):
            avg,pct,active=cells[j::3]
            if not(0<=avg<=24 and 0<=pct<=100 and 0<=active<=24):raise ValueError('range')
            # Publication rounding intervals must overlap.
            if abs(avg-pct*active/100)>D('.005')+D('.005')*pct/100+D('.0005')*(active+D('.005')):
                raise ValueError((year,i,group))
            facts[year,names[i],group]=(avg,pct,active,urls[year],i+1)
    return facts
def query(s):
    m=re.fullmatch(r'(\d{4})年美国(全体|男性|女性)的(.+?)(人均每天多久|当天参与率|参与者平均多久|平均多久)？',s)
    if not m:return 'REVIEW'
    item=db.get((int(m[1]),m[3],m[2]))
    if item is None:return 'UNKNOWN'
    if m[4]=='平均多久':return 'ASK_DENOMINATOR'
    i=['人均每天多久','当天参与率','参与者平均多久'].index(m[4])
    return dict(value=item[i],unit='%' if i==1 else '小时',source=item[3],row=item[4],
                scope='美国15岁及以上平民人口，主要活动',metric=m[4],permission='REFERENCE_ONLY')
pins={2023:'ea0bea29d1fc07c904658ba7379ecd8b1de1c62b922ca1c3bfd4af35f303c544',
      2024:'232a32e6802bda8d6b0836f90cddf915057c60784369145a8291c2ba6a3bafe9'}
def checked(year,x):
    if sha256(x.encode()).hexdigest()!=pins[year]:raise ValueError('unreviewed revision')
    return ingest(year,x)
db={k:v for year in raw for k,v in checked(year,raw[year]).items()}
if __name__=='__main__':
    print(len(db))
    for y,x in raw.items():print(y,sha256(x.encode()).hexdigest())
    for label,v in [('人均每天多久','3.13'),('当天参与率','41.2'),('参与者平均多久','7.60')]:
        assert query('2024年美国全体的工作'+label+'？')['value']==D(v)
    assert query('2023年美国全体的工作参与者平均多久？')['value']==D('7.74')
    assert query('2024年美国全体的工作平均多久？')=='ASK_DENOMINATOR'
    assert query('2025年美国全体的工作人均每天多久？')=='UNKNOWN'
    for text in ['我应该工作多久？','美国人看电视会降低学习成绩吗？','把平均值填进我的预算','2024年中国全体的工作人均每天多久？']:
        assert query(text)=='REVIEW'

def compare(day_minutes,activity,year,group='全体'):
    # Synthetic observed participant day, no ledger update.
    if type(day_minutes)!=int or not 0<day_minutes<=1440:return 'REVIEW'
    q=query(f'{year}年美国{group}的{activity}参与者平均多久？')
    if not isinstance(q,dict):return q
    return dict(benchmark=q,difference_minutes=D(day_minutes)-60*q['value'])
if __name__=='__main__':
    for y,x in raw.items():
        try:checked(y,x.replace('24','25',1)+' ')
        except ValueError:pass
        else:raise AssertionError
    assert compare(480,'工作',2024)['difference_minutes']==24
    assert compare(0,'工作',2024)=='REVIEW'
    import sys
    if 'session' in sys.argv:
        from PF55 import Session
        s=Session('我想搬家，能用300元，有5小时','test')
        before=s.view()
        def answer(key,value):
            if isinstance(value,dict) and 'benchmark' in value:return 'REFERENCE_ONLY'
            if type(value)!=bool:return 'REVIEW'
            s.answer(key,value,len(s.rows),True)
            return s.view()[0]
        key=('PF51/1','有车')
        assert answer(key,compare(480,'工作',2024))=='REFERENCE_ONLY'
        assert answer(key,query('2024年美国全体的家庭活动人均每天多久？'))=='REVIEW'
        assert before==s.view() and not s.rows
        assert answer(key,True)=='READY'
        print('reference isolation verified')

"""
PF56 研究记录。治理 main 5c72340f1，PF55 8bcf5ae44，E 初始化，五轨头未变化。
英文资料 BLS ATUS 2023、2024 年度发布，表1。按两版表的行名顺序人工复核，
抽取总计行后29行，9个数值列。年份、活动、分组形成174条记录，共522个值。
散列仅覆盖各年度空格分隔、换行连接的数值摘录，不代表原网页。
核对人均时长、活动参与率与参与者时长的舍入一致性，非外部真实性证明。
活动分类有上下级，不能将所有行求和。中文简写仅作检索。没有抽样误差检验。
PF55 会话联测通过类型隔离，群体统计只供对照。模拟授权，未接入生产或真机。
"""
