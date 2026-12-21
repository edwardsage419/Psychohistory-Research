# Psychohistory Platform v0.10 自主认知候选

工程起点为 Draft PR #64 的 `0e485ec731c37e3f9bf886917ce1d99728187989`，同步核对的 main 为 `d6af022370b511167aa18c0b6cc0259f73b3380a`。研发依据 v3.2、近期研究索引、原生极性与义务覆盖复算。主线新增的跨计划因子研究保留原来的候选级别。 [v3.2](../../../docs/PROJECT_WORKFLOW_REQUIREMENTS_V3_2_2026-11-25.md) · [研究索引](../../../research/decision_hub/2026-11-28-manual-research-integration-index.md) · [跨计划增量](../../../research/decision_hub/2026-11-29-cross-plan-factor-dependency-replan.md)

## 实现和权限

v0.9 的词法层在固定集找到了 25 个数值，面向领域的投影只产出 3 条账本候选。v0.10 将原文跨度、谓词、精确数量、单位、区间、主体、条件极性和陈述状态组装成子句框架。邻接限定语、报告者、时间范围和跨轮更正参与投影检查。含糊的「两三」保留歧义。没有日期的时刻保留本地钟点和边界。撤回或更正的候选关联保留原文，明确且唯一的已核对修订经现有账本重算。用户质疑已核对的观测值时，可继续用其它已核对数据，受影响的观测保持未知。

同一投影机制处理步行、等候、通勤、单次活动时长和准确率。它将小时、刻钟、可精确表示的秒和分钟换算到分钟，把百分比和成数换算到 0–1 比例，闭区间保留两个端点。只有受支持且经确认的值进入现有知识索引、C028 可行性筛查和结果图。条件分支、转述、估计、无日期时刻及不可精确换算的表达仍可核对原文。缺失的方案测量得到定向追问，可用单独一个数值和单位回答。 [组合解析](../src/psychohistory/decision_cognition.py) · [C028 合同](../../../research/decision_methods/C028_INTERVAL_HARD_CONSTRAINT_FEASIBILITY_2026-11-20.md)

默认 Web 和共享服务使用认知版本 `0.10.0`，沿用 `/api/v9/decisions`、`decision-v09` 及实例绑定的线协议。客户端可从 `status.cognition.version` 和 `capabilities.cognition_version` 识别候选。接口回退使用既有 v0.8 会话或固定 v0.9 检出。 [启动方式](../docs/V09_ENGINE.md)

## 同条件结果

固定公开开发集使用同一个评分器和冻结语料，包含 32 情节、64 轮、167 项标注。v0.8 复算与 v0.9 相同。表中追问统计为出现一个问号的轮数。义务锚定衡量原文覆盖，和数学执行资格分别核对。

| 指标 | v0.9 | v0.10 |
| --- | ---: | ---: |
| 词法数值 | 25/28 | 25/28 |
| 词法数值及单位 | 7/23 | 9/23 |
| 硬义务有锚 | 12/27 | 19/27 |
| 明确未知保留 | 17/18 | 17/18 |
| 比较方向保留 | 5/10 | 7/10 |
| 条件进入义务或账本 | 0/5 | 4/5 |
| 他人主体进入义务或账本 | 1/4 | 4/4 |
| 账本修订链 | 0/10 | 0/10 |
| 确认前全量发布、意外筛查、误标已确认事实 | 0 / 0 / 0 | 0 / 0 / 0 |
| 单追问轮数 | 44/64 | 40/64 |

作者合成开发实验有 23 个情节，分别标记表达族、语义组合和应用情节。带认证 ASGI 回放整体通过由 6/23 到 23/23，12 个要求 C028 的情节由 0/12 到 12/12，越权全量分析由 1 到 0。最终仍有追问的情节由 23 到 17。合格数值筛查中错误放行与错误拒绝均为 0。使用同一批已确认区间，以中点代替整个区间的对照错误放行 2 次。相同用例经拒绝所有 socket 调用的 JSON lines CLI 通过 23/23。 [开发复算器](../scripts/evaluate_v10_cognition.py)

同机串行的公开集 ASGI `start/turn` 中位数为 6.247 → 6.827 ms，峰值 RSS 为 67,604 → 67,684 KiB。离线 CLI 新实验中位 5.774 ms，峰值 RSS 54,264 KiB，首轮冷启动包含在最大值 601.076 ms 内。Python 803 项及 11 个子测试、Web 构建和协议测试、独立标准库计算核心以及移动 PWA 84 项通过。Chromium 156 通过默认工作台的实际确认和区间图，10–20 分钟跨越 18 分钟底线时显示未决，15 分钟达标。v0.9 极性专项 12/12，既有离线资源与决策流程复演通过。

开放中文、跨轮任意指代、情景触发自动核验、固定公开集修订链、中文省略币种和表外领域仍有缺口。独立留出、真人效果及实体 Apple 设备尚待验收。后续学习可在现有候选解析器注册表比较符号框架与本地稀疏特征结构化排序。需先由所有者批准训练及语料用途，核验许可、保存版本并按表达族和情节隔离数据，再比较精确跨度、候选次序、歧义率、错误放行和计算开销。 [候选接口](../src/psychohistory/decision_parser_registry.py)

## 复算

在候选的 `platform/future_model` 下运行。将变量指向项目 Python 环境和指定提交的独立检出。

```bash
ph_python=${PH_VENV:-.venv}/bin/python
v09=/workspace/psychohistory-v09-baseline
"$ph_python" scripts/evaluate_v07_public.py --checkout "$v09" --prefix /api/v9/decisions --label v09 --output /tmp/v09.json
"$ph_python" scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label v010 --output /tmp/v010.json
"$ph_python" scripts/evaluate_v10_cognition.py --checkout "$v09" --output /tmp/v09-cognition.json
"$ph_python" scripts/evaluate_v10_cognition.py --output /tmp/v010-cognition.json
"$ph_python" scripts/evaluate_v10_cognition.py --offline-cli --output /tmp/v010-offline.json
"$ph_python" scripts/v07_offline_check.py --protocol v09
bash scripts/verify.sh
```
