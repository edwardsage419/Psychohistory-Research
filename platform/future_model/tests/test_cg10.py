from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from itertools import permutations

import pytest
from psychohistory.event_graph import Record, Subscriber, replay


def event(uid, kind, **kw):
    return Record(uid, uid, kind, "fixture", 1, 1, 1, 2, 1, 3, **kw)


def test_incremental():
    cash, time = "self:0:CNY", "self:0:min"
    card = event("v1", "method")
    cap = event("cap", "capacity", quantities=((cash, 10), (time, 4)))
    a = event("a", "plan", dependencies=("v1",), quantities=((cash, 6), (time, 1)))
    b = event("b", "plan", quantities=((cash, 5),))
    fix = replace(b, uid="b2", replaces="b", version=2, quantities=((cash, 3),))
    stream = [cap, card, a, b, fix]
    for order in permutations(stream):
        sub = Subscriber()
        for i in range(1, 6):
            snap = order[:i]
            assert sub.refresh(snap, 1, i)["plans"] == replay(snap, 1, "trial")
    sub = Subscriber()
    assert sub.refresh(stream[:-1], 1, 1)["plans"]["a"][cash] == 1
    assert sub.refresh(stream, 1, 2)["recomputed"] == [cash]
    sub.cells[time] = ("broken",)
    assert sub.refresh(stream+[a], 1, 2)["recomputed"] == [time]
    with ThreadPoolExecutor(4) as pool:
        assert all(not r["recomputed"] for r in pool.map(lambda _: sub.refresh(stream, 1, 2), range(12)))
    with pytest.raises(ValueError):
        sub.refresh(stream+[replace(a, kind="delete")], 1, 3)
    assert sub.refresh(stream, 1, 2)["plans"] == replay(stream, 1, "trial")
    for op in ("withdraw", "delete", "method"):
        changed = stream + [replace(card, uid="v2", kind=op, version=2, replaces="v1")]
        assert "a" not in Subscriber().refresh(changed, 1, 3)["plans"]
    assert not sub.refresh(stream, 2, 0)["plans"]
    with pytest.raises(ValueError):
        sub.refresh(stream, 1, 4)
    with pytest.raises(ValueError):
        event("p", "proposal", branch="live")
