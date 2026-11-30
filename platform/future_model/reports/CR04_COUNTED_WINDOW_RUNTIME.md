# CR04 · 计数周期与每周筛查边界

2026-11-30 UTC。基线 `9d393276167bc8b6788dfa574278e4953b61929a`。认证 API、离线 CLI 和本地 v0.9 网页读回有限周期的原话、数量、单位及比较词。L15 的“四周最多十小时”保留起止日期待核对。L02 的“A一年最多一次也不行”读作已被否定的上限。本次按原评分口径继续记录这两条的单位缺口。 [作者数量对照](CR04_PUBLIC_QUANTITY_GAPS.md)

| 对照 | 求值边界 |
| --- | --- |
| “四周内最多十小时”及自然周内的条件 | 原生保留周期澄清，通用确认无法生成每周工时上限 |
| “四周内最多十小时也不行”及同一轮的相邻否定或例示 | 原生保留表达核对，通用确认无法把已否定或展示用的值写入计算 |
| 第一周、最近一周和“这一周”的观测 | 保留数量原文，单次观测无法作为长期每周数据拒绝方案 |
| 明确“每周最多十小时”的对照 | 两个虚构方案分别每周工作 8 和 12 小时，确认后分别通过和不通过 |
| 独立的 500 元预算、明确未来或滚动周期 | 预算仍可单独核对。原有未来、滚动、重复和日历解析继续使用各自范围 |

固定 64 回合只改变 L15.1 的追问，改为核对周期或计量范围。问句回合从 41 增到 42。数值及单位 10/23、硬锚点 19/27、原文候选锚点、10 条主张诊断、阶段诊断及确认结果复现。针对下一轮才发出的“这只是个例子”或“这也不行”，审查仍能复现先前每周草案可被通用确认，需要后续按来源暂缓。 [回归用例](../tests/test_decision_counted_windows.py)

原生双入口回执 SHA-256 为 `cdcc70d78ef2bacbaf3e2a3c943ba3dac8fc1ff215f822ae47444be2a1ed9c32`。Chromium 回执为 `7fad25ed909fe4f85a1b1d78d88b5c0a2b3ce63518e9f0ebfa39f0f4e368fafe`。21 个原文控制、295 项定向 Python 回归及 5 项 Web 协议检查通过。原 S03 日期求值的双入口和浏览器对照复现。新增费用为零，独立评价和 Apple 真机验证待完成。 [双入口](../scripts/verify_cr04_counted_windows.py) [浏览器](../scripts/browser_cr04_counted_windows.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_counted_windows.py "$model" "$digest"
python scripts/browser_cr04_counted_windows.py "$model" "$digest"
```
