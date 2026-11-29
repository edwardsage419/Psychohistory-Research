# CR01 · CC-CEDICT 简体词形覆盖

CC-CEDICT 由编辑者和贡献者协作维护，MDBG 发布，源自 Paul Andrew Denisowski 的 CEDICT。本轮采用公开镜像中固定发布的 1.0+20261007032622 快照，发布页声明是 2026-10-07 03:26:22 UTC 的原始 MDBG 导出。官方下载地址在当前执行器返回 403，镜像压缩文件与发布页 SHA-256 一致。导出头显示 MDBG、125215 个条目及 CC BY-SA 4.0，条目数已复算。 [官方编辑站](https://cc-cedict.org/editor/editor.php?handler=Download) · [MDBG 下载页](https://www.mdbg.net/chinese/dictionary?page=cc-cedict) · [固定镜像](https://github.com/oxalis-ink/cc-cedict/releases/tag/1.0%2B20261007032622) · [许可](https://creativecommons.org/licenses/by-sa/4.0/)

压缩文件 SHA-256 为 `00e6c188df0056c42c0448386d0b4f532aa805d9fdd87aef139f72b421ace2f4`，解压文本为 `39ae78b16e30531af4a51c25f12c2d9a09225408bdda656a9173ef1f9965dc3b`。复算仅保留长度 1 至 8 的汉字简体词形于临时内存，去重后 120154 个。以同一汉字范围过滤的冻结词格词表有 7230 个。仓库只保留审计代码与汇总。 [复算脚本](../scripts/audit_cr01_cedict_spans.py)

| 词表与最短词长 | 标注名词端点覆盖 /20 | 两端均覆盖 /10 | 邻接精确命中／提议 | 出现误提的无关系句 /6 |
| --- | ---: | ---: | ---: | ---: |
| 冻结，1 字 | 0 | 0 | 0／3 | 2 |
| 冻结，2 字 | 0 | 0 | 0／0 | 0 |
| CC-CEDICT，1 字 | 17 | 7 | 7／47 | 6 |
| CC-CEDICT，2 字 | 17 | 7 | 7／8 | 1 |

仍缺“展厅”的两处和“灯架”的一处。邻接法枚举连接词左侧后缀和右侧前缀的字面词项。两字门槛保留 7 条作者标注，也在“民宿距车站与地图上标的不一样”误连“车站”和“地图”。词形只说明表面词项可用，词典无这一用法的词性或关系监督。下一轮宜比较局部词性信息与保守分词候选，并继续核对公共开发误提。 [原创迁移对照](CR06_DECISION_COORDINATION_TRANSFER.md)

两次输出逐字节一致，冻结源码和模型一致。本轮无训练、运行时集成、新增费用或独立留出访问。

```bash
cd platform/future_model
PYTHONPATH=src python scripts/audit_cr01_cedict_spans.py <固定镜像 gzip 文件>
```
