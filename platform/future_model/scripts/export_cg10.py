"""Public, synthetic trial only."""
import json
from dataclasses import asdict
from pathlib import Path
from psychohistory.event_graph import Record, VERSION, replay


def snapshot():
    rows = [Record(name, name, kind, "author-fixture", 1, 1, 0, 1, 0, 1,
                   quantities=(("me:1:CNY", amount), ("me:1:min", minutes)))
            for name, kind, amount, minutes in [
                ("capacity", "capacity", 70, 120), ("course", "plan", 40, 75), ("trip", "plan", 35, 30)]]
    return dict(schema=VERSION, authority="NONE", generation=1,
                events=list(map(asdict, rows)), expected=replay(rows, 1, "trial"))


if __name__ == "__main__":
    Path("../mobile/tests/cg10.json").write_text(json.dumps(snapshot(), indent=2)+"\n")
