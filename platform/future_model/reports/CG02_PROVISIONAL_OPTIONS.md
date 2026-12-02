# CG02 · 待核对方案的来源与替换

2026-12-02 UTC。开发基线 `4de79b402834df1647c0236bccc70e49f40601fa`。待核对方案可在同一会话中明确替换。原方案须来自可精确定位的直接方案声明，或者来自先前已经明确同意的方案替换。回执同时核对原文、会话实例、权限世代及来源修订。相同编辑原文在不同会话中的候选标识不同。常规确认和高级分析改变原方案状态后，旧回执保留供核查，前端隐藏过期操作。 [来源绑定](../src/psychohistory/decision_option_revision.py) · [原生宿主](../src/psychohistory/decision_conversation.py)

作者回归覆盖名称前缀重叠、默认建议、转述、假设、引用、否定和跨句举例。默认建议及上述限定来源缺少直接方案声明。普通短回复保留原列表。明确替换仍保留新旧方案各自的审核状态。连续两次替换可逐次追溯最近真实来源。 [资格回归](../tests/test_decision_option_revision.py)

认证 API 与禁网 CLI 使用固定公开 S01 原文。明确替换后，两项仍待核对，旧方案的 4 天到岗数据保持失效。另行核对方案、实际资料和每周最多 2 天后，维修岗通过，培训岗等待数据。再核对培训岗的新实测 3 天后，培训岗不通过。规范化双入口回执 SHA-256 为 `c4c0237c33e5573e20824ec5df1042b85a7bd3e4bbdc62a6e2c0b58708275fe0`。Linux Chromium 操作后焦点回到回复框，重放旧请求返回 422。原已确认方案的 CR04 双入口回执逐字节复现，SHA-256 为 `f68b7b07bd34ac40cadfc1371c25668d1f4459611cc84a6c684d42abe9c9bd4e`。 [三入口复算](../scripts/verify_cg02_provisional_options.py)

固定公开宿主的账本修订链接仍为 0/10。S01 新增的是待核对方案的来源和实际替换能力。量值及单位 12/23，硬义务 22/27，未经核对筛查 0/64，带问号回合由 45 降为 44。Apple 真机、独立验收及真实使用效果为 NOT_RUN。新增费用为零。 [未修改的固定评分](../scripts/verify_v13_candidate.py)

作者全量回归通过 1,703 项及 11 个子测试，保留原 Starlette 依赖提示。Web 协议 5 项通过，TypeScript 和 Vite 构建成功。

```bash
cd platform/future_model
npm --prefix web run build
PYTHONPATH=src:scripts python scripts/verify_cg02_provisional_options.py models/v15_role_fusion_zh.json ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217
```
