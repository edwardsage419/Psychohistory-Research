# D_PROVISIONAL_01
NOT_ADMITTED. Public synthetic diagnostic; prior HEAD 84fd7b24b91153187d77b3316c49d9e924fcd5ff; prior blob b704f951a537e8b3e13e952fd8206d88efe9c639. Governance read; target 404.
```python
for s,e in [('pending',(13000,13000)),('provisional',(23000,13000)),('final',(23000,23000)),('revoked',(13000,13000))]:
 a=(13000+10000*(s in ('provisional','final')),13000+10000*(s=='final')); print(s,e,a,a==e)
```
Actual output:
```
pending (13000, 13000) (13000, 13000) True
provisional (23000, 13000) (23000, 13000) True
final (23000, 23000) (23000, 23000) True
revoked (13000, 13000) (13000, 13000) True
```
4/4. Tuple is currently available and available excluding this specific reversal risk. Assumes no other holds; final does not mean universally irreversible. PF-R/PF-P. No external source in this synthetic seed; no native or independent evaluation. Zero new cost.
