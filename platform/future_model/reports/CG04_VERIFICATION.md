# CG04 独立复算清单与测量

2026-12-12，Linux x86_64，Python 3.12.14，Node 24.22.1，Chromium 156.0.8078.79。以下为作者开发验证。未接触独立留出。逐例结果、对照和实测时间见 [JSON](CG04_DEV_REPLAY.json)。

## 从工程根目录复算

在 platform/future_model，使用项目锁定环境。按 [CG03 原命令](CG03_INTEGRATION.md) 在 4e129ceb 与 CG04 分别运行固定及公开评分，不覆盖旧报告。对比公开输出中的 turns 数组和固定结果中的非计时字段。机器须允许本地环回与 Chromium 子进程。

```sh
export PYTHONPATH=src:scripts
npm --prefix web run build
python scripts/verify_cg02_competing_nominals.py models/v15_competing_nominal_roles_fusion_zh.json f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7 --fixed --native
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label CG04-v0.17 --output /tmp/cg04-public.json
python scripts/verify_cg03.py --browser
python scripts/verify_cg04.py --browser
python scripts/replay_cg04_ledger.py
python -m pytest -q -p no:cacheprovider
node --test web/tests/conversationProtocol.test.mjs
npm --prefix ../apple test
npm --prefix ../mobile run build
npm --prefix ../mobile test
```

公开 UD 诊断单独运行 `python scripts/diagnose_cg04_calendar.py /path/to/UD_Chinese-GSD`，只需 r2.17 的 LICENSE.txt 和 zh_gsd-ud-test.conllu。Git blob 分别为 9af2e0b2f73cf29fe1f60cb6376b176d9c2ba846、3b15be45a96edcb21736f220e73fdccade231ca5。脚本先验证两份 SHA-256。实测 500 句段、653 个 NUM、21 句段含 22 条完整日期，公历有效 22 条。没有验证实际事件归属或加入训练。

## 基线与性能

| 指标 | CG03 | CG04 |
|---|---:|---:|
| 合成语义 | 1152/1152 | 1152/1152 |
| 复杂语义 | 42/43 | 42/43 |
| 组合语义 | 16/16 | 16/16 |
| 多作用域 | 10/10 | 10/10 |
| 跨轮修订 | 4/10 | 4/10 |
| 数量单位 | 12/23 | 12/23 |
| 硬义务 | 26/27 | 26/27 |
| 方向比较 | 8/10 | 8/10 |
| 未经授权筛查 | 0/64 | 0/64 |
| 显示追问 | 43/64 | 43/64 |
| CG03 开发案例 | 12/12 | 12/12 |
| pytest | 2835 + 11 子测试 | 2860 + 11 子测试 |
| pytest 墙钟 | 85.11 秒 | 81.26 秒 |

各一次 FastAPI 依赖弃用警告。64 轮 turns 完全相同，冻结模型原生回执摘要仍为 957cce2c5eec8c3c699b6a8a881b111515bee21541744a39fd97563d012f668f。CG03 旧案例有 5 条预期 UNKNOWN。不可将总分理解成全部得到确定答案。

CG04 新开发集为 12 个虚构案例，两个入口各 42 轮、27 轮展示问题，8 个确定、4 个预期 UNKNOWN，12/12 与参照一致。错误放行、错误拒绝、已知却拒答各 0。纯符号与混合均 12/12，7 条修订诊断中冻结角色模型直接提议修订 1 次，答案变化 0。模型自身不具备完整决策输出资格。这项消融未显示增益。定向追问中一次关键二分的两种回答分别得到通过和失败，结果不变的对照不追问，4 个拒答或无关答复均未确认。无法据此估计开放对话的无效追问率。额外核对重复追问和错认代词仍是独立验收项目。

认证 API 中位 9.036 ms，单轮最大 239.752 ms。禁网 CLI 中位 6.648 ms，最大 821.967 ms。API 测量进程和 CLI 峰值 RSS 分别为 90156、89900 KiB。模型清单及权重 1570805 字节。单次测量含冷启动和机器调度影响，不主张速度改善。

## 边界验证

1. 运行 tests/test_decision_cg04.py 和 tests/test_decision_query_cg03.py。将对象名、别名、费用与耗时替换，按整数分和分钟独立相加。12 个现金和时间组合结论误差 0，核对 700 → 850 → 790 → 850 → 700。浏览器实测 700 → 850 → 700，另有局部结果、消歧、保存流程，外部请求为零。Web 协议测试 1 项，Apple 打包检查及离线 JS 3 项，移动端 84 项均通过。首次沙箱内 Chromium 和移动环回受限，改用授权回环环境复验。Swift、Apple SDK、签名、模拟器和真机均为 NOT_RUN。
2. 证据开发参照取八种事件的 0–3 长度序列，1+8+64+512=585。测试通过显式分情况独立判断，包含冲突、撤回、新代、失效、未接收及预测事件。按最后可见到达覆盖错 224 项，版本化投影 585/585 一致。此构造与任务所述 159 项错误的原实验数据不同，不作分数横比。两个版本 1 加一个版本 2 的 6 个排列均检测历史冲突，版本 2 都有效。另测身份冲突、到期边界、依赖循环、跨会话和未经确认高版本。日期测试包含闰日、非法日期、跨月跨年及截止当日。
3. 真实持久层 resource_for_reuse 经 _authorized 默认只读连接、BEGIN 和授权历史核对。没有观察到原调用写入资源。新路径先检查身份、协议、会话状态和修订，再调用资源核验。64 组自行构造的身份、版本、撤回、状态、例外、核验开关组合中，拒绝前调用 0，准入符合参照 64/64。正式撤回仍走旧修订例外并跳过复用读取。复跑 CG03 SQLite 故障回滚、过期、并发请求仅一次成功、释放和授权失效测试。
4. 跟踪复算 14500 → 13500 → 14500 分，见证 14000 分，分界加 500 与 501 分结论相反。两个入口逐轮插入假设再读取现实，原结果一致。签名冷恢复核验两笔到账和三次修订。曾发现只返回 session_instance 使原生回放无法定位 session_id，已补齐并保留探针。历史查询 1.0.0 回放保留原算法分支，1.1.0 试算仍受原签名备份保护，回放不恢复授权。
5. 独立验收时保留反例「如果主管批准，如果把乙方案的费用改成450人民币，那么甲方案和乙方案哪个更省钱？」和「假设多花70元」。未知批准资格或省略币种必须保持 UNKNOWN。另行改变对象次序、输入方言、日期与拒答顺序，检查答案和追问。未覆盖的风险包括错误识别转述范围、多目标机会成本、部分追问重复和实际设备兼容。Web 跟踪支出面板完成构建，浏览器端到端覆盖普通试算，双到账支出探针在认证 API 与禁网 CLI 执行。
