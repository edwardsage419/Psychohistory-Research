# 需求驱动消费表

版本定位以候选父提交 44f5793115ed92f7ec2da76b8d21d513a556a5b8 为准。上游原始路径与结论见 [CG07](CG07_ASSETS.md)、[CG06](CG06_ASSETS.md)、[CG05](CG05_INTEGRATION.md) 和 [六项移植](CG03_INTEGRATION.md)。不改变 R073、PESEN v0.1 及其他历史结论。

|来源与原边界|本轮消费|复核和剩余边界|
|---|---|---|
|CR01/03/05，CG02–05，跨度和断言不构成行动依据|decision_language 的分句、数字，decision_quantities 的单位换算，cognition.attribute_joins，plan_language.LEXICON 进入 semantic_compiler 与 semantic_proof|verify_cg07、verify_cg08、test_scopes。未知单位保持未知，未验证无限开放词汇|
|CR02/04/07，关系有方向，更正依赖作用域，同名不自动同一|decision_conversation 的来源回读、decision_query 的版本审计、joint_plan 编号、plan_rules.derive 闭包，日志显式关联|test_cross_plan、test_packed_edits、epoch_cg07。decision_event_projection 继续用于旧资金和联合路径，与日志还未合并成单个投影|
|CR06，CG04 的冻结依存候选只作诊断|ud_cg07 调用 decision_syntax_zh.parse_syntax，research_cg08 独立计算结构化族|测试与开发各500句，头跨度仍有限，未提升为决策裁决|
|CR08/09，原排程、确认现金与条件分支各有资格边界|decision_joint_schedule、decision_resources 和 joint_plan.branches 沿原入口回归。horizon 取 plan_rules.derive 和 calculate，新增跨月余额顺序与活跃依赖状态合并|test_optimum、test_split_and_opportunity、test_regret_with_timing。没有把假设到账写入真实账本，未直接调用旧 EDF 处理跨月可拆分任务|
|CR10，误差只适用于已观察事实|保留 decision_feedback、decision_records、plan_rules 的反馈与基线；continuity 记录事前分钟预测、观察修订与误差|test_baseline_and_concurrency、entities_cg08。候选无自动更新，未验证真实长期预测效果|
|CR11/12，原生主机与冻结候选分离|复用 verify_cg03 的 API、禁网 CLI 和 native_cg05 Web 通道，旧评分器逐一回放|native_cg07、native_cg08、64轮公开宿主，Mac 与 iPhone 未执行|
|CG04–07，经同意保存、隔离恢复和离线方法包|同一个 DecisionRecords 授权、事务与签名，版本化备份。C028 由 cognitive_rules.dispatch 执行，跨期机会成本由 Catalog.active 与 calculate 计算|test_combined_backup、test_crash_recovery、test_catalog_rollback_preserves_revocations。新增余额方法卡有公式与边界，未加入外部知识包更新链|
|六份手动来源 f31a1d0e、d6ef5111、ea33c53f、d711039b、ba060490、6b7f92d9|分别参考局部不变量、修订定位、词项实体、授权隔离、模型格、上下文角色。前四项体现在 edit_forest、来源事件、显式引用与授权测试。后两项保留旧通道|仅合同传承，未宣称六套源码重新运行，无新增训练|
|N20261213_DYNAMIC_FRONTIER / CACHE_INTEGRITY|独立会话词法单元实验，空元组、篡改、撤回、代次变更与重复修订|原型源码 NOT_OBTAINED，题述 plan/solve 反例 NOT_RUN，不能把本机实验当作原型确认|
|T.PartialAnswer.SharedChannel.v0.2|research_cg08 的独立整数枚举与 goal_stop.policy 精确停止比较，另保留 stop_cg07 的相关重复询问|八组共2824种策略，未设为个人行为参数|
|D20261213_FAMILY_COLLISION_36|从 [UD Chinese GSD r2.17](https://github.com/UniversalDependencies/UD_Chinese-GSD/tree/e0d85a020182e264d6384be2a59c0f4879a1cc35) 实取固定片并核对许可证，重算 NUM 结构|测试 blob 3b15be45a96edcb21736f220e73fdccade231ca5。Google、Mo Shen、Ryan McDonald、Dan Zeman、Peng Qi，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，[原署名](../models/V15_UD_ATTRIBUTION.md)。仅留聚合，无真实个人决策监督|
|M 事务研究|本地独立 SQLite 进程中断、并发写入、旧版本及撤权实验|只证明测试过的事务点。没有原工作流新增结论，未验证断电和所有交错|

检索范围包括候选树、远端分支名、Drive 文件名及可见 Pages 标题。按题述四个 N/T/D 名称未取得原脚本。UD 另取公开源，N/T/M 只报告独立实验。未尝试访问独立验收材料。
