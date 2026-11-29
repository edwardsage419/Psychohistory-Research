# CR04 · 步行上限更正的跨句条件

2026-11-29。以 `567b9a0d8bfbd83763c0164c9255041dcedab628` 和固定 v0.15 权重复放 42 条自编样例。27 条更正带有可定位条件，15 条是独立更正。测试分别使用已确认的通用 20 分钟上限、具名车站 15 分钟上限及无旧上限的对照。 [运行冻结](CR12_ROUTE_AMBIGUITY_FREEZE.md)

| 方法 | 保留条件的更正 | 漏掉条件 | 误拦独立更正 |
| --- | ---: | ---: | ---: |
| 现有运行 | 5/27 | 22 | 0/15 |
| 沿用前一句的条件开头 | 24/27 | 3 | 4/15 |
| 核对条件、分隔符和分支原文 | 27/27 | 0 | 0/15 |

当前入口对有条件的样例生成了 18 条通用草案和 4 条可直接选择的具名路线更正。14 条通过「对」确认，其余 8 条通过选择旧证据确认。逗号连接及后置「前提是地铁开通」的对照保留原上限。所有 37 条存在可选草案的样例都拒绝过期确认。具名车站对照确认后只替换车站上限，诊所原限值保留。

候选规则从原文定位未完成前置条件。换行、空行或分号可接续，明确的「则」可跨过句号承接，条件的「并且」「而且」片段保留在同一来源跨度。句号或问号后的独立更正、已陈述结果的条件、引号中的示例和「只有一个空插座」均维持原有确认流程。明确「否则」或「除非」保留原分支方向；「除非……才」保留 `when_true` 的原语法解释。

三个标记的独立预算或等待义务均可回读。在独立预算对照中，400 元预算可单独确认，当前宿主当时仍保留待确认的 12 分钟草案。接入时应保留原上限的已确认状态，阻断该条件草案的短回复和直接选择，并使独立要求仍可核对。更长的多分支条件和跨轮转述仍待研究。

## 复放

在 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
python scripts/diagnose_cr04_walk_condition_boundary.py > /tmp/cr04-walk-condition-boundary.json
python -m pytest -q tests/test_decision_route_scope_review.py tests/test_decision_language_v12.py tests/test_decision_conversation.py tests/test_decision_evidence.py tests/test_v15_open_recall.py
sha256sum /tmp/cr04-walk-condition-boundary.json
```

工作树与冻结检出的诊断输出逐字节一致，SHA-256 为 `cfbac68269450b379000e7ff2f8d7b3c0eaca287c1ce239e919585a9bf3fe6bd`。243 项定向测试通过，有一条既有 Starlette 弃用警告。固定公开评分与 10 条分阶段回执保持一致，账本候选为 4，修订链接为 0/10。运行源码和模型使用冻结版本，独立留出集保持隔离，新增费用为零。 [诊断脚本](../scripts/diagnose_cr04_walk_condition_boundary.py)
