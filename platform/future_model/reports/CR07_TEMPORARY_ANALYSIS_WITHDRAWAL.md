# CR07 · 临时分析授权撤回

2026-11-30 UTC。基线 `920e0bf5b17279386606a299418fd511caea1230`。v0.9 识别 S11 中当前用户明确撤回临时分析许可的完整句式。会话原子替换为停止回执，保留必要的会话身份及撤回原句，清空原工作依据、方案、分析与临时资源关联。有效的同会话实例可以用此前收到的修订执行撤回。重复提交返回原停止回执。已有独立保存授权和记录沿用各自的入口。 [原 S11 路径](CR04_CURRENT_REVISION_PATHS.md)

在虚构两方案实验中，撤回前已完成分析。撤回后原请求的计算、核对、回复和保存均被拒绝。新会话从空白开始。转述、假设、疑问和示例维持普通处理。已经开始的本地解析可以完成当前调用，检查在旧内容进入后续依据合成、计算或发布前拒绝这条结果。浏览器在一个并发修订更新之后仍接受同会话的停止回执，显示明确状态，并把键盘焦点移到新建入口。 [并发与语义回归](../tests/test_decision_conversation.py) [真实 Chromium](../scripts/browser_cr07_temporary_withdrawal.py)

固定公开评分器继续使用原口径。64 轮中只有 S11 第二轮变化，旧修订链接维持 0/10，编辑标记命中维持 7/10。该轮不再发布本地知识候选，相关覆盖由 64 降至 63；授权撤回由底线澄清变成专用回执，原文义务重合项由 46 降至 45。另九条修订诊断逐项相同。

认证 API 与禁网 CLI 回执 SHA-256 为 `148568c9d8428569f76f9fc98bacca8d5258400490dba914e5b369b93551c506`。Chromium 回执 SHA-256 为 `8e7df9a25a2ba1cff2ab99536c1de67008b736c85c278f48044aa12efab39a52`。两个对照各运行两次并逐字节一致，已有 v0.8 和 v0.9 浏览器流程复现。1410 项 Python 测试、11 个子测试及 5 项 Web 协议测试通过，Web 构建成功。重试回执补验后的 29 项会话定向测试通过。Python 有一条既有 Starlette 弃用警告。新增费用为零。 [原生双入口](../scripts/verify_cr07_temporary_withdrawal.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr07_temporary_withdrawal.py "$model" "$digest"
python scripts/browser_cr07_temporary_withdrawal.py "$model" "$digest"
```
