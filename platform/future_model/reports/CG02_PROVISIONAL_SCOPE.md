# CG02 · 原数值与适用阶段的独立修订

2026-12-02 UTC。开发基线 `cc9aef2d4047fb7c18d81741aab05ea65fb14a43`。在唯一、具备原文的待核对约束上，单独记录适用阶段的更正，并保留到原数值的账本链接。原值、方向及单位保留原始来源。短回复、普通组确认和仅确认阶段的请求均无法核对这一对依据。用户可同时显式核对原值与阶段，也可单独略过所提阶段更正。转述遮盖的混合原文无法形成候选，竞争原值会暂停核对，独立的撤回仍可使用原有确认。 [阶段来源](../src/psychohistory/decision_continuity.py) · [确认与筛查](../src/psychohistory/decision_conversation.py)

固定公开宿主的账本修订由 0/10 提升至 1/10。唯一新增为 S13.2，阶段草案将“仅用于正式交付”与已提出的准确率 ≥ 0.9 关联。原值没有被替换。固定量值与单位为 12/23，硬义务为 22/27，未经核对的筛查为 0/64。带问号回合为 43/64。 [原评分器](../scripts/verify_v13_candidate.py)

认证 API、禁网 CLI 和 Chromium 复算前后阶段。原值和阶段都核对后，仍需选择实际阶段。适用阶段组合相同的各项已确认条件共同计算。阶段名称或角色不匹配时，保留相应的未决义务。

| 底线 | 原范围内甲、乙 | 排除阶段甲、乙 |
| --- | --- | --- |
| 准确率 ≥ 0.90，实测 0.95、0.85 | 通过、不通过 | 通过、通过 |
| 预算 ≤ 500 元，实测 400、600 元 | 通过、不通过 | 通过、通过 |
| 步行 ≤ 10 分钟，实测 8、12 分钟 | 通过、不通过 | 通过、通过 |

规范化双入口回执 SHA-256 为 `fc35f4bdf8d5d1a1467b1a975519fc83e9c0a08b1ba099dcedbb04a1daed7f01`。Chromium 完成准确率例的明确核对和两个阶段切换，并验证竞争原值出现后停用阶段操作。非留出回归通过 1,707 项和 11 项子测试，Web 单测通过 5 项并完成生产构建。Apple 真机、独立验收及真实使用效果为 NOT_RUN。新增费用为零。 [三入口回放](../scripts/verify_cg02_scope_revision.py) · [作者回归](../tests/test_decision_language_v12.py)

下一项检验明确更正数值后的阶段重新绑定。当前预算具有替代链核对路径，准确率与步行时长的旧阶段依据在先前数值失效后继续阻止筛查。

```bash
cd platform/future_model
npm --prefix web run build
PYTHONPATH=src:scripts python scripts/verify_cg02_scope_revision.py models/v15_role_fusion_zh.json ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217
```
