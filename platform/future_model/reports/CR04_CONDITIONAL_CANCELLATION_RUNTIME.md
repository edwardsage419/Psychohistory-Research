# CR04 · S03 条件性取消的来源读回

2026-11-30 UTC。以 `2715b14778fa676f6186558d5315c998067eacc3` 为基线，认证 API、离线 CLI 及本地 v0.9 网页把公开 S03 的“周五答疑就取消”连回第一轮的“周五参加答疑”。独立保留同一首轮的周三图书馆复习。报告暂存触发星期，具体日期状态为空，是否需要加班仍为 `UNKNOWN`。 [只读来源对照](CR04_CONDITIONAL_CANCELLATION_PROBE.md)

| 对照 | 实测效果 |
| --- | --- |
| 公开 S03 与简短肯定 | 回执指向原行动和两条更正原文，权限为 `NONE`。回复“对”没有登记、取消或选择行动 |
| 多个同日活动 | 通用表述保留核对。明确活动名称可指向对应计划，另一项仍独立 |
| 先前陈述已完成、属上周、已撤回或已改期 | 原文回执暂缓，适用场次及是否仍考虑该行动需要核对 |
| 另行核对的 500 元硬预算 | 400 元方案仍通过，600 元方案仍不通过，账本和方案列表复现 |
| 本地网页 | 展示原先行动、触发条件及后件，提示核对具体日期和加班依据 |

固定公开评分、64 个回合、候选原文锚点、确认结果和 10 条主张诊断复现。十条阶段回执仅 S03 新增来源读回。44 项条件与来源定向测试通过。词面不足、转述、疑问、条件未知和日期缺失继续需要核对。 [定向测试](../tests/test_decision_conditional_cancellation.py)

原生双入口两次回执的 SHA-256 为 `da4f5fd3f98c45594a96b280d37cf797591d855dd7a89301c59cbd7ff4c9b7bc`，Chromium 两次回执为 `8dec0278bdea751644cd42b5df69d97b8c9ce291c57aeb7c96c676e25f3ddd41`。S10 的双入口和网页对照逐字节复现。新增费用为零。独立评价和 Apple 真机验证待完成。 [双入口](../scripts/verify_cr04_conditional_cancellation.py) [浏览器](../scripts/browser_cr04_conditional_cancellation.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_conditional_cancellation.py "$model" "$digest"
python scripts/browser_cr04_conditional_cancellation.py "$model" "$digest"
```
