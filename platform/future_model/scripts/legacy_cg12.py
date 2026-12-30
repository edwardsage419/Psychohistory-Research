"""Use the exact #79 sources on a fictional, private, isolated copy. Never opens a user database."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from psychohistory.local_desk import Desk

BASE="9b2695b698ad9a7ce69807cc0fb28f29a41bf28c"
ROOT=Path(__file__).resolve().parents[3]
SCRIPT="""
import json,sys
from pathlib import Path
from psychohistory.decision_records import DecisionRecords
from psychohistory.continuity import journal
store=DecisionRecords(Path(sys.argv[1]))
if sys.argv[2]=="create":
    epoch=store.grant()["epoch"]
    journal(store,epoch,0,"bind","legacy","虚构旧计划",confirmed=True)
epoch=store.status()["epoch"]
view=journal(store,epoch,0,"read","",None,confirmed=True)
assert list(view["entities"])==["legacy"]
print(view["revision"])
"""


def check():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        tree=root/"old-src"
        tree.mkdir()
        archive=subprocess.check_output(["git","archive",BASE,"platform/future_model/src"],cwd=ROOT)
        subprocess.run(["tar","-x","-C",str(tree)],input=archive,check=True)
        def old(path,op="read"):
            return int(subprocess.check_output([sys.executable,"-c",SCRIPT,str(path),op],
                cwd=root,env=dict(os.environ,PYTHONPATH=str(tree/"platform/future_model/src"))))
        original=root/"original"
        assert old(original,"create")==1
        desk=Desk(root/"new")
        shutil.copytree(original,desk.store.root)
        state=desk.run({"op":"open"})
        def request(op,**payload):
            nonlocal state
            state=desk.run(dict(op=op,session=state["session"],revision=state["revision"],**payload))
        request("ask",text="本月预算800人民币，灯具200人民币，桌椅300人民币")
        request("review",action="save")
        request("confirm",action="save",confirm=True,challenge=state["review"]["challenge"])
        assert state["generation"]==2
        rollback=root/"rollback"
        shutil.copytree(original,rollback)
        result=dict(cg11_original=old(original),cg12_copy=state["generation"],
                    legacy_read_on_second_copy=None,cg11_rollback=old(rollback))
        other=root/"second"
        shutil.copytree(desk.store.root,other)
        result["legacy_read_on_second_copy"]=old(other)
        assert result["cg11_original"]==result["cg11_rollback"]==1 and result["legacy_read_on_second_copy"]==2
        return result


if __name__=="__main__":
    print(json.dumps(check()))
