# CG02 · 合计上限的来源确认与复算

2026-12-02 UTC。工程起点为 CR12 暂停点 `df9b8dfbe8a31b2b02145eed0df9a4fd34d2476e`。实查远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，22 个开放 PR 均为 Draft，#69 和 #70 的固定头分别为 `ac3aa899` 和 `cea84bca`。用户恢复 CG02，原生 Goal 状态为 active。 [CR12 冻结记录](CR12_CURRENCY_FOLLOWUP_FREEZE.md) · [唯一产品交接](../../../research/coordination/DECISION_WORKBENCH_PRODUCT_PRIVACY_HANDOFF_2026-11-19.md)

认证 API、离线 CLI 和网页共用会话、修订和来源相符的显式核对操作。账本分别保留原上限、金额、周期和补充币种的原文锚点。新金额采用现有事实修订链，上限采用现有数学门。旧上限的原始义务只按精确出现位置结算，撤回后重述相同文字会建立新来源。未决指代、未绑定的撤回、未确定对象的转述和疑问压住确认。已确认的另一合计上限须走更正路径。

| 验证 | 观察 |
| --- | --- |
| 精确筛查 | 两套方案的房租与停车分别合计 4000、3900 元/月。经核对的严格上限 4000 产生拒绝、通过。原值更正为严格上限 3800 后均拒绝。撤回已确认依据后移除计算门。 |
| 负控 | 模糊限定、转述、疑问空格、竞争上限、旧修订及其他会话无法确认。短回复“对”保留待核对状态。 |
| 保存和恢复 | SQLite 重开保留确认和更正历史。含双来源的新导出使用有签名的 1.7 格式，在保留原授权账本的冷恢复中保留来源及替换身份。恢复后的派生计算要求复算。旧格式仍可读。 |
| 既有证据回放 | 作者 26 项币种对照的输出仍为 `3f7ebceb19744e34f813de2a2c6dee462022f649b319c3cf1b7b693fa8e87f86`。 |
| 固定公开宿主 | 32 情节、64 轮、167 标注。修订链 0/10，数量与单位 10/23，硬义务 19/27，方向 7/10，条件 4/5，主体 4/4，明确未知 17/18，意外完整筛查 0/64。当前宿主显示问号 42/64，原 v0.15 报告为 40/64。CG02 启动点已出现差异，确认实现前后相同。 |
| 回归 | Linux 1,608 项 Python 测试、11 项子测试和 5 项 Web 传输测试通过，TypeScript 和 Vite 构建成功。保留一条既有 Starlette 弃用提示。 |

双入口和 Chromium 联合回执 SHA-256 为 `85490b2882bbd60de0ea35a63e118a3b1b2df6e9ee17f09b402acbd743b8b708`。审查发现的限定、撤回重述、空白疑问、竞争上限及冷恢复反例已加入作者回归。“房租加停车合计上限”是当前经过验证的限定接入，原文中分析器无法识别的隐含作用域仍需语义研发。Apple 真机、独立验收和真实使用效果为 NOT_RUN。新增费用为零。 [入口复算](../scripts/verify_cg02_currency_confirmation.py) · [作者回归](../tests/test_decision_currency_clarification.py)

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
npm --prefix web run build
node --test web/tests/conversationProtocol.test.mjs
python scripts/verify_cg02_currency_confirmation.py models/v15_sequence_zh.json \
  d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5 --browser
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
