# CR04 · S01 方案替换接入本地工作台

2026-11-30 UTC。基线 `057637b2f9262f5212a86627076686a0a769519d`。认证 API、禁网 CLI 和 v0.9 网页提供原文替换的明确核对。请求核验会话实例、当前修订、来源修订、替换候选和原方案。确认将“转去调度部”换为“申请培训岗”后，用户需要核对新方案及本次硬约束。 [只读原文回执](CR04_OPTION_REPLACEMENT_REVIEW.md)

| 对照 | 实际结果 |
| --- | --- |
| 每周到岗最多 2 天的虚构实测 | 维修岗 1 天通过。原调度岗 4 天不通过，培训岗等待自己的实测 |
| 旧简称与同指说法 | 同一会话的旧标签和可辨别别名继续处于换下状态，相关依据保留原文和失效状态 |
| 同名路线和共用资源 | 同名目的地的限值、其余方案实测和共用资金保留，仅移除旧方案专用输入 |
| 顺序、情景、时机和信息策略 | 旧的“前者／后者”须重新明确两个方案。仍适用的评分和规则保留，新方案等待同尺度数据 |
| 转述、附带条件及过期请求 | 组合条件和引用保留原有澄清行为，反例没有出现确认项，过期请求返回 422 |

全量回归捕捉到英文句点分界会截断一个无效小数的中间版本。分界避开整数和小数标记后，独立硬义务继续识别，既有无效小数保持拒绝。77 项选项与小数定向测试和 1430 项 Python 测试通过，另有 11 个子测试和一条既有 Starlette 弃用警告。5 项 Web 协议测试通过，Web 构建成功。 [边界回归](../tests/test_decision_option_revision.py)

双入口回执各两次逐字节一致，SHA-256 为 `f68b7b07bd34ac40cadfc1371c25668d1f4459611cc84a6c684d42abe9c9bd4e`。Chromium 两次回执及最终复验逐字节一致，SHA-256 为 `92f2470c0340cff6f7503ae4380458aa093d8fceba2e8af1bea04b793c389a1c`。网页核对后焦点回到回复框。已有 v0.8、v0.9、路线实测和授权撤回浏览器控制复现。固定公开评分、轮次、原文锚点和 10 条修订诊断复现。独立评价及 Apple 真机验证待完成，新增费用为零。 [原生双入口](../scripts/verify_cr04_option_replacement.py) [Chromium 复算](../scripts/browser_cr04_option_replacement.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_option_replacement.py "$model" "$digest"
python scripts/browser_cr04_option_replacement.py "$model" "$digest"
```
