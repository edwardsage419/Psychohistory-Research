# 消费索引（相对 platform/future_model）
版本锁定 1f993fe5。下表为需求检索，不能将已有实验当作本轮证明。
|轨|入口或回执|边界与消费者|
|---|---|---|
|CR01|reports/cr01_crosswoz_spans.json|语料跨度不证明角色，开发不用作真实用户事实|
|CR02|cr02_graph_edges.json|有边不等于有依据，推理要求来源|
|CR03|cr03_assertion_models.json|断言候选不直接授权|
|CR04|cr04_revision_trace.json|条件取消、计数更正不可跨作用域，计划重放分层|
|CR05|cr05_financial_context.json|币种、否定及转述未定则阻断|
|CR06|decision_syntax_zh.py|依存候选不能确认实体，优先显式参数|
|CR07|cr07_event_identity.json|同名非同一，复用会话实例和审计|
|CR08|cr08_payment_identity.json|到账试算与真实付款分离，保留原滚动排程|
|CR09|cr09_nested_policy.json|条件未知不启动现实调度|
|CR10|cr10_feedback_methods.json|观察误差不外推偏好|
|CR11|CR11_OFFLINE_HOST.md|原协议降级，只复算本机|
|CR12|CR12_FROZEN_CANDIDATES.md|原冻结失败例保留，另跑 CG06|
|CG02–03|CG03_INTEGRATION.md 六份移植来源表、verify_cg03.py|复用原生通道和来源核验，旧部分结果不能授权|
|CG04|decision_event_projection.py、decision_records.py|真实账本保持原门控，不混入假设|
|CG05|cognition.py、decision_query.py|原单周期 C028 与新多对象共同筛选分流，模型无已证增益|
|R 系列及方法库|decision_knowledge.py MANIFEST_PATH|检索命中不代表计算许可，未引入待准入经验系数|

## 手动研究接口
按 CG03_INTEGRATION 来源表追踪。f31a1d0e 的局部不变量用于分离未知情景与现实，d6ef5111 启发修订定位，ea33c53f 对应名称、词汇和属性候选，d711039b 对应原生主机授权分离。ba060490 和 6b7f92d9 对应模型格及上下文基线，仍保留旧评分入口，无新增权重。以上为契约复用，并非六份代码另行移植。CG03 移植历史为 848df93c、8ee82f82、8c90b77c、212f000f、eec7b88b、385feb17。

## 实际调用图
v9 decision_conversation → decision_query.replay → joint_plan.evaluate → plan_language.readings、CG04 decision_event_projection.project、plan_rules.derive 与 calculate。CG05 的 cognitive_rules.CARDS 沿用旧入口，C028 判断闭区间，不能当成任务子集优化。新卡用字段标识生产者，旧卡按关键词检索，未自动互换。真实付款、预留、滚动排程与长期偏好仍经原主机。CR 的 JSON 是回执而非库。CR11、CR12 报告在 reports，Python 文件在 src/psychohistory。对 R 系列没有逐项审计，未接入经验参数或改变 R073、PESEN 结论。
