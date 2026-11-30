# CR12 · S03 明确日期的条件求值冻结

2026-11-30 UTC。候选 `8c121a5f1a72d8ca198eef98b49987bd25ca3918` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [条件求值接入](CR04_DATED_CANCELLATION_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 日期与加班证据 | `0c6a45b7d05b8b8a2e6ccd7adb1f8cf900ccaca3` | `c1c6fbc7cb5ed19bf3370e95a08659a1cf68ad39024808a823ad85e702a61da4` |
| 会话与来源核验 | `3c3a4d6c2de0de63e11aeb58cc853f6f26c1a400` | `e50b1a9b19fe34fc7191a4bbc4c31010b055da8be2186ae0ac82e1fa1164b2bd` |
| 双入口输入 | `a878fd25f82600fac1c8770d20f9152569be372b` | `69a30778ae1f44a83eb84f9497495731db92568d8d8ec3ca4dac782986b9e017` |
| 网页日期核对 | `18f28ca9e6a723bc1821877b60451b2c75529264` | `cd0690c3990c3e83dfc13761be3eb2c84083768935e70af49be71da8368e1cba` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 与禁网 CLI 的七项结果和四条错误请求按 `6e7fc8701df7528a5572814f0465ad972e760f0cc390b5d7c2ce6dfab3f1c44f` 复现。Chromium 按 `b8f9fd9c69c34bca530c172b10f0ebd230c2921e75dacb2c996f791290c23cec` 复现。原 S03 的双入口和浏览器回执也复现。
- 432 组作者日期对照按 `41e123bdea77bc4a56f0d52d790039559e2f3ff65baff6d2fd79d82a80cde1eb` 逐字节复现。固定公开评分、64 个回合、来源锚点、确认结果及十条阶段诊断复现。62 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `ecc84c044068ba777c18455b6e5ac103ec17e0e5de00d1a34115b637071f3a69`。
- 1501 项 Python 测试、11 个子测试及 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

下一轮分解固定公开集中的数量、单位、范围与断言资格缺口，保持原评分口径。
