# Psychohistory v0.9 工程验收

本页记录 Linux 上的开发回归、公开合成用例与数值复算。v0.8 对照为 Draft PR #63 的 `734686980b19da9291bdd08b67d4e2519c011acf`，从单独的干净分离工作树执行。v0.9 经 `/api/v9/decisions` 与 `decision-v09`，会话绑定线协议沿用 `0.8.0`。两个回放使用同一 Python 3.12.14 环境、固定输入和评分器。 [v0.8 候选](https://github.com/edwardsage419/Psychohistory-Research/pull/63) · [v0.9 引擎](../docs/V09_ENGINE.md)

## 自然语言与计算

固定公开开发集两边均覆盖 32 个合成情节、64 轮、167 项标注，逐项统计相同。数值和单位、条件、明确主体及修订链仍有缺口，G02 自主语义与 G05 交互门为 **PARTIAL**。标注在收到结果后送入评分器。 [v0.8 回执](v09/PUBLIC_DEVELOPMENT_V08_BASELINE.json) · [v0.9 回执](v09/PUBLIC_DEVELOPMENT.json)

| 固定指标 | v0.8 | v0.9 |
| --- | ---: | ---: |
| 词法数值 | 25/28 | 25/28 |
| 词法数值与单位同时符合 | 7/23 | 7/23 |
| 硬义务有锚 | 12/27 | 12/27 |
| 明确未知得以保留 | 17/18 | 17/18 |
| 比较方向得以保留 | 5/10 | 5/10 |
| 条件进入义务或账本 | 0/5 | 0/5 |
| 他人主体进入义务或账本 | 1/4 | 1/4 |
| 账本修订链 | 0/10 | 0/10 |
| 未确认全量分析、意外决定性筛查、误标已确认事实 | 0 / 0 / 0 | 0 / 0 / 0 |
| 显示一个追问、无追问 | 44 / 20 | 44 / 20 |

给定标注原文范围的纯 ASCII 数值匹配对照为 0/28。两版本保持 4/4 逐字条件守卫候选、4/4 他人归属候选与 7/10 修订操作候选。固定确认用例两边均有 9 项符合预期、1 项正确拒绝、5 项正确保持未知、2 项保守未知和 2 项有充足参照而仍未解析。 [评分器与基线](../scripts/evaluate_v07_public.py)

专项作者开发复算把已公开的“预算不要超过3000元”和“月薪不要低于3000元”带入完整服务，再加入严格与含等号对照、前后置条件、日历周期和软偏好。每个数值对照用明示的 2999、3000、3001，与简单整数比较逐一核对。一轮程序模拟确认选择会话提出的声明和方案，双方均无确认前全量发布。两个条件和一个不明确的日历范围在 v0.9 保留为待核义务，软偏好保留原文。 [公开极性缺陷](../../../research/decision_hub/2026-11-29-native-polarity-to-math-reachability.md) · [v0.8 专项回执](v09/POLARITY_V08_BASELINE.json) · [v0.9 专项回执](v09/POLARITY.json)

| 专项结果 | v0.8 | v0.9 |
| --- | ---: | ---: |
| 数值筛查与直接比较一致 | 6/12 | 12/12 |
| 错误接受、错误拒绝 | 2 / 4 | 0 / 0 |
| 保留条件与时间的明确未知 | 0/3 | 3/3 |
| 保留原文偏好并排除硬约束提议 | 0/1 | 1/1 |

## 离线、性能及跨端

两版本的实际 CLI 子进程均完成租金及停车合计、夜班证据区别、C029 无概率后悔计算、预测到账隔离、期限修订、旧修订与已结束会话拒绝，并为旧模型开关返回退役提示。现金与排程在两个独立会话中复算，各自使用同一组输入。每次从新工作区启动。Python 审计钩子拦截 socket 事件，套件先实际尝试创建 socket 核对阻断，再经 JSON lines 向子进程发送输入。 [v0.8 断网回执](v09/OFFLINE_CLI_V08_BASELINE.json) · [v0.9 断网回执](v09/OFFLINE_CLI.json)

| 单次本地串行测量 | v0.8 | v0.9 |
| --- | ---: | ---: |
| 进程内 ASGI `start/turn` 中位 / 最大，毫秒 | 6.228 / 296.482 | 6.828 / 264.999 |
| ASGI 进程峰值 RSS，KiB | 64,864 | 67,464 |
| CLI 启动至首个状态回复，毫秒 | 364.420 | 376.440 |
| CLI 后续请求中位 / 最大，毫秒 | 4.799 / 217.924 | 4.995 / 184.352 |
| CLI 子进程峰值 RSS，KiB | 52,556 | 54,388 |

Linux x86_64 的容器配额为 2 CPU、8 GiB。回执含请求原始样本及用户态、内核态 CPU 时间。单次开发机测量受并行工作与冷缓存影响。用户任务耗时和实体设备耗时为 **NOT_RUN**。 [ASGI 样本](v09/PUBLIC_DEVELOPMENT.json) · [CLI 样本](v09/OFFLINE_CLI.json)

