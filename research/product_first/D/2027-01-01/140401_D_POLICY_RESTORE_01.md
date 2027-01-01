# D_POLICY_RESTORE_01
NOT_ADMITTED. Synthetic policy restoration, not actual USCIS rule. Prior HEAD 0740f08982f0453d6b63f062c3f054fd3ae6f56c; prior asset, AGENTS, v3.3 and START_HERE read; target returned 404.
Executed Python:
```python
events=[(1,'old'),(2,'new'),(3,'old')]; print([(t,e,next(v for d,v in reversed(events) if d<=t)) for t,e in [(1,'old'),(2,'new'),(3,'old')]])
```
Actual output:
```
[(1, 'old', 'old'), (2, 'new', 'new'), (3, 'old', 'old')]
```
3/3 expected matches. Interface: effective time -> accepted version. Latest publication alone fails at restoration. Assumes sorted complete events; missing evidence, conflicts and knowledge time not covered. PF-P/D/PF-F consume. No product or independent evaluation, no new cost. Source verification and script hash pending.
