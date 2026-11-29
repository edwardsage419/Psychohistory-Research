# Psychohistory Platform v0.15 研发候选

基线为 Draft #69 的 `ac3aa899bed2648f809106fd285c807391becb41`。启动时远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，且与 Draft #68 的 `3a07b60f` 均为此候选的祖先。研发沿用 v3.2、11 月 28 日研究整合索引、11 月 29 日固定承诺和跨计划依赖研究。 [Draft #69](https://github.com/edwardsage419/Psychohistory-Research/pull/69) · [v3.2](../../../docs/PROJECT_WORKFLOW_REQUIREMENTS_V3_2_2026-11-25.md) · [研究整合索引](../../../research/decision_hub/2026-11-28-manual-research-integration-index.md)

## 研发成果

- **从原文预测跨度。** 字符级平均感知机对主体、属性、操作词、数量、转述人、时限、条件、否定与修订词等跨度做 BIO 联合解码。另有一套用数量左右原文特征拟合的关系分类器。候选能同存条件、转述、时间和不确定性。混合臂保留规则的数量边界和关系解释，用学习跨度补充角色与作用域。候选经原文偏移校验，显式用 SHA-256 启用，保留 `authority=NONE`。认证 Chromium 显示了同一数量的四种作用域。 [代码](../src/psychohistory/decision_sequence_language.py) · [Chromium 复现](../scripts/browser_v15.py)
- **账本变化后自动重算。** `ledger_schedule_language` 的 `track: true` 绑定到当日、本会话的核对摘要。明确归为计划外、且实际进入资金口径的现金修订触发精确重算。窗口、已占用时段、前置任务、费用和目标一起约束求解。认证 API 与禁用 socket 的 CLI 在同一情节得到可行、缺 5 元、再可行，现金预算依次为 60、50、56 元。现金归属不明、余额口径排除本次交易、系统日期或授权变化时暂停并撤下旧结果。支持停止跟踪。方法候选带研究出处与适用条件。324 个合成调度问题的 15,876 次复算与枚举一致。 [回执](v15_runtime.json) · [复算](../scripts/reproduce_v13_dependencies.py)
- **跨会话开放属性回读。** `recall_open_quantity` 从明确选择的本地决策最新保存修订中，按对象和属性回读已核对值。需要本地读取授权和本次明确确认，使用「查前次记录的青榆棚的保温层厚度」一类表达。结果保留原记录及修订，保持历史读回状态。撤回本地授权后拒绝查询。 [端到端测试](../tests/test_v15_open_recall.py)

## 竞争结果

| 开发对照 | 原合成关系精确 /1,152 | v0.14 复杂必需帧 /43 | 新组合作用域必需帧 /16 | 新多作用域全对 /10 |
| --- | ---: | ---: | ---: | ---: |
| 固定 v0.13 朴素贝叶斯 | 633 | 0 | 0 | 0 |
| v0.14 结构规则 | 1,044 | 21 | 5 | 1 |
| 固定 v0.14 混合 | 1,080 | 21 | 5 | 1 |
| 新纯学习序列 | 201 | 8 | 6 | 3 |
| 无重叠过滤的消融 | 789 | 20 | 9 | 5 |
| v0.15 原生混合 | 1,041 | 20 | 9 | 5 |

新开发集共 18 轮、16 个数量帧，其中 3 轮是无目标负例。v0.14 混合与 v0.15 原生混合相比，数量召回 14→15/16，主体 4→10/13，整轮精确 6→9/18，硬关系误提 2→0，硬关系漏检均为 1，额外锚点均为 4。原复杂集完整帧下降 1，硬关系漏检 2→4，方向反转 2→1，边界错误均为 1。重叠抑制修复了许多数字局部被当作第二个候选的错误，同时挡掉了新集的一个真实数量锚点。未经宿主约束的跨度替换臂在原复杂集得到 23/43，同时在新集产生两次硬关系误提。回执保留消融、源数据、表达族、情节、错误方向和主机耗时。 [语义回执](v15_sequence.json)

分解头用满量平衡训练复现了 897/1,152。仅使用原来的词面特征得 513，去掉词面后得 972，方向和边界错误归零，但带来 144 次非硬误提。提高原创样本权重从 3 到 8 后得 915，复杂必需帧从 13 增到 15。词面和训练分布会影响方向及边界，陈述资格仍需要单独建模。当前消融提供关联证据，尚未识别所有目标冲突和容量因素。 [分解消融](v15_factor_diagnosis.json)

中文句法从原文执行分词、词性推断与单根依存解码。500 句公共开发集上，最长词基线的词及 POS 完全吻合数为 9,040/12,665，词格为 9,524/12,665，整句词性 3→10。给定真实词和词性时，新依存解码为 6,506/12,665、完整树 6/500，v0.14 分别为 5,016 与 0/500。原文词格端到端为 3,707/12,665、完整树 0/500。两个开放词边界先验的词及 POS F1 均低于词格基线。

