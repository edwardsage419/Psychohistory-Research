# CR04 · S10 硬条件转为定性目标

2026-11-30 UTC。以 `70047723be5909107c4ce3d2ba719d2710f6c94c` 为基线，认证 API、禁网 CLI 和本地 v0.9 网页支持明确核对“每周至少保留半天”转为目标。核对前保留旧硬条件，核对请求同时绑定会话实例、当前修订、更正来源、原硬条件标识和旧原文修订。审核回执本身没有执行权限。 [只读来源对照](CR04_SOFTENED_OBLIGATION_PROBE.md)

| 对照 | 结果 |
| --- | --- |
| 固定公开 S10 | 明确核对仅解除旧原文跨度 `[12, 20)` 的硬义务，目标保留“半天”原词，单位留空。用户需再次核对当前决策上下文 |
| 独立的 500 元硬预算 | 用户重新核对上下文后，400 元方案通过，600 元方案不通过。半天目标没有作为数值输入 |
| 再次提出硬条件 | 新原文仍阻断分析。再经明确核对可以解除新原文并沿用已有定性目标，普通偏好保持独立 |
| 归属、条件、疑问、示例和重复候选 | 当前或先前限定、较新的竞争来源及有歧义的多个原文均保留核对，常见标点变体也无法通过通用目标草案改变决策目的 |
| 授权和过期请求 | 缺少明确确认返回 403，旧修订和错误原文修订返回 422。网页核对后焦点返回回复框 |

固定公开回放的 64 个回合仅 S10.2 变化。去掉普通目标草案后，产生新账本草案的回合、草案数和标注账本锚点各由 4 降为 3。固定原文候选锚点复现，硬义务锚点仍为 19/27，原评分的主张修订链接仍为 0/10。现有窄规则只处理可唯一核对的原文，改用其它说法或范围不清时仍需澄清。 [定向回归](../tests/test_decision_obligation_revision.py)

认证 API 和禁网 CLI 回执相同，两次复算及最终复验的 SHA-256 为 `6fc7e459ffb46474f254b573da5aeed13ef0a482bdbfb5bc18c60f35e2887ae8`。Chromium 回执为 `40049abf5993424abd844dd7e451015a2966b55a03cf6a1854e19b95fc438868`。S01 的双入口和网页对照逐字节复现。独立评价及 Apple 真机验证待完成，新增费用为零。 [双入口](../scripts/verify_cr04_obligation_softening.py) [Chromium](../scripts/browser_cr04_obligation_softening.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_obligation_softening.py "$model" "$digest"
python scripts/browser_cr04_obligation_softening.py "$model" "$digest"
```
