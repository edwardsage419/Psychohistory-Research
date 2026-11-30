# CR12 · 临时分析撤回冻结

2026-11-30 UTC。候选 `a35a99565fe42400257f7b0c0e61c2d1f90da17a` 在干净分离检出中复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [撤回与并发验证](CR07_TEMPORARY_ANALYSIS_WITHDRAWAL.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 本地会话引擎 | `2e3af6b9563e3b5a3dede904ce49e8d9d890960c` | `f8e882c0d51c44e320ca77d5e01e7ae6d7750c2edfbcad96313b9e9ab6cf453b` |
| 网页对话 | `e8803c71aef151ac1f856230ce0113f18c864e65` | `d11ae524ddac8406c380e71ede5269ae6cd0f58de0d4c09f0e6ad845f51bf475` |
| 网页会话协议 | `042a6e0c430439c74ec399a52f9a41e229de04ce` | `5a915573a13611f294a6aaa28a0696ec403aee47d7ca42b25604befd5093365b` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 与禁网 CLI 回执按 `148568c9d8428569f76f9fc98bacca8d5258400490dba914e5b369b93551c506` 逐字节复现。Chromium 回执按 `8e7df9a25a2ba1cff2ab99536c1de67008b736c85c278f48044aa12efab39a52` 逐字节复现。已有 v0.8、v0.9、路线实测和迟到核对通过。
- 固定作者评分、原文锚点和十条修订回放与本候选的工作回执一致。相对上一冻结，只有 S11.2 变化。59 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `c37288be7d1ac765760772c5021a408adabae3140304ed94ac4d30ee97c4345c`。
- 1410 项 Python 测试、11 个子测试和 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

下一轮检查 S01 的显式选项替换和被换选项的测量、旧顺序及引用边界。
