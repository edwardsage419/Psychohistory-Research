# 工程验证

工程冻结 09812eb8，评价先行 a75d952b。原始分层记录见 [CG11_RESULTS](CG11_RESULTS.json)。本轮只做作者工程验证。

## 公开回归与挑战

CG10_PUBLIC 的 summary、corpora、source_candidate_anchors、confirmation_outcomes 与本轮逐块全等。硬义务 26/27，未确认分析 0，错误确认匹配 0，仍有 3 个无依据或有歧义的账本锚。旧严格诊断 21/24，失败保存在 strict.rows。CG10 四项开发计算仍正确，旧完整结构仍为 0/4。

|独立指标|观察|归因|
|---|---|---|
|历史实际链接代理|4/10，未达 8|旧新增 claims 口径；候选边不能证明唯一前件，撤回许可时关闭派生路径|
|数值、数值与单位|25/28、12/23，未达 20|11 个单位失败均需 CNY，原文没有足够币种证据。三处零并非原文数字|
|原生、CG10 提议、新增有效试算端点|0/28、13/28、0/28|公开集没有完整落入新文法的问题。单个时长不够形成容量与消耗，无法由口语金额推断币种|
|新结构|4/4 可答结构，旧口径不变|明确主体假设、单窗口和固定角色下的局部验证，无法证明开放域语义|

## 冻结诊断与竞争

API、禁用套接字的 CLI、Chromium 实际输入及结果面板分别答对 4/4、保留未知 6/6。十例账本隔离 10/10，错误放行 0。可答组原句跨度、角色、数量与单位、活动字段序列、候选包含和结构分别 4/4。两条改写的前后件 2/2。这里的跨度是分句，端点锚另由宿主校验。六个未知包括条件、转述、代词多解、无币种、区间跨界、撤回。区间未知仍给参数和差额。其他拒答不代表已理解关系。

|同一组输入|可答正确|未知保留|额外观察|
|---|---|---|---|
|恒未知|0/4|6/6|无试算|
|原规则 replay 的 @joint|0/4|6/6|旧入口无对应净额接口。开发前同一 API 缺 trial，也均未知|
|冻结统计|0/4|6/6|跨度 25/25，额外 0。无决策头，映射未知|
|符号宿主|4/4|6/6|预算、时间、退款共 9 个活动字段|
|混合|4/4|6/6|冻结跨度一致才允许输出，增量 0|

模型提供跨度，未提供独立角色、排序或答案。缺少名称上下文时“它”可指多个金额，明确名称后才能继承单位；量纲冲突和缺失币种均阻断。角色约束排除已付与容量混用。上述是机制和反例，未独立量化每个因素的因果贡献。对照计时含 tracemalloc，旧 replay、完整宿主、统计提议、额外一致性检查合计分别约 730、5124、783、0.082 ms，各自最大 Python 分配峰值 583748、14794948、146559、264 字节。计时覆盖层次不同，不可作为提速证据。模型加载不计入提议。CLI 峰值 60028 KiB。

## 独立参照和复算

- tests/test_cg11.py 枚举 216 种容量和两项费用，126 种时长区间。分别对照直接加法和区间内所有整数的可行集合。原文分句和角色按构造独立给定。并非完整文法所有输入的证明。
- 独立版本选择按实体排序后正向核对链；增量选择仍从头回溯。六种尾事件、24 个排列、两代共 288 组含重复，分别校验重放及增量的计划结果。保留 CG10 的 600 次前缀比较。不是所有状态的正确性证明。n 条记录正向排序上界 O(n log n)，额外空间 O(n)。直接计划重放按资源扫描，固定维度最坏二次。m 个字段、r 轮修订逐轮查找 O(mr)，单步多解输出最坏 O(m²)，已有提议图另计。
- 数学参照 288、768 组错误均 0。25 步截断例得 3，完整解 8，未证明截断最优。pytest 2921 passed，11 subtests passed，137.06 秒。Starlette TestClient 弃用警告 1 条。沙箱内 AnyIO 等待，沙箱外同云环境完成。Web 构建成功，Chromium 使用预装 Playwright 1.62.0。

在 platform/future_model 激活项目锁定环境，PYTHONPATH 包含 src 和 scripts，浏览器测试另需锁定浏览器包及系统 Chromium。依次运行下列命令。旧版本原生基线用 7e25cdb4 加冻结的 verify_cg11.py，脚本不改历史文件。

```sh
tail -6 reports/CG10_FREEZE.md | sha256sum -c -
python scripts/audit_cg11.py
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label CG11-v0.24 --output /tmp/public11.json
python scripts/proposals_cg10.py
python scripts/verify_cg05.py symbolic --diagnostic
python scripts/verify_cg10.py
python scripts/verify_cg11.py
python scripts/compare_cg11.py
python scripts/measure_cg09.py
python scripts/stress_cg09.py
npm --prefix web run build
python scripts/native_cg11.py
python -m pytest -q -p no:cacheprovider
```
