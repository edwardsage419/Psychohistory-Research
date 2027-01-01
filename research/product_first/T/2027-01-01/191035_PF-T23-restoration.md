# PF-T23-restoration
2027-01-01 UTC. Original synthetic public development; no external data or license claim. Parent f0376080f8cb28f8e37e8794f289570d123aa775. AGENTS, START_HERE and v3.3 read. Target 404. T22 extension: explicit restoration differs from withdrawal. Assumes old evidence remains valid and restoration is authorized. Interface PF-F/PF-P: current evidence pointer, explicit restoration event; never silently fall back. T7 full replay and strong table not yet run. No real user, timing, product admission or native claim.
```python
for restore in (False,True):
 e={1:True,2:False}; active=2; del e[2]; active=1 if restore else None
 actual=e.get(active); expected=True if restore else None
 print(restore,expected,actual,actual!=expected)
```
Actual stdout:
```
False None None False
True True True False
```
2/2, zero differences. Automatic fallback fails first case. No script file hash obtained; blob verification follows. NOT_ADMITTED. Added fee 0.
