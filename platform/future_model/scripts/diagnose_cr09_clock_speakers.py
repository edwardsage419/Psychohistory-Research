"""Trace schedule-clock assertion eligibility across speaker forms."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


CASES = (
    ("direct", "必须十点前开会。", True),
    ("self", "我要求必须十点前开会。", True),
    ("broker", "中介说必须十点前开会。", False),
    ("chair", "主持人说必须十点前开会。", False),
    ("named", "小林说必须十点前开会。", False),
    ("quote", "主持人说：“必须十点前开会。”", False),
    ("mention", "“必须十点前开会”是会议纪要里的原话。", False),
    ("reset", "主持人说必须十点前开会，但我要求必须十一点前开会。", True),
)


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {name: {"expects_current": expected, **trace(hub, source)}
                for name, source, expected in CASES}
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
