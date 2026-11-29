# CR04 · 已确认前文下的修订资格

通过冻结发布态会话 API 独立回放 5 个虚构分支。每个分支先确认二十分钟步行上限。歧义分支另确认四十分钟通勤上限。记录发出修订表达后和回复“对”后的账本投影。源码和模型与冻结提交 `05b7133f97f2e890f8e41d95ba6a91daa5299675` 一致。 [复算脚本](../scripts/replay_cr04_confirmed_revisions.py) · [冻结报告](CR12_CURRENT_FREEZE.md)

| 分支 | 语义帧链接 | 账本修订链接 | 请求后原状态 | “对”后原状态 |
| --- | --- | --- | --- | --- |
| 直接更换 | 有 | 有 | UNKNOWN | SUPERSEDED |
| 直接撤回 | 有 | 有 | UNKNOWN | WITHDRAWN |
| 转述更换 | 无 | 无 | USER_CONFIRMED | USER_CONFIRMED |
| 条件更换 | 有 | 无 | USER_CONFIRMED | USER_CONFIRMED |
| 歧义更换 | 无 | 无 | 两条均 USER_CONFIRMED | 两条均 USER_CONFIRMED |

直接更换生成十二分钟待确认记录，直接撤回要求确认撤回。两者在确认前均把原记录投影为 UNKNOWN，确认后才替换或撤回。转述、条件和歧义分支在确认前后均无新增账本声明。条件分支的 PROPOSED_TARGET 只绑定语义帧，原约束保持有效。歧义分支保持两条记录，语义层返回 UNRESOLVED_TARGET。

此前开放对照有 16/16 个前文帧与 0/6 个唯一绑定。当前结果支持优先尝试语义层候选排序，并继续单独检验账本资格。两个直接分支可作为后续的状态转换回归参照。 [开放对照回放](CR04_REFERENCE_REPLAY.md)

两次回放逐字节一致。仅使用临时会话，无训练、费用或独立留出访问。

```bash
cd platform/future_model
PYTHONPATH=src python scripts/replay_cr04_confirmed_revisions.py
```
