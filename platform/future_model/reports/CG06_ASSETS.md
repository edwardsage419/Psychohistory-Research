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
