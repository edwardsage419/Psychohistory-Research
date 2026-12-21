# 心理史学项目研究整合快照 2026-12-21

**状态：ARCHIVE_CANDIDATE_PARTIAL；科学准入：NOT_ADMITTED。** 这是截至本次核查可取得公开研发数据的整合归档，供所有者及后续 Codex/工作流读取。无需重新合并前序候选，不启动新版产品开发。

## 1. 固定基底

| 资产 | 固定位置及状态 |
|:--|:--|
| 正式主分支 | [main 6b7f92d93601](https://github.com/edwardsage419/Psychohistory-Research/tree/6b7f92d93601041a60c8a62cc905e8c3be35a682) |
| 最新工程候选 | [v0.24 CG11，9b2695b698ad](https://github.com/edwardsage419/Psychohistory-Research/tree/9b2695b698ad9a7ce69807cc0fb28f29a41bf28c)；[Draft PR #79](https://github.com/edwardsage419/Psychohistory-Research/pull/79)，PARTIAL |
| 既有规则 | [v3.2](https://github.com/edwardsage419/Psychohistory-Research/blob/6b7f92d93601041a60c8a62cc905e8c3be35a682/docs/PROJECT_WORKFLOW_REQUIREMENTS_V3_2_2026-11-25.md)、[同步规程](https://github.com/edwardsage419/Psychohistory-Research/blob/6b7f92d93601041a60c8a62cc905e8c3be35a682/docs/RESEARCH_SYNC_WORKFLOW_2026-10-15.md) |
| 历史科学与候选分支 | [git_refs.json](git_refs.json)：82 条分支固定头及 31 个开放 PR；保留独立身份 |

GitHub compare 确认 main 是 CG11 的祖先（ahead 506，behind 0；不是本轮新开发）。完整递归 Git tree 检查：main 10,109 个 blob 路径；CG11 11,276 个 blob 路径，其中 1,167 个新增、25 个变更、0 个移除。research、theory、protocols、archives、docs、manifests 等历史目录按原树继承。所有原有路径及 blob 在本次整合提交不改动。未尝试合并互相冲突的实验分支；仅固定其实际提交，便于日后按 SHA 取证。未审查所有历史分支的源内容，不宣称全部互相兼容。

CG11 原作者回归记录：2921 项 Python 测试加 11 子测；公开 32 段、64 轮、167 项标注，硬义务覆盖 26/27；历史原生字段 0/28、修订链接 4/10、数值及单位 12/23、严格诊断 21/24。见 [唯一近期工程交接](https://github.com/edwardsage419/Psychohistory-Research/blob/9b2695b698ad9a7ce69807cc0fb28f29a41bf28c/platform/future_model/reports/CG11_HANDOFF.md) 与 [原工程结果](https://github.com/edwardsage419/Psychohistory-Research/blob/9b2695b698ad9a7ce69807cc0fb28f29a41bf28c/platform/future_model/reports/CG11_RESULTS.json)。本次未重新执行整套工程回归。

## 2. 五轨最新原始成果恢复

| 轨道 | 本次复算与辨识出的边界 | 归档入口 |
|:--|:--|:--|
| M | 4032 个联合现金与共享资源参数组合；枚举与精简算法一致，832 需扩容，1728 不能靠单独扩容解决 | [M](M/report.md) |
| T | 1024 个布尔配置；256 个空环境误放行反例；四种状态分离 | [T](T/report.md) |
| D | 816 个统计门槛逻辑参数组合一致；另复核 25 个真实语料句段和 643 词元 | [D](D/report.md) |
| N | 24 个嵌套条件检查；全路径 24/24，末级条件基线 18/24 | [N](N/report.md) |
| V | 8 个合成双文件 SQLite 机制试验；单文件异常回退 4/4 阻断，两个一致历史快照反例 2 组；未验证产品原生缺陷 | [V](V/report.md) |

五份最新报告中的完整原创脚本均已重新执行，退出码 0；各结果及环境见 [复算收据](replay_receipts.json)。D 真实语料只保存来源、许可、固定 blob、源 ID 及原创派生计数；没有复制全文。D 的时间候选标签、全量去重与独立准入仍开放。各轨分母不同，不合成总体准确率。机制级复算和作者研究不能替代独立科学验收。

## 3. 历史未同步报告恢复队列

[历史恢复线索](historical_recovery_leads.json) 收录 41 项可定位既有研究条目。来源为历史项目报告的可检索摘要，原始脚本和完整结果没有取得；不得把线索当作本次实际复算结果、已上传原包或独立证据。5 条运行任务仅取得当前最新完整报告与有限运行历史元数据，较早运行报告正文无法通过当前结果接口全量取得。没有把没有取得的材料记为丢失或零产出。归档保留作者报告中的失败和未完成项；不写私有会话标识、隐私数据、训练隐私材料或独立留出内容。

## 4. 使用方式与优先次序

1. 先读 `snapshot.json`、`git_refs.json`、本 README 和原 CG11 唯一工程交接。正式 main 与候选版本的状态分开。
2. 复算五轨脚本：`node M/replay.js`，`node T/replay.js`，`node D/replay.js`，`node N/replay.js`，`python3 V/replay.py`（在本目录运行）。D 源语料的聚合复算：将注明版本的原始 CoNLL-U 文件自行合法取得，再运行 `node D/corpus_aggregate_replay.js /path/to/file.conllu`，不需要传输个人数据或使用付费服务。
3. 后续研究优先把历史源包恢复到独立证据区，去重并复算；随后检查开放条件语义、可信参数与跨期联合约束的原生实现。V 轨的实际恢复行为和威胁模型仍需先验证。这些是消费顺序建议，不构成新 Codex 任务或训练授权。
4. 独立留出、真机、真实长期使用、正式科学准入保持原有边界。冻结协议、PESEN v0.1、R073 及历史结论不变。

归档操作采用单独新分支，不覆盖、合并或部署现有候选，不改变任何生产代码。新付费 0；共享额度实际消耗未知。归档范围与未获取部分见 [机器可读快照](snapshot.json)。
