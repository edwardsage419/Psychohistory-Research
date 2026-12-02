# CG02 · 后置更正的证据确认和重算

2026-12-02 UTC，开发基线 `75cf8bfedcb358b1d86789075954e47edd3e63d0`。复用 v0.15.11 对“新数值在前、更正谓词在后”的原文分解，把量值、谓词和属性接入现有跨轮替代流程。宿主独立核对已识别计量活动、确切量值跨度、原文资格、唯一旧证据、主体和上限或下限方向。新值保留原比较符。绑定只生成待核对提议，明确确认后才替代旧证据并重算。候选模型继续以 `NONE` 权限提供解释。 [共享谓词](../src/psychohistory/decision_relational_predicates.py) · [证据绑定](../src/psychohistory/decision_continuity.py)

| 作者回放 | 确认后的精确参数 | 方案筛查或记录状态 |
| --- | --- | --- |
| 全局运输距离上限 1 米→1.2 米 | 保留 `<=`，使用 1.1 米和 1.3 米实测 | 通过、拒绝，SQLite 可重读原值和更正原文 |
| 全局等待时长下限 60→70 秒 | 保留 `>`，使用 69、70、71 秒实测 | 拒绝、拒绝、通过，仅约束摘要变化 |
| 方案丙等待时长 71→70 秒 | 继续使用严格大于 70 秒的同一阈值 | 全部拒绝，仅方案丙的实测摘要变化 |
| 原运输上限草案 1 米→1.2 米 | 显式选择替换未确认原草案 | 原草案为 `OBSOLETE`，确认时间为空 |

初次实现出现三类误连，分别为方案预算接到费用、同时写入上下限时被当成上限、候车时间接到排队时间。新绑定限定为已支持的非货币计量活动，明确要求单一方向，并核对旧来源中的活动原词。条件、问句、引用、转述、撤销或否定、错用单位、缺少明确主体、未登记主体和错误的旧证据 ID 均有对照。早期词法宿主实际识别“更正”和“修正”，其余同义词仍可能只有描述候选。当前采用原词保守绑定，跨词形但同义的活动还需专门对照。 [原生回归](../tests/test_decision_postposed_corrections.py)

认证 API 与禁网 CLI 的复算输出一致，SHA-256 为 `95c7ecbf9ed8be64cd22f9ee3dad78285d990cb362cd292ada72ad9686f5c38a`。C028 的逐方案比较使用精确分数核对原、新参数及变化的摘要。1,330 条固定和作者源文本的 v0.15.11 解释回执与基线逐字节一致，SHA-256 为 `ea7372370da1660085064175ee8db44b70dfa7b00009ed77a82622fb72f148da`。原固定公开宿主全部轮级得分和汇总一致，修订 1/10、量值单位 12/23、硬义务 22/27、未经确认筛查 0/64；合成精确关系继续为 1,152/1,152。 [双入口复算](../scripts/verify_cg02_postposed_corrections.py) · [固定宿主评分器](../scripts/verify_v13_candidate.py)

共享非独立回归通过 2,004 项和 11 项子测试，另有既有 Starlette 弃用提示。一次 Linux 双入口完整回放的墙钟为 2.943 秒，进程及子进程合计 CPU 为 3.052 秒，最大单进程峰值 RSS 为 78,208 KiB。候选和清单合计 1,570,805 字节。独立验收、真实使用效果和 Apple 真机为 NOT_RUN。新增费用为零。

接续核对固定跨轮的不同证据操作。原样 S02 已定位唯一的车站路线、旧上限原文和新阈值，旧来源未主动确认时，没有可直接核对的替换入口。多目的地和同目的地多时段仍需选择。下一阶段对照原先明确确认旧上限的路径，验证能否一次核对两条原文并只启用新上限。

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
model=models/v15_relational_predicate_fusion_zh.json
digest=c538ca9de573345578902f92f2ba4836ff6c369e4f94b25af478b10b825c8756
python scripts/verify_cg02_postposed_corrections.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cg02-postposed --output /tmp/cg02-postposed-host.json
```
