"""Replay only the six reviewed, hash-pinned local synthetic studies, using Node 24."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def replay():
    model = ROOT / "models/v15_sequence_zh.json"
    if sha256(model.read_bytes()).hexdigest() != "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5":
        raise ValueError("model changed")
    records = json.loads((ROOT/"reports/CG09_RESEARCH.json").read_text())
    with TemporaryDirectory() as folder:
        path = Path(folder)/"study.cjs"
        for record in records:
            raw = (ROOT.parents[1]/record["path"]).read_bytes()
            if sha256(raw).hexdigest() != record["sha256"]:
                raise ValueError("study changed")
            source = raw.decode()
            script = source.split("```js\n")[-1].split("```")[0].encode()
            if sha256(script).hexdigest() != record["script_sha256"]:
                raise ValueError("reproducer changed")
            path.write_bytes(script)
            observed = json.loads(check_output([
                "node","--permission",f"--allow-fs-read={path}",f"--allow-fs-read={model}",
                str(path),str(model)],timeout=600))
            expected = json.loads(source.split("```json\n")[-1].split("```")[0])
            if observed != expected:
                raise ValueError(record["path"])
            print(record["path"],"PASS")


if __name__ == "__main__":
    replay()
