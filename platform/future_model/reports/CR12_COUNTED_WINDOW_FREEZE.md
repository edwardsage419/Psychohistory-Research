# CR12 · 计数周期与每周计算冻结

2026-11-30 UTC。候选 `0ccdb104e4e4f8a06fa442ab7710b5dbc2a3a66e` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [运行说明](CR04_COUNTED_WINDOW_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 周期原文读回 | `d27ec2db51ab4cab89c7d34d133f38707da97018` | `f1cac6411c6a19f82c5710bd09de6087cb9410cc6e600f771e5dc91ced3ca975` |
| 数量与每周范围核验 | `20bedc339e3ab3f49ac204f4b0ba854d3b5dea69` | `e9de7f94d89fb2ab5935fcc7a791f663c7b762b72552d6fee3418c5f806fcf69` |
| 会话投影入口 | `90580d5f3b4962705494d768559d1d8157e96e0b` | `64a134cd7bea0439ee5acddaac6563d5c2a01a6ea68d8e3adb31dd85342b2562` |
| 网页对话 | `667ba6578c3a845552152a83ca87163b446a96e3` | `4cf92e8ed8a23b6bc95708b8e1d8789fd47b06b4b342f2f9d7131279aa5f0c28` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 双入口按 `cdcc70d78ef2bacbaf3e2a3c943ba3dac8fc1ff215f822ae47444be2a1ed9c32` 逐字节复现。Chromium 按 `7fad25ed909fe4f85a1b1d78d88b5c0a2b3ce63518e9f0ebfa39f0f4e368fafe` 复现。S03 日期双入口及浏览器回执也复现。
- 当前来源对照 SHA-256 为 `56597f3ca2fc97a73065570456667127f882e642ddaecb98be496669c4a4b2ee`。原评分、当前 64 个回合、来源锚点、确认结果及十条阶段诊断复现。63 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `b25945027dfc2b0206772df065527652fd769fcce65a4632783c8ade464f389e`。
- 开发树回归期间变更源码时，一次调度用例返回 `BLOCKED`。在临时副本中对提交后的源码做单字符变更，复现相同的执行身份保护。该调度用例在当前和先前冻结树单独通过，完整冻结回归固定源码后 1552 项 Python 测试及 11 个子测试通过。5 项 Web 协议检查及构建通过。Python 有一条既有 Starlette 弃用警告。

新增费用为零，独立评价和 Apple 真机验证待完成。下一轮验证独立一轮的直接否定或例示能否准确暂缓前一轮的每周草案。
