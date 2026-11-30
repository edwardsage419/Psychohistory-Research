# CR12 · S01 方案替换冻结

2026-11-30 UTC。候选 `44604ae7700f32864a6e16dd46e0974ad82a062d` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [替换接入](CR04_OPTION_REPLACEMENT_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 替换原文规则 | `3d175136a946e8ea042eb823f570520863380568` | `a4fbf887266b3a2c1b83dbd7bf8aee5c09a9641471851016e087bf433394864d` |
| 本地会话引擎 | `aa8bffd05e50b2466114a19cbdb401de05f47f4b` | `1737a2036b4b9dbe0b0140c47178cdaf86f8e586b6db35d6460f715787c15c77` |
| 历史范围绑定 | `5a056c5de8c14c6e108ef7e0245bd37aa7ba5990` | `e71c9dcd7735872d4a37bbf0ba1fced53ed118889d2b92f7b9a5627968f7afbd` |
| 网页对话 | `cbd112c3843ccc72533e3129fd2f9bb3bdfd3aee` | `3478b78aee0d3dd4cc6204a9d153cc3e70c290f4dbb6552cb535cdfa17e25575` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 原生双入口回执按 `f68b7b07bd34ac40cadfc1371c25668d1f4459611cc84a6c684d42abe9c9bd4e` 逐字节复现。Chromium 回执按 `92f2470c0340cff6f7503ae4380458aa093d8fceba2e8af1bea04b793c389a1c` 逐字节复现。已有 v0.8、v0.9、路线实测和临时分析撤回的浏览器流程通过。
- 固定公开评分、原文锚点、10 条修订诊断和阶段回执复现。60 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `9d56b9b630f642091d76d7fcb2f651cf0cf24212faf6d01f1076c9f453bc84e3`。
- 1430 项 Python 测试、11 个子测试及 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价及 Apple 真机验证待完成。

后续针对 S10 验证把可唯一识别的旧硬义务转为定性目标时的授权、历史回执和独立预算边界。
