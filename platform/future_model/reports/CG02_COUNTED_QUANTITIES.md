# CG02 · 计数窗口进入共享数量语义

2026-12-02 UTC。开发基线 `59d13f92c54b6c04d3838847ab525c6b1f6ead4d`。复用 CR04 已验证的时段回执，在词法数量和语义帧中使用同一原文范围、周期宽度及资格。时段宽度与受约束量各自保留锚点。例如“四周最多十小时”中，“四”是时段组成，“十小时”在语义帧中准确归一为 600 分钟，仍保留四周窗口及未知起止日期。已否定的旧年度额度保留否定标记，后续独立的禁止表达不继承旧时段，旧额度也不参与普通修订目标选择。 [共享数量绑定](../src/psychohistory/decision_counted_windows.py) · [CR04 回放](CR04_COUNTED_WINDOW_RUNTIME.md)

原评分器在公开宿主 64 轮的量值和单位由 10/23 提升至 12/23，变化只发生于 L02.2 的“一年最多一次”与 L15.1 的“四周最多十小时”。硬义务锚点为 22/27，修订链接为 0/10，未授权筛查为 0/64。剩余 11 项缺少原文币种，数值保持可见并等待币种依据。 [固定评分入口](../scripts/verify_v13_candidate.py)

认证 API 与禁网 CLI 复算三日次数、六周时长和被否定的两个月次数。两种入口回执一致，SHA-256 为 `937eeaf6fd49658ad055b32995aec1b2aad273060648513ddd5a47bcadd8434c`。旧 CR04 双入口回放用原候选再次产生 `cdcc70d78ef2bacbaf3e2a3c943ba3dac8fc1ff215f822ae47444be2a1ed9c32`。显式每周上限仍可筛查，未锚定的有限窗口和已否定的额度保持待核对。带 Unicode 空白的疑问及原有转述、限定、混合预算用例通过回归。 [窗口回放](../scripts/verify_cg02_counted_quantities.py) · [资格回归](../tests/test_decision_counted_windows.py)

作者全量回归通过 1,690 项及 11 个子测试，保留原 Starlette 依赖提示。独立验收、Apple 真机和真实使用效果为 NOT_RUN。新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_counted_quantities.py models/v15_role_fusion_zh.json ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217
```
