"""Offline author diagnostic only. Use the exact previously fetched public Git objects."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[3]
CG11="9b2695b698ad9a7ce69807cc0fb28f29a41bf28c"
MANUAL="591820deb601b094c85eddee59205b624e6e458d"
PREFIX="research/product_first/manual"


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def run():
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        paths=git("ls-tree","-r","--name-only",MANUAL,PREFIX).decode().splitlines()
        files={(f.split("/")[-2],Path(f).name):f for f in paths if "/PF_MANUAL_" in f}
        def read(i,name):
            return git("show",MANUAL+":"+files[f"PF_MANUAL_{i:03}",name])
        receipt=json.loads(read(32,"runtime_receipt.json"))
        for row in receipt["modules"]:
            i=int(row["source"].split("/")[0][2:])
            name=Path(row["source"]).name
            raw=git("show",CG11+":platform/future_model/src/psychohistory/"+name) if i==4 else read(i,name)
            assert sha256(raw).hexdigest()==row["sha256"]
        subprocess.run(["tar","-x","-C",d],input=git("archive",CG11,"platform/future_model/src"),check=True)
        for i in (6,7,9,10,11,12,13,14,23,24,25,28):
            for row in receipt["modules"]:
                if row["source"].startswith(f"pf{i}/"):
                    name=Path(row["source"]).name
                    (tmp/name).write_bytes(read(i,name))
        script=tmp/"diagnostic.py"
        script.write_bytes(read(33,script.name))
        out=subprocess.check_output([sys.executable,str(script)],cwd=d,
            env=dict(os.environ,PYTHONPATH=str(tmp/"platform/future_model/src"),PYTHONDONTWRITEBYTECODE="1"))
        checksum=sha256(out).hexdigest()
        assert checksum=="b133a4a1a765aa67c980c7c24a9e750aba10b0e3c19a063192b828ca11732a40"
        return dict(manual=MANUAL,cg11=CG11,receipt_matches=len(receipt["modules"]),
                    output_sha256=checksum,public_module_only=json.loads(out)["summary"])


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