随后用字符起始词性和词内连续标签直接监督序列，沿用同一依存解码。导出模型的词及 POS 联合 F1 由词格的 69.3% 升至 81.0%，纯逐字符独立标签为 75.6%。原文预测的正确依存边 3,707→4,840/12,665，完整树 0→4/500。固定作者决策样例上，字符句法的词边界只容纳 70/93 个语义标注跨度，包括 13/16 个数量跨度。保留句法为显式研究入口，不用词边界排除原文语义候选。 [词格回执](v15_ud.json) · [字符句法回执](v15_ud_characters.json)

固定公开集及评分器复跑。修订链 0/10，数量和单位 10/23，硬义务 19/27，比较方向 7/10，条件 4/5，他人归属 4/4，明确未知 17/18，40/64 轮追问，未经确认触发完整筛查 0。开发证据支持组合数量候选和当日复算的局部增量，公开集、旧结构集和原文依存表现仍限制进一步接入。 [固定公开成绩](v15_fixed_public.json)

## 数据、资源与复算

训练含 84 条 v0.14 和 30 条 v0.15 项目原创虚构表达。18 条新作者开发数据按新情节提供组合跨度监督；原开发集继续参与对照。中文句法用已核验 UD Chinese GSD 2.17 的 3,997 句训练、500 句公共开发，模型遵循 CC BY-SA 4.0。另核对了 UD Chinese-HK 和 Chinese-CFL 的 v2.17 发布元数据，两库均为 CC BY-SA 4.0 且只提供测试分片，本轮未下载文本或用于拟合。没有再次尝试 MASSIVE。全部训练使用现有 Codex Cloud 的 2 核 CPU、8 GiB RAM 配额。语义训练与对照约 15 秒 CPU、峰值约 48 MiB，词格句法约 12 秒 CPU、峰值约 92 MiB，字符句法约 16 秒 CPU、峰值约 375 MiB。上述不含安装及完整回归。三组权重均从零拟合。独立保管数据和私人决策记录没有进入训练。研发使用已有资源，未购买或启动新增计费资源。 [语义训练](../data/v15_sequence_train.tsv) · [新开发数据](../data/v15_sequence_dev.tsv) · [公开语料署名](../models/V15_UD_ATTRIBUTION.md)

从 `platform/future_model` 执行下列复算。启用语义候选时用同一模型路径与 SHA-256 传给 `serve` 或 `decision-v09`。省略这两个参数使用宿主默认路径。句法输入文件按 [固定来源](../scripts/train_v14_ud.py) 获取。

```bash
export PYTHONPATH=src
out=$(mktemp -d)
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/train_v15_sequence.py --model "$out/semantic.json" --receipt "$out/semantic-report.json"
cmp "$model" "$out/semantic.json"
python scripts/diagnose_v14_factorization.py --output "$out/factor.json"
python scripts/train_v15_ud.py /path/to/pinned-ud-files --model "$out/ud.json" --receipt "$out/ud-report.json"
cmp models/v15_ud_zh.json "$out/ud.json"
# 用带 NumPy 2.3.5 的 Python 重训。独立推断入口只需 Python 标准库。
python scripts/compare_v15_ud_characters.py /path/to/pinned-ud-files --existing-model models/v15_ud_zh.json --model "$out/characters.json.gz" --receipt "$out/characters-report.json"
cmp models/v15_ud_characters.json.gz "$out/characters.json.gz"
printf '%s\n' '借展人說展期內費用大約三百元。' | python -S -m psychohistory.decision_syntax_characters models/v15_ud_characters.json.gz 61d50691a7d9aa11f1c66c1a7bdaa70b95d1ee0bd6e7c38a6e0494e13de0e33b
python scripts/verify_v15_runtime.py "$model" "$digest" --output "$out/runtime.json"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label v015 --summary-only --output "$out/public.json"
python scripts/browser_v15.py "$model" "$digest"
```

Python 开发回归 935 项及 11 个子测试通过。按文件排除两套独立保管入口，本轮另筛去两项。Web 构建、4 项协议测试、Chromium v0.15 和 v0.14 回读、移动 PWA 84 项及 Apple 离线 JavaScript 3 项通过。三组模型在同环境重训后逐字节相同。Linux 未执行 Apple SDK 构建和真机验收。

代码、三组权重及分析回执保留在叠加 Draft。尚缺开放事件的跨轮归属和同类多层范围、跨日执行状态、任务付款与未来承诺对账、跨会话对象合并、公开修订链、真实决策对话、Apple 原生移植和独立准入。此轮以混合候选的局部收益和端到端退步均已复算为研发检查点。当前监督无法将角色、作用域和执行义务安全地自动绑定到预算及长期计划。
