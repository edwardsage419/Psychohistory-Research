# CR12 · 下一轮限定的每周草案冻结

2026-11-30 UTC。候选 `140e0f3a4f839fab32a9b173ab274c61f633cddd` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [运行回执](CR04_WEEKLY_FOLLOWUP_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 草案及原文范围核对 | `c2e1a81f9e7310b716ce1b2f5336cd626b455870` | `35fc818579ca1cf01c4237d481732a9ecb273caef15b194377a69cc61e57b71a` |
| 每周复合范围核验 | `469743c9de5da6a1c2d59447c2380cbc59ef4fbb` | `2a7e674c01c5936ddc8ef5a2d0d7afd7fdc894d3fea08463d596f72195c80ee0` |
| 会话与来源投影 | `84b6ff96161fbfb18650ff1cf59ea03c2113402a` | `aea16ba0f2d79456f5c873eea358c7a4fc3c34f36d4fea04bc707bb9c64298cd` |
| 网页对话 | `5b0b9caae33b1b71a1b7303e6e669b69ed69193a` | `26f439caabb0e17477d219a1db6fbdf368c8fa1cfd67c2ce1e8bc5d93b1806e2` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 和禁网 CLI 按 `1ec312c513d80e4b349af0a1b3df5831a193b9696a2dc32ac54b4ddb3cc3ccd6` 复现。Chromium 按 `37158d2aa2fa6f9d91f774afe00653e71cae92125e8936fff953cd6e8e8e565a` 复现。原计数周期的双入口与浏览器回执也复现。
- 作者范围对照按 `a54f20d88038fa8c9acbb0b7e05b8456da48dc17b60ab41344bc87eba1511538` 复现。固定公开评分、64 回合、确认结果、来源锚点、十条原主张诊断与阶段回执复现。63 项加载源码与检出一致，排序并紧凑编码的映射 SHA-256 为 `6f510586178a11aa85f2fe1d89221228f7208179ee2d87c25b7f45a93c39ed87`。
- 1562 项 Python 测试、11 个子测试及 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价与 Apple 真机验证待完成。

下一轮验证针对已确认上限的来源暂停与明确撤回。
