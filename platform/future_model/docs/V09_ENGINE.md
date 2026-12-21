# Psychohistory Platform v0.9

## 设计与工程基线

候选继承 Draft #63 的 `734686980b19da9291bdd08b67d4e2519c011acf`，并纳入启动时核实的主线 `3e30beb3f0c13ae3864d015af3302d99625469cf` 及开发期间新增的 `32ce3c01564d0340f606b24b8d235bb7fe6310e5`。以 v3.2 与 11 月 29 日的集成提案、原生边界审计和历史携带报告为依据。原有研究资产的证据等级及冻结协议沿用主线版本。

共享服务继续管理原文、确认、修订和计算。原文语言候选经语义义务和用户确认进入数学注册表。跨轮复用从同一证据账本解析引用。联合条件策略在独立描述性权限下计算。公开事实更新使用固定公开来源，结果保留来源、时间和用途边界。Apple 客户端通过共享协议访问完整引擎，设备内路径复用已有可移植数学代码。

## 实施与验收

- 运行 v0.8 基线及公开开发集。复现极性、守卫范围、主体与修订问题，测试同一原生入口上的结果。
- 扩展现有证据账本和资源计算，核对硬门、结果版本、历史与当前的作用域。以独立算法复算条件策略。
- 接通公开事实缓存和本地工作台，验证拔网、时效、更新失败和来源撤回。
- 留存当前实例绑定的传输协议，提供 v0.9 默认工作台、CLI 和原生接入。运行历史兼容、构建、浏览器及可用设备验证。
- 区分开发集、数值复算、独立留出、真实用户及实体设备证据，记录尚待验证的门槛。

## 启动与使用

在 `platform/future_model/` 中运行，要求 Python 3.12 和 Node.js 24。为候选选择一个独立本地数据目录。

```bash
bash scripts/install.sh
bash scripts/verify.sh
bash scripts/run.sh --data "$PWD/.data/v09" serve --port 8765
```

打开 `http://127.0.0.1:8765/`。在本机读取数据目录下的 `token` 并连接。在首次输入中可说明方案、底线与已知的数值，例如「预算不要超过3000元。A：费用3200元。B：费用2800元。」核对界面显示原文及数字方向。确认目的和底线后，同一修订会显示比较。输入更新后重新核对，或在高级输入中编辑情景。仅有局部依据时，界面显示受限结果并保留关键未知。

- **现金与工时**。在「共同资源与进度」核对当日余额、预留金额及各方案尚需支付的费用。金额支持至多 8 位小数。两个计划可同时进行且费用互不重叠时，可直接核算共同余量。复杂的同笔共享付款、时间分配、实际支出以及信息费用通过版本化 API 和高级资源合同表达。
- **历史与复用**。在「本地记录与隐私」授权保存，保存已确认证据和比较。在另一个会话打开一条有资源记录的决策，选择「授权并用于本次决策」。导入共享快照后可核对新方案的费用和工时。再次打开原记录可撤回复用授权，撤回会关闭依赖它的计算会话。当前余额的过期口径会显示待核对。原记录可继续回看、导出或删除。
- **条件和修订**。数值语义使用统一的极性与比较方向。无法匹配的条件及主体维持待核对。直接修订时需选择被替换的依据。高级输入与审计提供「停止使用此依据」和有限的按月历史条件沿用。
- **公开汇率**。可读取本地缓存，或主动请求欧洲中央银行的 EUR/USD 日参考价。该请求仅携带固定公开来源参数。结果显示日期、版本、时效、原始文档摘要和离线缓存状态，供人工参考。
- **原生应用**。打开 `platform/apple/Psychohistory.xcodeproj`。设备内模式适合有限的中文预算和时间问题。复杂会话采用同一台 Mac 上的共享引擎或用户配置的专用 HTTPS 服务。具体构建方式、数据操作与验证范围见 [Apple 说明](../../apple/README.md)。

## 可复算的接口

`/api/v9/decisions/status` 与 `/api/v9/decisions/capabilities` 需要本地 Bearer 令牌。会话请求沿用 `0.8.0` 线协议。修改必须带服务端分配的 `session_id`、`session_instance` 和当前 `revision`，开始请求可带 `cancel_nonce`。旧版 `/api/v8/decisions` 和 Web 入口 `/?workflow=v08` 仍可使用。

```bash
printf '%s\n' '{"operation":"capabilities","data":{}}' \
  '{"operation":"start","data":{"question":"预算别超过3000元。A：费用3200元。B：费用2800元。"}}' \
  | bash scripts/run.sh --data "$PWD/.data/v09-cli" decision-v09
```

- `confirm`、`turn`、`analyze` 与 `update_resources` 共享同一修订。Web 和 CLI 采用同一投影、方法注册表和底线计算。
- `joint_resources` 依据确认的费用标识、预计付款日与共享任务，核算同时计划。相同已核对的义务只计一次。
- `conditional_policy` 需要当前资源快照与结构化、明示完整的有限联合情景。绑定首末两个工作时隙、必做和选做目标、同一账本的已付款、相关到账和信息获取选项，求最坏现金及可保证任务的 Pareto 前沿，并比较禁止付费提问的基线。第一阶段选择仅用第一阶段可见的信息。回执的 `authority` 为 `NONE`，研究准入状态为 `NOT_ADMITTED`。 [请求示例及精确复算](../tests/test_v09_conditional_policy.py)
- `public-facts` 显示固定来源，`public-facts/cached` 只读本地，`public-facts/refresh` 要求 `allow_network: true`，`public-facts/withdraw` 要求 `confirmed: true`。这条参考价不具备个人决策参数授权。另有原子票据核验合同供已获资格的来源使用。
- `resource-grant` 与 `resource-revoke` 处理独立的复用授权。导出和恢复遵循原有本机授权账本和数据版本。
- 事前结果和后来发生的行动分别记录。反馈实验独立冻结预测和样本，保留未选方案的反事实未知。相关接口与候选结果保持隔离。

## 研究来源与验收记录

研究阶段的执行结果与工程证据分别保存在原报告和 v0.9 验收页。[工程验收](../reports/V09_ACCEPTANCE.md)

- 确认、修订、资源和反馈的接入及资格边界。[集成与验收提案](../../../research/decision_hub/2026-11-29-integrated-engine-acceptance-proposal.md) · [修订账本与反馈生命周期](../../../research/decision_hub/2026-11-29-integrated-revision-ledger-policy-feedback-lifecycle.md) · [原生接口迁移审查](../../../research/decision_hub/2026-11-29-v08-native-interface-migration-audit.md)
- 比较极性、条件守卫、历史期间及显式沿用。[极性至数学的原生复现](../../../research/decision_hub/2026-11-29-native-polarity-to-math-reachability.md) · [有限条件组合复算](../../../research/decision_hub/2026-11-29-conditional-relation-candidate-evaluation.md) · [历史引用及沿用](../../../research/decision_hub/2026-11-29-historical-reference-explicit-carry-forward.md)
- 联合世界和付费信息的适用范围。[合格参数与条件策略](../../../research/decision_hub/2026-11-29-qualified-parameter-conditional-policy-bridge.md) · [成本有界的主动追问](../../../research/decision_hub/2026-11-29-cost-bounded-adaptive-commitment-clarification.md)

- 滚动后缀缓存的固定研究复算覆盖 4,608 项合成状态，弱键发生 495 次错误放行。v0.9 的策略搜索在单次请求内缓存，跨修订重新绑定当前证据并发布新的描述性回执。 [滚动后缀缓存研究](../../../research/decision_hub/2026-11-29-rolling-suffix-dependency-cache.md)
