# N-PF-PAYLOAD 2027-01-01
原创公开合成开发材料，允许项目归档。NOT_ADMITTED。基线 3f1d622e7d7dda0f4ad2618c0e921c5ad97bdaef。PF-R/PF-F事件入口候选，非原生。
脚本 SHA256 29a0e1faa9d53e8db7e2404e6c5136b8ff4fefb454bd87e7e6bcd16ba6362001
```python
import sqlite3,json
c=sqlite3.connect(':memory:')
c.execute('create table events(id text primary key,payload text)')
def consume(i,p):
    s=json.dumps(p,sort_keys=True,ensure_ascii=False)
    with c:
        r=c.execute('insert or ignore into events values(?,?)',(i,s))
        old=c.execute('select payload from events where id=?',(i,)).fetchone()[0]
        return 'conflict' if old!=s else 'accepted' if r.rowcount else 'replay'
p=dict(account='A',amount=300,version=1)
for i,q,e in [('1',p,'accepted'),('1',dict(reversed(list(p.items()))),'replay'),('1',dict(p,account='B'),'conflict'),('1',dict(p,version=2),'conflict'),('1',dict(p,amount=500),'conflict')]:
    a=consume(i,q);print(q,e,a);assert a==e
assert c.execute('select count(*) from events').fetchone()[0]==1
```
实际输出：
```
{'account': 'A', 'amount': 300, 'version': 1} accepted accepted
{'version': 1, 'amount': 300, 'account': 'A'} replay replay
{'account': 'B', 'amount': 300, 'version': 1} conflict conflict
{'account': 'A', 'amount': 300, 'version': 2} conflict conflict
{'account': 'A', 'amount': 500, 'version': 1} conflict conflict
```
5/5，差异0。上轮仅金额比较无法发现账户和版本冲突，本轮覆盖两者及键顺序。未测并发、撤回、自然语言、原生入口、强表、真机、真实使用。新增费用0。