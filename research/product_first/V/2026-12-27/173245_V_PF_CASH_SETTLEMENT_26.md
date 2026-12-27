# V_PF_CASH_SETTLEMENT_26 v0.1
原创公开合成诊断，允许项目公开归档。合同 blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6；main 5c72340f11930af54949be4b593030b5d42c6e51；CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c。
预设：无借贷，整数人民币，初始3000，3日支付2500，5日支付1000。每个支付前缀余额非负才可行；到账日未知或同日顺序不明需问；明确缺口拒绝可行结论。实际 Python 运行7/7，期末余额基线负对照1/1。原生 NOT_RUN，独立留出 NOT_OBTAINED，科学 NOT_ADMITTED。直接 Git DNS 失败；候选源码未读取。新增付费0，额度未知。
PF-R 输出最低余额；PF-P 比较缺口；PF-F 到账修订后重算。接口 settlement_date/status, minimum_balance, dependent_plan_ids。下一项：修订失效与部分到账。
完整复算代码：
```python
CASES=[('early',2,2000,'OK',1500),('middle',4,2000,'OK',500),('late',10,2000,'REJECT',-500),('unknown',None,2000,'UNKNOWN',None),('cancelled',10,0,'REJECT',-500),('partial',4,300,'REJECT',-200),('same_day',5,2000,'UNKNOWN',None)]
def evaluate(day,amount):
    if amount and (day is None or day in (3,5)): return 'UNKNOWN',None
    events=[(3,-2500),(5,-1000),(day or 99,amount)]
    balance=low=3000
    for _,delta in sorted(events):
        balance+=delta; low=min(low,balance)
    return ('OK' if low>=0 else 'REJECT'),low
if __name__=='__main__':
    for name,day,amount,status,low in CASES:
        got=evaluate(day,amount); assert got==(status,low),(name,got); print(name,got)
    assert 3000+2000-3500==1500 and evaluate(10,2000)==('REJECT',-500)
    print('7/7; terminal-only negative control 1/1')
```
边界：同日和未知日期保守暂停，未计算区间可行性；无真实账户、真机或生活效果。