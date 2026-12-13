# CG07 消费清单

启动核对 main 6b7f92d93601041a60c8a62cc905e8c3be35a682、cg06-v019 7cfdcf96dd02ee0dfa77381900a71c7fdeb895f8、工程 292a5d25、协议 e5887b77。开放 #44–52、#54、#59–74。AGENTS、v3.2、科研同步规程、状态、队列以及 CG06_HANDOFF 为启动依据。历史 CR 路径与上游提交见 [CG06 清单](CG06_ASSETS.md) 和 [CG03 来源表](CG03_INTEGRATION.md)。

|来源|本轮实际消费和限制|
|---|---|
|CG02、CR01、CR03、CR05|decision_language._parts、_number、_lexical_candidates 与 decision_quantities.unit_scale、currency_unit 在新路径运行。保留引文、分组和开放属性。显式排除裸元、块的默认货币映射。CR 语料回执只作契约|
|CR02、CR04、CR07|原文资格、修订与事件身份的合同参考。decision_conversation 两条调用路径共用 _current_dialogue_sources。decision_event_projection 仍在旧联合和资金路径运行，新帧的来源事件为单独的会话回放|
|CR06|decision_syntax_zh.parse_syntax 和既有 v15_ud_zh.json 仅做 UD 公开诊断，不提供个人事实或默认裁决。未重新训练|
|CR08、CR09|CG03 原有分日排程编译、精确求解与 CG06 plan_language.condition、joint_plan.branches 直接运行。未覆盖任意滚动现金流|
|CR10、CR11、CR12|plan_rules 的绝对误差、原生离线 CLI、旧冻结诊断复算。反馈不进入训练；历史失败不移除|
|CG04|decision_records 的 SQLite 同意、恢复、审计、删除及显式编号比较。普通问题不创建跨会话绑定|
|CG05|cognition.attribute_joins 与 semantic_compiler 共用跨度归约。cognitive_rules.discover / dispatch、World、Value、Source 直接执行 C028，旧比较和区间入口保持|
|CG06|plan_language.LEXICON、joint_plan.valid、plan_rules.derive、calculate、Catalog 直接消费。机会成本只在各任务都有明确非负可加分值时计算。goal_stop.policy 用于相关回答复算|
|手动六项|按 CG03 的移植记录追溯。f31a1d0e 局部不变量、d6ef5111 修订定位、ea33c53f 词项及实体、d711039b 授权隔离为合同参考。ba060490 模型格、6b7f92d9 上下文保留原通道；没有重复移植或宣称六个独立运行库|
|N、D、T、M、V|当前分支与按指定名称检索的 Drive、Pages 未取得对应 N/D/T/M 原脚本。按题述合同做独立开发。D 分片经 CG04 已固定的公开文件复核。V 在真实代码中确认检查差异；合成异常行验证阻断，未证明真实入口能构造异常授权|

没有引入运行依赖、远程服务或外部模型。未访问独立验收题。保留 R073、PESEN v0.1、既有评分及研究结论。
