# CR07 · 本地网页核对路线实测

2026-11-30 UTC。基线 `dd1fb091af6b553564bc78c1c98cb6dae001377a`。网页为已确认的全部方案列出可核对的路线，显示目的地、时段和当前上限。每个方案可录入单次分钟数或区间，并明确填写实测来源。更正保留原实测的替代关系。网页沿用认证、当前会话实例和修订校验，计算继续使用原生证据门槛。 [网页上限冻结](CR12_ROUTE_CONFIRMATION_WEB_FREEZE.md) [原生等范围筛查](CR07_REVISED_ROUTE_GATE.md)

| 固定 Chromium 场景 | 方案甲 | 方案乙 |
| --- | --- | --- |
| 上限 15 分钟，只有甲有 11 分钟实测 | 等待剩余实测 | 等待实测 |
| 上限 15 分钟，乙录入 13 分钟 | 通过 | 通过 |
| 上限 12 分钟，确认目的和硬约束 | 通过 | 拒绝 |
| 乙的原实测更正为 11.5 至 12.5 分钟 | 完整比较暂停 | 仍需明确实测 |

浏览器在提交前拒绝倒置的高精度区间。一次实测提交后，键盘焦点移动至下一项缺失实测；全部录入后回到回复框。旧请求返回 422。前后端保留了原始实测来源和被替代的标识。撤回当前上限后，原生视图移除该路线的录入目标。两次 Chromium 回执逐字节一致，SHA-256 为 `6f03e6e0700347e71e3c7a56bb4365aec37c991e8a1bb0f98cfc37794f21ae7a`。 [浏览器复算](../scripts/browser_cr04_route_confirmation.py) [原生定向回归](../tests/test_decision_route_scope_review.py)

既有 v0.8、v0.9、网页路线确认和迟到确认流程复现。认证 API 与禁网 CLI 的原生筛查、固定公开评分、逐轮结果、原文锚点和 10 条修订诊断复现。1400 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。测试使用虚构记录和临时本地库，新增费用为零。独立评价和 Apple 真机验证待完成。

```bash
cd platform/future_model
npm --prefix web run build
PYTHONPATH=src:scripts python scripts/browser_cr04_route_confirmation.py models/v15_sequence_zh.json \
  d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5 --measurements
```
