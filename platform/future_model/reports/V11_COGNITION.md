# Psychohistory Platform v0.11 自主认知与推理候选

工程基线为 Draft #65 提交 `b970c3838aba2101b87baca816a9f9b67d0aa7a6`，包含启动时最新 main `d6af022370b511167aa18c0b6cc0259f73b3380a`。沿用 v3.2、冻结科研资产及独立验收边界。近期研究索引、显式历史沿用、相关区间和跨计划依赖用于接口与实验设计。#65 的候选报告是可取得的工程交接，未定位到更新的唯一交接。 [v3.2](../../../docs/PROJECT_WORKFLOW_REQUIREMENTS_V3_2_2026-11-25.md) · [近期研究索引](../../../research/decision_hub/2026-11-28-manual-research-integration-index.md) · [跨计划依赖](../../../research/decision_hub/2026-11-29-cross-plan-factor-dependency-replan.md)

## 实现

- 数量先合成为带原文跨度的标量、区间或复合量，再判断量纲、周期、币种和模型适用条件。单位换算采用精确有理数。通勤、步行、等候、运输距离、包裹重量和比率共用投影与 C028。未注册属性可保留名称、关系和数值供核对。
- 对话保存明确的方案顺序及其生效跨度。确定的更正继承原证据的单位、收入税务口径及严格比较。用户核对后沿同一账本更正或撤回，并重新计算。歧义、量纲不符和未核对的更改可使受影响的旧测量暂不可用。后一个更改使此前待核对提议失效；已确认的历史仍保留。可在会话回执检查纠正、撤回及舍弃理解的账本标识。
- 条件求值将带作用域的比较组成 AND、OR、NOT 和分支。在给定联合支持上按阈值分区精确枚举。缺少数据时可证明在整个外部范围内成立的结论，相关性缺失时保持未知。先验假设、转述及不合时期的材料不会补充现实依据。条件求值是局部检查，正式筛查沿用原确认门槛。
- 明确同时进行的多个计划可依据同一账本汇总共同时间。周总量用 C028 检查余量闭区间，精确的单日数据可进入现有调度器。容量上限是单侧信息。示例中，经核对的学习时长修改将工作通勤、家庭与学习的共同时间余量由 −60 分钟改为 0 分钟，原工资筛查结果保持一致。
- 本地知识发现从请求中的语义角色组合提出六个登记方法，并展示来源与适用边界。已核对的命名情景区间可进入既有 C030。作者情节复算两方案最坏后悔值的外界分别为 [5,8] 和 [2,5]，边界接触时保留严格排序未决。没有推断情景概率。

## 同条件比较

固定公开开发集使用原评分器、原语料与原传输协议，共 32 情节、64 轮和 167 个标注。

| 维度 | 固定 v0.10 | v0.11 |
| --- | ---: | ---: |
| 数值与单位同时正确 | 9/23 | 10/23 |
| 硬义务锚定 | 19/27 | 19/27 |
| 比较方向 | 7/10 | 7/10 |
| 条件保留 | 4/5 | 4/5 |
| 他人主体 | 4/4 | 4/4 |
| 账本修订链 | 0/10 | 0/10 |
| 明确未知保留 | 17/18 | 17/18 |
| 出现单个问号的轮次 | 40/64 | 40/64 |
| 未经确认的全量分析、意外筛查、误标确定事实 | 0 / 0 / 0 | 0 / 0 / 0 |

- 原 23 个作者开发情节在认证 API 与断网 CLI 中均为 23/23。另有五个作者跨轮情节，固定 v0.10 完整通过 0/5，候选在认证 API 与断网 CLI 中均通过 5/5。13 个子检查由 2/13 到 13/13，涵盖主客体绑定、更正、撤回、无效旧结果、跨轮时段及共同资源。
- 作者数量迁移实验为 v0.10 8/17、首个类型化值对照 6/17、候选 17/17。作者方法发现实验的完整方法集合为 v0.10 10/28、无作用域词包 17/28、候选 25/28，误提分别为 1、8、0。
- 条件实验的 108 个区间矩形及 45 个联合支持集与作者参照计算一致。中点对照有 33 处分歧，笛卡尔放宽有 6 处。48 个共同时间情节与独立枚举一致；逐计划筛查及中点对照分别过度判为可行 21 次与 15 次。
- Linux x86_64、Python 3.12.14 同机串行复算。固定公开集 ASGI 启动及续轮中位数 6.234 → 6.315 ms，进程峰值 RSS 67,592 → 68,128 KiB。作者跨轮 API 中位数 7.681 → 9.034 ms，候选 CLI 6.577 ms，峰值 RSS 54,740 KiB。CLI 复算期间拒绝全部 socket 操作。

Python 全量通过 885 项及 11 个子测试，标准库核心、Web 构建与 4 项协议检查、Chromium 156 真实交互、移动 PWA 84 项及 Apple 离线 JavaScript 3 项通过。Chromium 核对了自然语言更正、图表重算、过时请求拒绝和共同时间冲突展示。

## 边界

公开集的修订案例多数涉及开放对象、时间有效范围、评估对象切换或权限变更。候选修订只覆盖可唯一绑定的账本证据及部分明确撤回，公开集在该维度仍未改善。开放指代、任意重定规则生效期、跨会话自动关联及通用长期联合规划仍待推进。周总量能判断共享预算，单日可排程还需要容量、时点及任务可拆分依据。真实 ECB 公共数据刷新返回 `NETWORK_UNAVAILABLE`，离线空缓存如实显示不可用。独立留出、真实用户及实体 Mac/iPhone 待验收。持续学习现阶段积累指定用途的更正信号及竞争复算，未执行训练或拟合。

## 运行与复算

从 `platform/future_model` 运行。默认 Web、`/api/v9/decisions` 与 `decision-v09` JSON lines 共享引擎，认知版本通过状态接口返回 `0.11.0`。固定候选可用独立检出复算，回退用原基线和已有备份。

```bash
ph_python=${PH_VENV:-.venv}/bin/python
v010=/workspace/psychohistory-v010-baseline
bash scripts/run.sh --data /workspace/psychohistory-data serve --port 8765
"$ph_python" scripts/evaluate_v07_public.py --checkout "$v010" --prefix /api/v9/decisions --label v010 --output /tmp/ph-v010.json
"$ph_python" scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label v011 --output /tmp/ph-v011.json
"$ph_python" scripts/evaluate_v11_continuity.py --checkout "$v010" --output /tmp/ph-v010-continuity.json
"$ph_python" scripts/evaluate_v11_continuity.py --output /tmp/ph-v011-continuity.json
"$ph_python" scripts/evaluate_v11_continuity.py --offline-cli --output /tmp/ph-v011-offline.json
"$ph_python" scripts/evaluate_v11_quantity_transfer.py --checkout "$v010"
"$ph_python" scripts/evaluate_v11_quantity_transfer.py
"$ph_python" scripts/evaluate_v11_knowledge.py --checkout "$v010"
"$ph_python" scripts/evaluate_v11_knowledge.py
"$ph_python" scripts/browser_v11.py
bash scripts/verify.sh
```
