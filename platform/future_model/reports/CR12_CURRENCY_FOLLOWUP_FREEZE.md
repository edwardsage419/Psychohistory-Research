# CR12 · 合租上限币种来源回执冻结

2026-11-30 UTC。候选 `821d371f6be5c1ce5d2af97a06804a77d0d1be77` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [原生与网页说明](CR05_CURRENCY_FOLLOWUP_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 合计上限的币种来源绑定 | `ba564855f761c5535de7fcdddbc21a5df23bad78` | `46035de9e22ec20ad419c9083ab97ead9e6aee5e503729da6790c01389e7fed6` |
| 会话与摘要 | `5bb8508bc12288059b17eff0d1c0484b63b186dd` | `67728256c717d3f9916aadfa66e4ea74843ccad7dcb72873c88e03227c242148` |
| 网页对话 | `dc608154dc5c9d5972fa167c43583cfa6021f16f` | `04046d6216f16964363fd6d1e2543f559ea6cb08089c15c258db7ee1950c6bf6` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 与禁网 CLI 按 `200887a146a5d90d978e1202ab1a798ac9ca7651beaa0f322f44a06a275ac50f` 逐字节复现。Chromium 按 `cca304143f7488a42ef5f1299e1f0f4b65ed94e0d1b48a6f5f0a19665fc70080` 复现。作者来源对照按 `3f7ebceb19744e34f813de2a2c6dee462022f649b319c3cf1b7b693fa8e87f86` 复现。
- 固定公开评分、64 个回合、来源锚点、确认结果及两类修订诊断一致。64 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `da3597d193b3540a0d99be4807984dfa9cd7a9ca897f6dc1cf44d8ca0abef2e3`。
- 1596 项 Python 测试、11 个子测试和 5 项 Web 协议检查通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价及 Apple 真机验证待完成。

本轮交付为币种的只读来源回执和原有完整复述的确认路径。按所有者要求，在本轮验证和检查点写入后暂停持续研发。 [暂停记录](../../../RESEARCH_STATE.json)
