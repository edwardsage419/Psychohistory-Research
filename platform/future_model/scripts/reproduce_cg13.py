"""Run only pinned public synthetic scripts, separate from application and private stores."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from subprocess import check_output
import sys
import tarfile
from tempfile import TemporaryDirectory

from psychohistory.local_desk import Desk

BASE = "8e7fd992002f62cb8156053fb45e0737a717e849"
MANUAL = "0cf6438e5105d899fdde5476e5f13f9c238eb5f8"
ADDITION = "910e505e11adb933855c6b92f4662067349e9998"
ROOT = Path(__file__).resolve().parents[3]
PROJECT = ROOT/"platform/future_model"
REPORT = PROJECT/"reports/cg13"
CREATE = """
from pathlib import Path
from psychohistory.local_desk import Desk
d = Desk(Path("legacy"))
state = d.run(dict(op="open"))
def run(op,**kw):
    global state
    state = d.run(dict(op=op,session=state["session"],revision=state["revision"],**kw))
run("ask",text="本月有500元，其中200元未到账，买书架400元，够吗？")
run("grant",confirm=True)
run("review",action="save")
run("confirm",action="save",confirm=True,challenge=state["review"]["challenge"])
assert state["trial"]["status"]=="TOTAL_ONLY"
"""


def replay(tmp):
    assert sys.version_info[:2]==(3,12) and __debug__
    prefix = "research/product_first/manual/"
    frozen = dict(line.split()[::-1] for line in (REPORT/"inputs.sha256").read_text().splitlines())
    for name,expected in frozen.items():
        if name.startswith("reports/"):
            raw = (PROJECT/name).read_bytes()
        else:
            version = ADDITION if name=="PF40.py" else MANUAL
            folder = ("2026-12-31/PF_MANUAL_034/" if name in ("results.json","probe.py")
                      else "2026-12-31/" if name=="PF_MANUAL_035.py" else "2027-01-01/")
            raw = check_output(["git","show",version+":"+prefix+folder+name],cwd=ROOT)
            (tmp/("pf35.py" if name=="PF_MANUAL_035.py" else name)).write_bytes(raw)
        assert sha256(raw).hexdigest()==expected
    tree = "platform/future_model/src"
    archive = check_output(["git","archive",BASE,tree],cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(tmp,filter="data")
    def run(*args,source=tmp/tree):
        env = dict(os.environ,PYTHONPATH=os.pathsep.join(map(str,[source,tmp])),PYTHONDONTWRITEBYTECODE="1")
        return check_output([sys.executable,"-B",*args],cwd=tmp,env=env)
    reference = (tmp/"results.json").read_bytes()
    actual = run("probe.py")
    assert actual==(REPORT/"cg12_actual.json").read_bytes()
    assert json.loads(actual)==dict(json.loads(reference),python=json.loads(actual)["python"])
    candidate = run("probe.py",source=PROJECT/"src")
    assert candidate==(REPORT/"candidate.json").read_bytes()
    logs = {}
    for name in ["pf35.py",*(f"PF{i}.py" for i in range(36,41))]:
        args = ["results.json"] if name in ("pf35.py","PF37.py") else []
        logs[name] = run(name,*args).decode().splitlines()
    run("-c",CREATE)
    d = Desk(tmp/"legacy")
    state = d.run(dict(op="open"))
    def snapshot():
        payload = json.loads(d.run(dict(op="export",confirm=True))["backup"]["payload"])
        del payload["exported_at"]
        return payload
    first = snapshot()
    def call(op,**kw):
        nonlocal state
        state = d.run(dict(op=op,session=state["session"],revision=state["revision"],**kw))
        return state["trial"]
    legacy = call("resume")
    assert legacy["status"]=="NEEDS_REVIEW" and legacy["original_status"]=="TOTAL_ONLY"
    assert legacy["dimensions"]["cash"]["remaining"]==10000
    for action in ("save","reserve"):
        try:
            call("review",action=action)
        except ValueError:
            continue
        raise AssertionError(action)
    corrected = call("ask",text="本月有500元，其中200元未到账，买书架400元，够吗？")
    assert corrected["dimensions"]["cash"]["remaining"]==-10000
    assert snapshot()==first
    return dict(old_sha256=sha256(actual).hexdigest(),candidate_sha256=sha256(candidate).hexdigest(),
                byte_equal=reference==actual,reference_python=json.loads(reference)["python"],
                actual_python=json.loads(actual)["python"],same_except_python=True,public=logs,
                migrated=dict(status=legacy["status"],original=10000,trial=-10000,unchanged=True))


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        print(json.dumps(replay(Path(folder)),ensure_ascii=False,indent=2))
