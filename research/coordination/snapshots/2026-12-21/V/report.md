# 2026-12-21 原始研究报告归档

来源：当日对应工作流最新一条完整报告；正文中的未同步、未回读等描述指报告生成当时。本次仅恢复归档并执行下述独立脚本，不改变原科学证据等级。部分交互展示已转写为普通文本。

## V轨独立验收：双数据库回退与授权撤回持久性

2026年12月21日

**本轮确认CG11将授权代数、签名密钥及历史检查点保存在同一个授权数据库中，个人决策内容保存在另一个数据库中。**

实际完成8组双文件SQLite备份与恢复实验。单独回退任一数据库时，全部4组异常恢复均被阻断；两个数据库同时回退时，2组实验均重新接受了历史记录，其中一组涉及已经撤回的授权。

本轮将此前的抽象检查点回退问题推进至实际文件级机制复现。尚未确认CG11支持的正常恢复路径能够触发该问题。

科学准入保持 `NOT_ADMITTED`。

### 一、新增实际源码证据

固定候选：CG11 v0.24，PR #79。

固定提交：`9b2695b698ad9a7ce69807cc0fb28f29a41bf28c`

本轮实际执行3次GitHub源码读取，取得 `decision_records.py` 第700至950行、第951至980行及第1638至1737行。

实际返回Blob：

`210d52c2632a256730f9b2896403ce01e48dff93`

确认的存储架构：

授权库和个人内容库分开存放，通过 SQLite 附加数据库联合事务进行正常提交。以下机制实验使用纯合成数据和简化账本，并不执行产品原生恢复流程。

此外，源码还包含独立的 `legacy-session-ids.sqlite3`，用于保存旧版会话身份摘要。本次读取范围内未发现该文件承担授权检查点防回退职责。

新增确认：

| 验收项目 | 源码结果 |
|---|---|
| 授权与内容分文件存储 | 已实现 |
| 签名密钥长度检查 | 32字节 |
| 新授权代数随机生成 | UUID v4 |
| 新签名密钥随机生成 | 已实现 |
| 文件所有者及权限检查 | 已实现 |
| SQLite回滚日志模式检查 | 已实现 |
| 安全删除设置 | 已实现 |
| 双数据库联合事务 | 已实现 |
| 撤回时清除授权及密钥 | 已实现 |
| 独立于授权数据库的可信检查点 | 本次读取范围内未发现 |

