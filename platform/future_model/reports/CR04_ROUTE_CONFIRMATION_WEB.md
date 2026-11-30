# CR04 · 本地网页核对步行上限

2026-11-30 UTC。基线 `df443a060fe98464686722bfc746e44799eb1092`。v0.9 本地网页可以核对原始步行上限、原文所指的省略更正及具名更正。页面展示目的地、时段、适用范围和原文。更正同时展示原条目的数值和来源。原生会话用共同的校验生成预览并处理确认。修订要求原依据早于本次原文，重复且无法区分的候选保留待澄清，带范围疑义或失效原依据的候选没有确认按钮。 [原生 S02](CR04_ROUTE_SCOPE_CONFIRMATION.md) [原文限定](CR04_NAMED_ROUTE_SOURCE.md)

Chromium `156.0.8078.79` 中用键盘完成车站上限 15→12→10。旧的两条依据被替代，10 分钟是当前已确认依据。省略更正提交当前会话实例和修订、原文修订、候选与原条目。过期请求返回 422。带周末限定的后置更正未出现按钮。角色名称区分同目的地同数值但范围不同的按钮，确认后焦点转到下一条或回复框。回执 SHA-256 为 `61fc205c596212230a8ac774de87e1e598d74dca41027cd61184debbcf0fee59`。 [Chromium 复算](../scripts/browser_cr04_route_confirmation.py)

已有 v0.8 和 v0.9 浏览器流程及迟到确认复现。认证 API 和禁网 CLI 的路线确认回执逐字节一致，固定公开评分、原文锚点和 10 条修订诊断复现。1400 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。此次使用固定 v0.15 模型和虚构用例，新增费用为零。Apple 真机及独立评价待完成。

```bash
cd platform/future_model
npm --prefix web run build
PYTHONPATH=src:scripts python scripts/browser_cr04_route_confirmation.py models/v15_sequence_zh.json \
  d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
```
