# CR12 · 已确认每周限制暂停与撤回冻结

2026-11-30 UTC。候选 `5141bf412508c90a5c2f31e965c4760878791f27` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [运行说明](CR04_WEEKLY_CONFIRMED_WITHDRAWAL.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 同源周限制的定位 | `0e10f1bb447ccff57827415458a257cdbdc87c9a` | `bab3a619838ced9f7517aa7fbcb4be97fb5f1a200bd8f04b238623a072523c63` |
| 定序后的硬义务投影 | `8811a610daf32254cf4f9a09dcd185241c46b3d1` | `7799a49f28a2eb606ecb78c4e55993515db17eacb89f56f12ecf184455f9ee71` |
| 会话确认、撤回及复算 | `d63a1c180c70287d36acb115905db48820fa548e` | `66cd0e2da12a9f51e84f98e70cde1cb93145e497a2a4a9afc8c376e2c000fb5b` |
| 网页对话 | `f25ebe4f863c8657d077762818a6d4d4004ac502` | `6780e310b312d4dc4bf0a63b10bf795fb8098efd452e632ef8951595692f0ebd` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 与禁网 CLI 按 `17ad7c9a9086f262680da57fa4259ca6607cc3685e95dce5c77a602106bb3130` 逐字节复现，Chromium 按 `e5b76f824e97130e52942e596e7cd5db3f46c580475be8a6ab5da1f82406466f` 复现。待核对草案的双入口及浏览器回执同时复现。
- 来源对照按 `0e8f711a9544d845a678959e23242c4926aee2a0d42e7fa173390ac65034ed51` 复现。固定公开评分、64 回合、来源锚点、确认结果及两种原诊断回执复现。63 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `d0a7e8f900d6eeda692c6f1eaafc6afbb2445b16d8adb38d457013f0f95d1d22`。
- 1570 项 Python 测试、11 个子测试和 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

下一轮核验原上限确认与币种补充能否谨慎关联，避免更改数值或独立金额来源。