[固定候选存储源码](https://github.com/edwardsage419/Psychohistory-Research/blob/9b2695b698ad9a7ce69807cc0fb28f29a41bf28c/platform/future_model/src/psychohistory/decision_records.py#L716)

### 二、独立动态实验

研究版本：`V4_DUAL_STORE_ROLLBACK_v0.1`

研究问题：两个数据库分别保存授权状态和个人内容时，文件级历史恢复是否能够重新建立已经失效的业务状态。

执行前设定独立参照：

- 更新完成后，仅允许读取最新记录。
- 授权撤回后，禁止读取原个人记录。
- 数据库完整性通过不能替代授权有效性判断。

实验使用实际磁盘SQLite文件、联合事务、文件备份、历史文件恢复及重新打开数据库。

固定分母：

\[
N=2\times2\times2=8
\]

其中包括两种业务事件、两种授权数据库状态及两种内容数据库状态。

### 三、实际执行结果

| 检查 | 实际结果 |
|:--|:--|
| 数据库完整性检查 | 8/8 |
| 单文件回退异常阻断 | 4/4 |
| 双文件回退接受历史状态 | 2/2 |
| 撤回后旧授权重新出现 | 1/1（简化机制反例） |

| 业务事件 | 授权库回退 | 内容库回退 | 实际读取结果 |
|---|---|---|---|
| 更新 | 否 | 否 | 最新记录 |
| 更新 | 否 | 是 | 拒绝 |
| 更新 | 是 | 否 | 拒绝 |
| 更新 | 是 | 是 | 旧记录 |
| 撤回 | 否 | 否 | 拒绝 |
| 撤回 | 否 | 是 | 拒绝 |
| 撤回 | 是 | 否 | 拒绝 |
| 撤回 | 是 | 是 | 旧记录 |

SQLite官方技术文档确认，符合条件的附加数据库事务能够提供跨文件原子提交保障。该保障针对事务提交与中断恢复，无法自动识别外部文件替换造成的历史状态回退。

### 四、完整可复算底稿

以下代码已实际运行，使用Python标准库及SQLite 3.46.1。全部数据为公开合成数据，临时数据库在实验结束后自动清除。

```python
import sqlite3
import tempfile
import shutil
import itertools
import pathlib
import hashlib

def digest(value):
    return hashlib.sha256(
        value.encode()
    ).hexdigest()

for event, l, r in itertools.product(
    ["update", "revoke"], [0, 1], [0, 1]
):
    with tempfile.TemporaryDirectory() as d:
        a, b = [
            pathlib.Path(d) / x
            for x in ["consent", "records"]
        ]

        with sqlite3.connect(a) as c:
            c.execute("""
                CREATE TABLE ledger(
                    epoch TEXT, digest TEXT
                )
            """)
            c.execute(
                "INSERT INTO ledger VALUES (?,?)",
                ("old", digest("v1"))
            )

        with sqlite3.connect(b) as c:
            c.execute("""
                CREATE TABLE records(payload TEXT)
            """)
            c.execute(
                "INSERT INTO records VALUES ('v1')"
            )

        # 保存旧文件
        for p in [a, b]:
            shutil.copyfile(p, str(p) + ".bak")

        # 执行业务更新或撤回
        with sqlite3.connect(a) as c:
            c.execute(
                "ATTACH DATABASE ? AS personal",
                (str(b),)
            )
            c.execute("BEGIN IMMEDIATE")

            if event == "update":
                c.execute(
                    "UPDATE ledger SET digest=?",
                    (digest("v2"),)
                )
                c.execute("""
                    UPDATE personal.records
                    SET payload='v2'
                """)
            else:
                c.execute("""
                    UPDATE ledger
                    SET epoch=NULL,digest=NULL
                """)
                c.execute(
                    "DELETE FROM personal.records"
                )

        # 分别恢复旧数据库文件
        for p, flag in [(a, l), (b, r)]:
            if flag:
                shutil.copyfile(
                    str(p) + ".bak", p
                )

        # 重新打开并验证
        with sqlite3.connect(a) as c:
            c.execute(
                "ATTACH DATABASE ? AS personal",
                (str(b),)
            )

            e, g = c.execute(
                "SELECT * FROM ledger"
            ).fetchone()

            row = c.execute("""
                SELECT payload
                FROM personal.records
            """).fetchone()

            ok = (
                e == "old"
                and row is not None
                and digest(row[0]) == g
            )

            integrity = all(
                c.execute(
                    "PRAGMA " + s + ".integrity_check"
                ).fetchone()[0] == "ok"
                for s in ["main", "personal"]
            )

            print(
                event, l, r, integrity,
                row[0] if ok else "reject"
            )

print(sqlite3.sqlite_version)
```

实际工具输出：

```text
update 0 0 True v2
update 0 1 True reject
update 1 0 True reject
update 1 1 True v1
revoke 0 0 True reject
revoke 0 1 True reject
revoke 1 0 True reject
revoke 1 1 True v1
3.46.1
```

### 五、新增理论边界与工程判断

设系统全部持久化可信状态为 \(S_t\)，历史请求为 \(x\)，验证函数为 \(F\)。

如果历史请求曾经满足：

\[
F(S_0,x)=1
\]

而全部可信状态随后被完整恢复为 \(S_0\)，在没有额外可信信息的条件下，确定性验证函数将再次得到：

\[
F(S_0,x)=1
\]

因此，仅依赖可同时回退的本地文件，无法保证识别所有完整历史状态回退。

| 候选措施 | 适用边界 |
|---|---|
| 当前双数据库隔离 | 防止单文件回退及内容不一致 |
| 增加同目录第三个检查点文件 | 扩大部分回退检测范围 |
| 独立且不可回退的可信状态 | 有条件识别完整状态回退 |
| 恢复后暂停敏感操作并重新确认 | 降低不确定恢复造成的授权风险 |

在零新增费用、核心离线运行的约束下，应优先研究最后一种措施的适用条件，并核验现有操作系统是否提供可复用的独立可信状态。

目前仍不建议单独启动Codex任务。需要先确定完整文件回退是否属于正式产品威胁模型，以及Mac和iPhone实际备份恢复路径是否会同时恢复这些文件。

### 六、研究收据

| 字段 | 内容 |
|---|---|
| ID | `V20261221_DUAL_STORE_ROLLBACK` |
| 研究轨 | V4 |
| 状态 | MECHANISM_REPRODUCED |
| 实际源码读取 | 3次 |
| 独立磁盘数据库实验 | 8组 |
| 单文件异常回退阻断 | 4/4 |
| 双文件回退反例 | 2组 |
| 原生平台动态执行 | NOT_RUN |
| 真实数据及真实使用 | NOT_RUN |
| 真机验证 | NOT_RUN |
| 消费者 | 离线存储、隐私撤回、备份恢复 |
| 科学准入 | NOT_ADMITTED |
| 新增付费 | 0 |
| 额度消耗 | 未知 |

### 七、下一游标与执行缺口

**下一游标：正式威胁模型与系统级备份边界。** 优先核验 `_EXTERNAL_BACKUPS` 的具体定义、个人数据恢复说明及Mac和iPhone持久化接口，判断外部备份回退是否已经被明确列为系统保障范围之外的风险。

备用项：使用两个独立SQLite连接执行授权撤回与资金预留的并发竞争实验，检验事务序列化是否能够阻止撤回完成后的新增资金承诺。

本轮自行选择了简化的授权账本及内容摘要模型，实际执行了磁盘文件恢复，但未复现CG11完整签名认证、密钥管理、文件权限及实体日志验证。两组反例属于机制级证据，尚不能认定为CG11生产缺陷。

主项源码读取及独立动态实验已经完成，完整复算底稿保留于本报告。固定独立协议、最新main的HEAD及授权归档目录尚未核实，未尝试远端写入及回读，同步门禁仍未闭合。

未修改生产代码、冻结资产或仓库，未启动Codex。

整合复算补记：重新读取候选指定源码 700 至 980 行（相同 blob）；独立简化脚本本次用 SQLite 3.55.0 重新执行，8 个业务结果与历史报告一致。尚未核验候选实际恢复路径与正式威胁模型；不构成生产缺陷定论。不包含私有留出、真实个人记录或密钥。

## 本次整合复算

原始原创计算底稿另存为 `replay.py`。整合运行版本：v24.24.0；Python 3.12.16；3.55.0。实际退出码 0；输出如下。

```text
update 0 0 True v2
update 0 1 True reject
update 1 0 True reject
update 1 1 True v1
revoke 0 0 True reject
revoke 0 1 True reject
revoke 1 0 True reject
revoke 1 1 True v1
3.55.0
```
