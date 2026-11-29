# CR04 · 显式插座数量校验

2026-11-29。基线 `d1ec8c5997182c30cbd7b02eec9eb6e3fe6f45d4` 可以将 `1.5 item` 作为开放属性记录并确认，也能在已明确指向该字段时用「改成 1.5」继承单位并生成修订草案。新规则与只读候选共用插座计数名称和数值校验。明确命名的空闲、可用、总量及普通插座数量要求单位为 `item` 的非负整数标量。 [只读回执](CR04_OUTLET_COUNT_REVISION_RUNTIME.md) · [历史诊断](CR04_OUTLET_COUNT_REVISION.md)

| 双入口对照 | 结果 |
| --- | --- |
| 六条有小数、半个、负数、范围或错单位的记录 | 均无草案，追问用「个」填写非负整数 |
| 四条显式、更正简称及继承单位的无效更正 | 均待核对，原记录保留，短回复「对」不能确认替换 |
| `2.0 个 → 零` | 保留数值 `2 → 0`，经本轮明确配对后才入账 |
| 插座离地高度 `1.5 米 → 1.25 米` | 继续支持小数和原单位 |
| 通用开放属性「育苗盒」`1.5 个` | 延续原有的开放属性行为 |

过期确认及缺少原条件标识的两种提交都被拒绝。已保存的数据继续使用原有账本和备份格式。用基线生成并保存 `1.5 item` 的虚构记录，经候选端恢复 `1.4.0` 备份后可以按原值只读回查，`authority` 为 `NONE`，历史分析需重算。新会话中尝试直接把该历史值改为两个时，仍需明确定位当前会话的原条件。对原单位为 `item` 的旧会话证据，使用相同来源、明确配对的 `1.5 → 2` 更正会保留原记录及替代关系。不同单位的旧记录继续受同单位更正规则约束。

认证 API 与禁网 CLI 的 13 条显式回放一致，SHA-256 为 `666894d0bbfc0f6ec83ba0dcfc5cc259b0751d1c768dc0840473cfd755d4b41f`。54 条只读回执与上一检查点逐字节一致。固定公开评分的语料、汇总、确认及来源锚点一致，修订账本链接仍是 0/10。50 项定向回归通过。独立留出集未参与复放，新增费用为零。

## 复放

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python -m pytest -q tests/test_decision_outlet_counts.py tests/test_v13_open_quantity.py tests/test_v15_open_recall.py
```
