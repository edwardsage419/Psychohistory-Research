"""Four different temporal and financial structures, synthetic signed journal."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from native_cg10 import CASES
from psychohistory.decision_conversation_api import create_conversation_root, invoke

CHANGES = [
    ("面试", "面试改为45分钟", "PASS", 40, 35, 48, 45),
    ("考试", "基础改为90分钟", "PASS", 60, 75, 59, 56),
    ("买菜", "日用账户改为80人民币", "PASS", 15, 10, 22, 19),
    ("维修", "维修改为15分钟", "PASS", 15, 25, 30, 26),
]


def run(root, case, change):
    family, turns, key, expected = case
    task, edit, final, forecast, baseline, first, last = change
    hub = create_conversation_root(root)
    epoch = hub.records.grant()["epoch"]

    def call(op, **params):
        return invoke(hub, op, params, release=True)

    def event(n, op, value=None, **kw):
        return call("entity_event", epoch=epoch, revision=n, operation=op, ref="fiction",
                    confirmed=True, value=value, **kw)

    def session(view):
        return {k:view[k] for k in ("session_id", "session_instance", "revision")}

    def inspect(view):
        semantic = view["semantic"]
        answer = semantic["decision_query"]["outcomes"][key]
        assert semantic["method_comparison"]["status"] == answer
        assert semantic["trial_bindings"]
        return answer

    v = call("start", question=turns[0])
    answers = [inspect(v)]
    for t in turns[1:]:
        v = call("turn", **session(v), text=t)
        answers.append(inspect(v))
    assert answers[-1] == expected
    draft = call("save", **session(v), epoch=epoch, save_confirmed=True)
    opt = next(o for o in draft["state"]["options"] if o["label"] == task)
    event(0, "bind", task)
    event(1, "attach", opt["id"], plan_id=draft["decision_id"], plan_revision=1)
    v = call("turn", **session(v), text=edit)
    answers.append(inspect(v))
    assert answers[-1] == final
    latest = call("save", **session(v), epoch=epoch, save_confirmed=True)
    assert latest["revision"] == 2
    assert not event(2,"read")["entities"]["fiction"]["plans"][draft["decision_id"]]["current"]
    opt = next(o for o in latest["state"]["options"] if o["label"] == task)
    event(2, "attach", opt["id"], plan_id=latest["decision_id"], plan_revision=2)
    for i,(op,value) in enumerate([("predict",forecast),("baseline",baseline),("act",1),
                                   ("observe",first),("observe",last)], 3):
        event(i, op, value)
    report = event(8, "review")
    assert report["rolling"][0]["error"] == last-forecast and report["rolling"][0]["counterfactual"] is None
    assert report["dependency_view"]["active"] == ["4","5","6","8"]
    event(8,"withdraw")
    assert not event(9,"review")["events"]
    return dict(family=family, answers=answers, saved_revisions=2, stale=True, rebound=True,
                trajectory=report["trajectory"], rolling=report["rolling"], withdrawn=True)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        print(json.dumps([run(Path(folder)/c[0], c, e) for c,e in zip(CASES, CHANGES, strict=True)],
                         ensure_ascii=False, indent=2))
