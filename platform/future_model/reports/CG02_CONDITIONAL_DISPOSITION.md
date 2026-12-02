# CG02 · 条件拒绝、替代行动和触发范围

2026-12-02 UTC。开发基线 `ad60e97d5425f331b153bfbafd83d0ca71761520`。把触发条件、条件方向、响应、身份和动作拆分为原文锚点。确定的本人拒绝和替代行动保留为待核验的条件义务。必要条件单独标注。若条件为 G、行动为 A，充分关系描述 G → A，必要关系描述 A → G。前提成立与否仍需依据。缺少可靠切分位置的连写拒绝继续按整句核验。 [条件组合](../src/psychohistory/decision_cognition.py) · [分句和作用域](../src/psychohistory/decision_language.py)

引号内部的语法词保留在原触发条件中。引语、转述、反事实、后置举例、疑问、能力补语与析取会限制行动解释，部分限定可跨标点绑定。必要前提、无资格的引用公式及示例关系会进入现有编译器的待核验路径。条件读回仍无账本写入或实际行动权限。 [条件计算边界](../src/psychohistory/decision_logic.py) · [作者回归](../tests/test_decision_language_v12.py)

| 分组 | 基线 | 当前 |
| --- | ---: | ---: |
| 5 条明确拒绝或替代行动中保留硬义务 | 2 | 5 |
| 8 条报告、询问、反事实或普通意向中触发硬义务 | 5 | 0 |
| 5 条明确行动的完整条件与行动读回 | 0 | 5 |

作者对照通过认证 API 和断网 CLI，原文跨度可复算，短回复后既无新确认记录也无筛查结果。归一化双入口回执 SHA-256 为 `0b7032b9067a214cb3439290d12d0015af38d8c90aa6838d0db0153e2c6b92b3`。 [真实入口回放](../scripts/verify_cg02_conditional_disposition.py)

固定公开宿主硬义务锚点从 19/27 提升至 22/27。新增三项分别为 L02.1 条件拒绝、L13.2 停止联系条件和 L16.1 条件换路线。固定修订链仍为 0/10，数量单位为 10/23，未授权筛查为 0/64。五项硬义务缺口涉及延期后果、可用假期、现金流依赖、软化及缩小适用范围。十三个带单位缺口中，十一项依赖原文未声明的币种，另两项明确给出一年或四周的范围。下一步验证这两类时间范围的通用表示及数学资格。 [固定评分](../scripts/verify_v13_candidate.py)

作者全量回归通过 1,689 项及 11 个子测试，保留原 Starlette 依赖提示。显式序列候选继续与 1,242 项来源锚点对照一致。独立验收、Apple 真机和真实使用效果为 NOT_RUN。新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_conditional_disposition.py models/v15_role_fusion_zh.json ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217
```
