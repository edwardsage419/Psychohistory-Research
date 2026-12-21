# 候选产品接口合同：任务身份与资金时间联合承诺
PREPARATION_ONLY / NOT_ADMITTED。开发与独立评价隔离。

用户路径：普通白话输入两个可能共享准备事项的计划。已知共享经济身份和事实时同时试算；不知时最少必要追问“这两项准备工作是同一件事吗？”、“这是同一笔可用资金吗？”。仅在确实影响结论时提问；可独立计算的其他结果保留。相同名称、金额、时间、相似文本及模型预测不能自动证明同一身份。对真正不同的任务、不清楚的身份及资源类型冲突保留区别。该句为交互建议，不是已实现的开放语义解析。

1. 实体键：owner scope, entity kind, canonical ID, source namespace, external identity, evidence version, consent generation。账户与日历 separate kind。稳定ID不可随名称变化；撤回与删除按正式隐私协议，历史投影、真实事件与审计需要定义安全删除和备份恢复。
2. 计划：plan_id, plan_revision, local option ID, stable task ID, task revision, explicit dependency version closure, originating evidence receipt。局部选项修订不得隐式迁移实际完成。允许明确区别的新任务与明确校正流程；保留相互排斥候选。依赖边只包含有证据的明确关系。循环、未知、冲突返回 UNKNOWN。
3. 实际完成：actual event ID, occurred_at, recorded_at, subject, evidence, task version, predecessor state, observation revision, resource basis, supersedes, authorization。冻结预测与观察独立；反馈只能用实际已观察结果。区分预计、计划占用、实际已用、已反映于对账余额/占用基准；未知不可按0。实际更正可改变供以后试算的状态，不能改变历史预测。
4. 联合求解：资源和任务按确认 canonical ID 去重。真实可用余额扣除保留资金、已承诺、不重复实际；未到账/假设/未确认输入不进入现实。时间按明示日期、时区和连续块可用性，与时间量区别；派发可拆分任务和连续块任务到适当经过验证的方法。依赖必须已观察完成或由同一可行候选中先行排定。成本、时间和依赖分别判定，返回未满足理由、实际可复算见证及未知。求解目标和用户偏好需明示，不能自拟人生评分。
5. 事务：同一 owner 与本地数据授权下检查 source identity, plan revision, dependency fingerprint, pool basis, capacity, reserved obligation identity, resource generation, actual reconciliation state, readback digest。任一不符整体回滚；所有 identity 和 resource 记录同一 atomic transaction。跨 bundle 同一任务和外部交易身份不得再次占用；不能通过分开计划记录绕过。取消或变更只有当已使用量核对后可以释放对应未用承诺。严格禁止将 PF6 只读试算当成可提交凭据。
6. 评价合同建议（适用未来完整版本，须所有者授权；V 独立评价保管）：原生语言→可信参数→这种/不同/未知身份→联合求解→结果只读→用户确认→本地原子写入→跨会话读取→依赖/资源修订→实际反馈/撤回/删除→复算。覆盖三产品场景，分别至少20个隔离任务总计60；有用覆盖率>=70%，硬约束错误放行0，必要追问中位数<=1。公开开发资产不得移入独立留出。保留失败、未知、拒绝、无法运行全部分母。严格的负控：PF4同一外部来源不同 native event ID；PF5跨原生记录同一账户；PF6跨修订同一option与共享前驱；不同同名任务；重复或撤回授权；先决完成、日历冲突及重算；跨并发事务竞态/故障回滚；真实结果与冻结预测独立。
7. 比较：当前 CG11、简单的分别试算基线（标明共享需求被重复计数或被重复出售的风险）、可运行专业工具或普通 AI 在相同数据和预算下比较。真实真机、独立评价、协议安全、实际长期效果分别报告。无法取得独立数据或真机不要冒充。零新增费用。未经所有者授权不安排完整版本、合并、部署、训练。 
