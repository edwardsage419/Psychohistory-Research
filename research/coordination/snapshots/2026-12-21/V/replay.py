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
