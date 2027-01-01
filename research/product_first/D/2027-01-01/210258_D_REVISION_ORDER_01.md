# D_REVISION_ORDER_01
NOT_ADMITTED. Public synthetic diagnostic. Prior HEAD 845215ed43e2b998dd641183c0883836854d2b53; prior blob ca23f0ca4647939b43a941d942b4a3247f1a1571. Governance read, target 404.
```python
for rows,e in [([(1,10000),(2,0),(1,10000)],13000), ([(2,0),(2,10000)],None)]:
 m=max(v for v,a in rows); s={a for v,a in rows if v==m}; a=13000+next(iter(s)) if len(s)==1 else None; print(rows,e,a,a==e)
```
Actual output:
```
[(1, 10000), (2, 0), (1, 10000)] 13000 13000 True
[(2, 0), (2, 10000)] None None True
```
2/2; stale replay and equal-version conflict. Assumes authenticated revision ordering for one transaction. Unknown is not spendable. PF-R/PF-F/D. No external source in seed, no independent or native evaluation, zero new cost.
