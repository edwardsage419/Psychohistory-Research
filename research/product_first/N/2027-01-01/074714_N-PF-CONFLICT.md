# N-PF-CONFLICT 2027-01-01
原创公开合成材料，允许项目归档。NOT_ADMITTED。基线 1e94c90b21fe30b53f4066ef5f5720019d15256b。PF-R/PF-F事件门禁反例，非原生。
```python
import sqlite3
c=sqlite3.connect(':memory:')
c.execute('create table e(id primary key, value)')
c.execute('insert into e values(1,300)')
c.execute('insert or ignore into e values(1,500)')
print('input: id=1, values=300,500; expected conflict; actual stored',c.execute('select * from e').fetchall())
print('silent ignore fails conflict reporting')
```
实际输出：
```
input: id=1, values=300,500; expected conflict; actual stored [(1, 300)]
silent ignore fails conflict reporting
```
1/1反例：同ID异内容应显式冲突，旧值保留不足以证明正确。建议事务内比较完整规范化载荷，区分重复和冲突，禁止冲突写账本。候选未运行；未测自然语言、并发、强表、真机或真实使用。新增费用0。