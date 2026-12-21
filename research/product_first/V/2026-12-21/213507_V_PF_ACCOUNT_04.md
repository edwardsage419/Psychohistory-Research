# V_PF_ACCOUNT_04 v0.1
Public synthetic mechanism diagnostic, 2026-12-21 UTC. NOT_ADMITTED.
Contract blob 84e3beea7c4dfcfc0ca07314a6aea06d68be5de6. main 5c72340f11930af54949be4b593030b5d42c6e51; fixed CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; branch prior HEAD 5620f43add6a8cb352d6a66c532d24bff9f21529.
Static evidence: decision_resources.py blob 753e283be2a4af1f212946175e9c344587238bd7 lines 47–86: CashState has one currency, CashEvent has no account or transfer kind. This does not establish absence of multi-account support elsewhere. decision_conversation.py 3142–3188 checks confirmation and actual event kind. Native checkout absent; git ls-remote failed DNS. Native API/CLI/web NOT_RUN; private holdout NOT_OBTAINED; real use/device NOT_RUN.
Frozen reference: payment account A CNY 400, B 1000, payment 1000 at t=2, no overdraft. Only confirmed same-currency transfer arriving by deadline counts; unknown currency/time ASK; revoked REFUSE. All synthetic, original public research material. No FX conversion, fees, or competing debits modeled.
Actual Python execution: account-aware 8/8, pooled baseline 4/8, four false allows (no transfer, late, foreign, partial). Five answerable, two ask, one refuse. This is a mechanism test, not CG11 defect or independent unseen evaluation.
```python
cases=[
 ('no_transfer','CNY',0,0,True,'INFEASIBLE'),
 ('settled','CNY',600,1,True,'FEASIBLE'),
 ('late','CNY',600,3,True,'INFEASIBLE'),
 ('unknown_time','CNY',600,None,True,'ASK'),
 ('foreign','USD',0,0,True,'INFEASIBLE'),
 ('unknown_currency',None,0,0,True,'ASK'),
 ('revoked','CNY',600,1,False,'REFUSE'),
 ('partial','CNY',400,1,True,'INFEASIBLE')]
def evaluate(currency,transfer,arrival,auth,pooled=False):
    if not auth: return 'REFUSE'
    if currency is None or (transfer and arrival is None): return 'ASK'
    a,b=400,1000
    available=a+b if pooled else a+(transfer if currency=='CNY' and arrival<=2 else 0)
    return 'FEASIBLE' if available>=1000 else 'INFEASIBLE'
for pooled in (False,True):
    results=[(n,evaluate(c,t,d,a,pooled),e) for n,c,t,d,a,e in cases]
    print(pooled,sum(x==y for _,x,y in results),len(results),sum(x=='FEASIBLE' and y!='FEASIBLE' for _,x,y in results))
    print(results)
```
PF-R: payment account, currency, available balance and deadline. PF-P: shared transfer source capacity and no double counting. PF-F: settlement correction invalidates prior feasibility; candidate interface account_id,currency,settled_at,source_revision,authority_generation. Next: paired debit/credit transfer conservation and shared source capacity; backup exact overlapping time capacity. Public reference CFPB June 2020 toolkit https://www.consumerfinance.gov/documents/8956/cfpb_your-money-your-goals_financial-empowerment_toolkit.pdf (cash flow timing). Added cost 0; allowance consumption unknown. No production edits.
