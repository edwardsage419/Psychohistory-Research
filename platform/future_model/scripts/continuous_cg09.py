"""Fictional end-to-end v9 decision and consented entity trials."""
import json
from tempfile import TemporaryDirectory
from pathlib import Path

from psychohistory.decision_conversation_api import create_conversation_root, invoke
from verify_cg09 import BASE


def run(root, name):
    hub = create_conversation_root(root)
    epoch = hub.records.grant()["epoch"]
    def call(op, **kw):
        return invoke(hub, op, kw, release=True)
    def session(view):
        return {k:view[k] for k in ("session_id","revision","session_instance")}
    def event(n, op, value=None, **kw):
        return call("entity_event",revision=n,epoch=epoch,operation=op,
                    ref="demo",confirmed=True,value=value,**kw)
    def answer(view):
        return view["semantic"]["decision_query"]["outcomes"]["@joint"]

    v = call("start",question=BASE.replace("课程",name))
    assert answer(v) == "FAIL"
    v = call("turn",**session(v),text="它改为40人民币")
    assert answer(v) == "UNKNOWN"
    v = call("turn",**session(v),text="它指的是"+name)
    assert answer(v) == "PASS"
    first = call("save",**session(v),epoch=epoch,save_confirmed=True)
    event(0,"bind",name)
    option = next(o for o in first["state"]["options"] if o["label"] == name)
    event(1,"attach",option["id"],plan_id=first["decision_id"],plan_revision=1)
    event(2,"predict",50)
    event(3,"baseline",60)
    v = call("turn",**session(v),text="学习账户改为30人民币")
    assert answer(v) == "FAIL"
    second = call("save",**session(v),epoch=epoch,save_confirmed=True)
    assert second["revision"] == 2
    assert not event(4,"read")["entities"]["demo"]["plans"][first["decision_id"]]["current"]
    v = call("turn",**session(v),text="学习账户改为45人民币")
    assert answer(v) == "PASS"
    event(4,"act",1)
    event(5,"observe",57)
    event(6,"observe",55)
    result = event(7,"review")
    assert result["rolling"][0]["error"] == 5
    event(7,"withdraw")
    assert event(8,"review")["events"] == []
    return dict(task=name,outcomes=["FAIL","UNKNOWN","PASS","FAIL","PASS"],
                stale_attachment=True,error=5,withdrawn=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps([run(Path(tmp)/name,name) for name in ("求职准备","课程","采购")],
                         ensure_ascii=False,indent=2))
