# CG09 研究资产消费表

[逐文件路径、摘要和复算](CG09_RESEARCH.json) 对应 main 6b7f92d9 的 research/decision_hub/2026-12-04- 下列文件名后缀（前缀与后缀直接相连，加 .md）。均为仓库内手动研究，沿原许可及署名边界使用，未取得额外再许可。六份内嵌 JS 原脚本已取得并执行，完整 JSON 逐对象相等。Node 24 只读脚本和本地 v15_sequence_zh.json，模型 SHA256 d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5。原作者 JS 中的模拟、重实现和固定参数边界保持不变。

|提交与文件后缀|原脚本复算与边界|消费位置和缺口|
|---|---|---|
|f31a1d0e ambiguous-revision-invariant-decision-claims|2304 模型，16128 支持集，歧义允许查询不变量|portfolio_language 的末态合取和按需问，未推断真实回答成本|
|d6ef5111 multi-revision-lineage-and-bounded-completion|12288 变体状态集合一致，258048 主张一致|事件依赖和上限，未覆盖所有中文省略和跨分支回指|
|ea33c53f compositional-revision-token-lattice|6048 单输入、1344 链与参照一致|分句跨度保留和 Frontier，实际入口未枚举所有切分|
|d711039b native-proposal-profile-and-joint-coverage|18144 查询一致，弱 top1 错误定论1642，模拟生产者|授权代次、禁止仅据单一路径写入，原生模型不以此算验收|
|ba060490 real-weight-sequence-component-replay|24 例无约束数量精确7，全角色精确0|compare_cg09 实测已冻结 fusion，数量边界不能确认所有权|
|6b7f92d9 contextual-role-lattice-weighted-diagnostic|正例26 中角色集合精确21，负控20 未知|类型位置和上下文约束，未直接部署研究评分器|

其他来源以 [CG08 消费表](CG08_ASSETS.md) 和 [交接](CG08_HANDOFF.md) 为准，版本 624ba06c。五轨最新独立原包未取得，仓库、已附资料及 Drive 定向文件名检索未补齐。下表的 NOT_OBTAINED 表示原脚本或原独立交接未取得，不推断不存在。

|来源及取得情况|结论、使用与本轮证据|缺口|
|---|---|---|
|N20261213_DYNAMIC_FRONTIER / CACHE_INTEGRITY，原路径 NOT_OBTAINED|frontier.py 会话签名词法缓存，compare_cg09 两次一致，72 命中72 未命中|没有完整增量求解图|
|T.PartialAnswer.SharedChannel.v0.2，原路径 NOT_OBTAINED|沿用 goal_stop 的查询局部原则，开发末轮3个需问均问，一致时免问|原通道未重跑，用户参数未知|
|D20261213_FAMILY_COLLISION_36，原路径 NOT_OBTAINED|沿用 scripts/research_cg08.py 已公开的结构碰撞警示，按修订机制列组|本轮未重跑 UD。共享上下文不能独立计泛化|
|M 事务研究，独立原路径 NOT_OBTAINED|tests/test_cg08.py 的恢复、授权和竞争写入回归，test_cg09 的观察更正及依赖失效|未覆盖跨设备并发与所有中断点|
|长期资源 CR08/09，已取得 src/psychohistory/horizon.py、joint_plan.py、plan_rules.py、decision_joint_schedule.py|复用整数期与费用规则，独立穷举288和补充768组无差，旧排程保留|未证明一般多资源最优和真实收益|

项目规程沿用 AGENTS.md、v3.2 和同步规程。所附 2026-11-15 架构交接作历史来源，不扩展权限。R073、PESEN v0.1、独立留出与历史证据不变。
