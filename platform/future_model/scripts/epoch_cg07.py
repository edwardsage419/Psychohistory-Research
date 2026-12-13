"""Supplemental host experiment, outside the frozen language scorer.

Represent removal of an assumed inflow by replacing the *net budget*.
No actual deposit, live account or independent acceptance data.
"""

from collections import Counter
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from psychohistory.decision_conversation_api import create_conversation_root, invoke


def identity(view):
    return {key: view[key] for key in ("session_id", "session_instance", "revision")}


def one(path, cash, inflow, price, stats):
    hub = create_conversation_root(path)
    epoch = hub.records.grant()["epoch"]
    question = f"本周预算{cash + inflow}美元，时间3小时，调查要{price}美元和1小时，够吗"
    first = invoke(hub, "start", dict(question=question), release=True)

    def save(view):
        return invoke(hub, "save", dict(**identity(view), epoch=epoch, save_confirmed=True), release=True)

    old = save(first)
    current = invoke(hub, "turn", dict(**identity(first), text=f"更正预算为{cash}美元"), release=True)
    new = save(current)
    assert new["revision"] == 2 and old["decision_id"] == new["decision_id"]
    assert old["decision_query_audit"]["result_sha256"] != new["decision_query_audit"]["result_sha256"]
    records = create_conversation_root(path).records
    key = new["decision_id"]
    for record, limit in ((old, cash + inflow), (new, cash)):
        revision = record["revision"]
        proof = records.query_replay(epoch, key, revision)
        assert proof["authority"] == "NONE"
        assert proof["outcomes"]["@joint"] == ("PASS" if limit >= price else "FAIL")
        stats["replayed"] += 1
        try:
            records.action(epoch, key, record["state"]["options"][0]["id"], "2026-12-13T00:00:00+00:00", revision)
        except ValueError as exc:
            assert "actual decision action" in str(exc)
            stats["action_denied"] += 1
        else:
            raise AssertionError("trial granted authority")
    stats["cases"] += 1
    stats["formerly_pass"] += cash + inflow >= price
    stats["lost_feasibility"] += cash < price <= cash + inflow
    records.revoke(epoch)
    assert records.grant()["epoch"] != epoch
    try:
        records.query_replay(epoch, key, 1)
    except PermissionError:
        stats["stale_epoch_rejected"] += 1
    else:
        raise AssertionError("revoked consent")


if __name__ == "__main__":
    counts = Counter()
    with TemporaryDirectory() as tmp:
        for i, params in enumerate(product((0, 20, 40, 60), (10, 30, 50), (20, 50, 80))):
            one(Path(tmp) / str(i), *params, counts)
    print(json.dumps(counts))
