# CR04 · 已确认每周限制的暂停与撤回

2026-11-30 UTC。基线 `cf90dd553509bb64ffff787b295b38950bb4cef7`。当下一轮明确把先前已确认的每周限制称为例子或否定它，认证 API、离线 CLI 与网页显示原约束来源并暂停筛查。账本保留原确认，待用户明确撤回准确的依据，或明确用相同范围的新证据替换原项。 [待核对草案路径](CR04_WEEKLY_FOLLOWUP_RUNTIME.md)

| 对照 | 结果 |
| --- | --- |
| 原先确认每周最多 10 小时，两方案为 8 和 12 小时 | A 通过，B 不通过 |
| 明确例示或否定后，回复“对”或普通组确认 | 继续等待 `VERIFY_REVISION`。此前的筛查暂停 |
| 当前修订中明确停止使用准确上限 | 原证据为 `WITHDRAWN`，两方案均通过当前筛查。缺确认返回 403，旧修订返回 422 |
| 在重复原文和独立偏好间提出明确的 8 小时更正 | 确认替代后解除旧同源表达的阻断，A 通过，B 不通过。之后复述旧数值有独立待确认来源 |
| 在同一轮先复述旧值再明确更正 | 已核对的更正覆盖原文中早于它的相同上限。同一轮位于更正后面的原上限仍需核对 |

浏览器使用原有撤回入口。按钮提交该条依据的标识，确认成功后键盘焦点回到回复框。150 项条件、账本及范围定向测试和 5 项 Web 协议检查通过，Web 构建成功。固定公开 64 回合、来源锚点、确认结果及两类修订诊断复现。 [定向测试](../tests/test_decision_counted_windows.py)

认证 API 和离线 CLI 回执 SHA-256 为 `17ad7c9a9086f262680da57fa4259ca6607cc3685e95dce5c77a602106bb3130`。Chromium 回执为 `e5b76f824e97130e52942e596e7cd5db3f46c580475be8a6ab5da1f82406466f`。确认版来源对照 SHA-256 为 `0e8f711a9544d845a678959e23242c4926aee2a0d42e7fa173390ac65034ed51`。上一版草案路径的双入口和浏览器对照复现。新增费用为零。独立评价和 Apple 真机验证待完成。 [双入口](../scripts/verify_cr04_counted_windows.py) [浏览器](../scripts/browser_cr04_counted_windows.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_counted_windows.py "$model" "$digest" --confirmed-withdrawal
python scripts/browser_cr04_counted_windows.py "$model" "$digest" --confirmed-withdrawal
```
