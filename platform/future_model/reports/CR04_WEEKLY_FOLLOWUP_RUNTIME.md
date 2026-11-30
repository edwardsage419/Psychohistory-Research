# CR04 · 下一轮限定的每周草案退出确认

2026-11-30 UTC。基线 `d0487889aa2b1323475662a2d6ee2439771449bc`。认证 API、离线 CLI 及本地网页读回明确指向唯一待核对每周工时限制的例示或否定。旧草案显示为已略过，撤下的义务绑定精确原文和修订。回复本身没有执行其他动作的权限。 [来源对照](CR04_WEEKLY_FOLLOWUP_PROBE.md)

| 对照 | 结果 |
| --- | --- |
| 分轮提出每周上限后说“这只是个例子”或“这也不行” | 旧草案退出普通核对，直接提交旧标识返回 422。重新明确核对上下文后，8 小时和 12 小时的虚构方案均通过 |
| 相邻的相同原文 | 共用一个账本草案的连续相同范围一并退出。后来重新提出的上限有自己的原文、草案标识及硬义务 |
| 独立预算和复合硬要求 | 明确点名每周工时上限保留独立预算。复合原文包含不得搬家、周末不能加班或未解分支时，原句继续核对 |
| 先前已确认的上限 | 原确认保持原状。下一轮将用独立撤回核对阻止通用组确认绕过当前疑问 |

草案阶段的固定复算版本为 `140e0f3a4f839fab32a9b173ab274c61f633cddd`。 [后续已确认限制的处理](CR04_WEEKLY_CONFIRMED_WITHDRAWAL.md)

336 项定向 Python 测试、5 项 Web 协议测试及构建通过。固定公开 64 回合、数量及单位 10/23、硬锚点 19/27、原文锚点与两种修订诊断复现。 [定向回归](../tests/test_decision_counted_windows.py)

双入口回执的 SHA-256 为 `1ec312c513d80e4b349af0a1b3df5831a193b9696a2dc32ac54b4ddb3cc3ccd6`。Chromium 回执为 `37158d2aa2fa6f9d91f774afe00653e71cae92125e8936fff953cd6e8e8e565a`。更新后的作者来源回执为 `a54f20d88038fa8c9acbb0b7e05b8456da48dc17b60ab41344bc87eba1511538`。原计数周期双入口和浏览器对照复现。新增费用为零。独立评价及 Apple 真机验证待完成。 [双入口](../scripts/verify_cr04_counted_windows.py) [浏览器](../scripts/browser_cr04_counted_windows.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_counted_windows.py "$model" "$digest" --followup
python scripts/browser_cr04_counted_windows.py "$model" "$digest" --followup
```