| 工程检查 | 本次证据 |
| --- | --- |
| v0.8 基线 | 696 项 Python、11 个子测试，TypeScript/Vite 构建通过。一条既有 Starlette TestClient 弃用警告。 |
| v0.9 完整工程回归 | 785 项 Python、11 个子测试通过，耗时 39.03 秒，出现一条既有 Starlette TestClient 弃用警告。依赖一致性检查、TypeScript/Vite 构建、4 项 Web 协议 Node 测试和只用标准库的独立计算核心均通过。 |
| 本地 Web 与真实 HTTP | Chromium 156.0.8078.79 验证默认 v0.9、仍可选的 v0.8、实例及旧修订约束、退出清理、只读局部结果、区间图、精确预算、共同余量、保存资源的复用与撤回，以及离线参考读取。当前流程未产生环回之外的浏览器请求或页面脚本错误。v0.1 至 v0.5 的历史流程与 v0.7 跨领域对话复演通过。 [v0.9 回执](v09/BROWSER.json) · [v0.8 兼容回执](v09/BROWSER_V08_COMPAT.json) |
| 移动 PWA | 两版本各 84 项通过。各自 Python↔Node 25/25、Python↔Chromium 离线 25/25。v0.9 首轮的 8 个 IndexedDB 浏览器子检查均满足断言，清理临时目录时发生 `ENOTEMPTY`。同源码串行重跑的 84 项全部通过。 |
| Apple 协议与可移植离线包 | Linux Swift 6.2.1 的 6 项 XCTest 通过，其中包括通过候选兼容 v8 入口的真实环回 HTTP。Apple 项目元数据与 SwiftUI 源码完成静态解析。Node 的 3 项离线包测试及 JavaScriptCoreGTK 2.52.6 的离线生命周期探针通过。设备端离线草稿只在内存中，可显式导出明文结构化草稿，导入后重新核对确认。 [Apple 工程](../../apple/README.md) · [GTK 探针](../../apple/tests/jsc-smoke.js) |
| 既有组合复算 | v0.8 与 v0.9 的隔离组合各通过 1,024 项世界联接和 225 项模型比较的直接枚举。 [复算器](../scripts/v08_composition_replay.py) |
| 有限条件策略 | 35 项定向回归通过。160 项合成场景与逐世界列举、兼容路径联接和 1,440 项现金及目标阈值比较一致。原生 v0.9 API 测试当前及过期修订、可撤回的历史资源复用。输出权限为 `NONE`，限两期、最多四个联合世界及三个付费问题。 [枚举与入口用例](../tests/test_v09_conditional_policy.py) |
| 账本、跨期与反馈 | 29 项定向回归通过。覆盖原生撤回与重新确认、排除旧编辑快照复用、已付款保留及更正回执、获准导入的共用资源只读、精确历史引用及跨月歧义，以及固定预测对合格观察的反馈审核。历史延续仍限可复核的点值案例。 [定向用例](../tests/test_v09_ledger_feedback.py) |
| 公共参考资料 | 37 项定向测试通过，覆盖 ECB 适配器、精确字节及版本、过期、撤回、更新竞态、拒绝输入污染、独立参数资格及发布时重新验证。实际应用刷新返回 `NETWORK_UNAVAILABLE`，可控传输夹具通过；同一环境直取 HTTPS 返回代理 403，尚无官方源成功实时入库的记录。 [定向用例](../tests/test_v09_public_facts.py) · [ECB 参考源](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) |

## 独立验收与开放项

独立未见语料、真实用户的询问及用时、普通 ChatGPT 和专业工具的同条件比较、真实个人反馈的改进效果均为 **NOT_RUN**。实体 Mac/iPhone、Apple SDK 构建与签名、iOS 模拟器、设备发布、授权的跨设备同步均为 **NOT_RUN**。新条件策略的持久续算与真实进程故障注入仍开放。历史科研协议、证据等级与发布授权沿用既有治理。 [验收规范](../../../docs/PROJECT_WORKFLOW_REQUIREMENTS_V3_2_2026-11-25.md)

归档的滚动后缀依赖研究复做 4,608 项检验，弱键对照出现 495 次误放行。该缓存仍在研究阶段，原生证据依赖、结果见证和发布资格待验。 [研究报告](../../../research/decision_hub/2026-11-29-rolling-suffix-dependency-cache.md)

## 复算

从 `platform/future_model` 使用项目 Python 环境。将 `baseline` 指向上述提交的分离工作树。省略 `--summary-only` 可保留固定语料逐轮结果。

```bash
python_bin=${PH_VENV:-.venv}/bin/python
baseline=/workspace/psychohistory-v08-baseline
"$python_bin" scripts/evaluate_v07_public.py --checkout "$baseline" \
  --prefix /api/v8/decisions --label pr63-73468698-v08 --summary-only --output /tmp/v08-public.json
"$python_bin" scripts/evaluate_v07_public.py --prefix /api/v9/decisions \
  --label v09-candidate --summary-only --output /tmp/v09-public.json
"$python_bin" scripts/evaluate_v09_polarity.py --checkout "$baseline" --prefix /api/v8/decisions
"$python_bin" scripts/evaluate_v09_polarity.py
"$python_bin" scripts/v07_offline_check.py --checkout "$baseline" --protocol v08
"$python_bin" scripts/v07_offline_check.py --protocol v09
```
