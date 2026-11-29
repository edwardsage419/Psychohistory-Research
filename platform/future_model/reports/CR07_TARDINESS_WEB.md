# CR07 · 网页核对通勤迟到天数

2026-11-29。开发基线为 `2ea80384`，使用固定 v0.15 自主模型。页面从当前会话接收核对选项，显示公历月、通勤方式、天数和原句，更正时同时显示原记录。服务器用同一套来源和有效原条目条件生成选项与接收确认。账本已满时保留只读回执。确认与保存分别由用户操作。 [原生确认](CR07_TARDINESS_CONFIRMATION.md) · [冷恢复冻结](CR12_TARDINESS_BACKUP_FREEZE.md)

在 Chromium `156.0.8078.79` 中先输入三天的实际观察并补充两天的更正。页面先显示三天的明确确认，核对后才出现两天的更正。两次真实请求均携带会话实例、会话修订、候选和原文修订，第二次另携带原账本条目。账本得到三天 `SUPERSEDED`、两天 `USER_CONFIRMED`。过期请求返回 422，已确认回执退出待核对区，疑问句没有产生确认按钮。键盘确认后，焦点依次移到下一项操作和回复框。浏览器只访问本地环回服务，页面无运行错误。复算回执 SHA-256 为 `ef8418f8398ac2e30c75057a88f6e9a693135aaad374728eb010765be4e0e39d`。 [真实浏览器复算](../scripts/browser_cr07_tardiness.py)

既有 v0.8 与 v0.9 实际浏览器回归通过。认证 API、禁网 CLI 的明确确认和只读回执与上一冻结逐字节一致。固定公开语料、评分、确认结果、原文锚点和 10 条修订诊断复现。1367 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。独立评价和 Apple 真机验证待完成。新增费用为零。

## 复算

在 `platform/future_model` 中使用本机 Chromium 和 Playwright。

```bash
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/browser_cr07_tardiness.py "$model" "$digest"
python scripts/browser_v08.py
python scripts/browser_v08.py --release-v09
python scripts/verify_cr07_tardiness_confirmation.py "$model" "$digest"
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
