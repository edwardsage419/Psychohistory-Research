"""Compare descriptive disjunction edges on original-text author fixtures."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

CASES = (
    ("transport", "预算500元以内，或者提供接送才考虑。", ("预算500元以内", "提供接送")),
    ("materials", "预算300元以下或赠送材料才考虑。", ("预算300元以下", "赠送材料")),
    ("two_caps", "预算200元以内或者预算400元以下才考虑。", ("预算200元以内", "预算400元以下")),
    ("quoted", "预算500元以内或者提供接送才考虑只是样稿。", None),
    ("reported", "店主说预算500元以内或者提供接送才考虑。", None),
    ("conditional", "如果下雨，预算500元以内或者提供接送才考虑。", None),
    ("three_branches", "预算500元以内或者提供接送或者免押金才考虑。", None),
    ("conjunction", "预算500元以内并且提供接送才考虑。", None),
    ("ordinary_option", "我在青棚或者白棚之间选择。", None),
    ("scoped", "预算500元以内或者提供接送才考虑，仅限夜场。", None),
)
CONNECTOR = re.compile("或者|或")
TERMINAL = re.compile(r"(?P<left>预算[^，,。！？!?]+?(?:以内|以下))[,，]?\s*"
                      r"(?P<link>或者|或)(?P<right>[^，,。！？!?]+)才考虑。")


def edge(left, right):
    return [list(left), list(right)]


def baseline(text):
    match = CONNECTOR.search(text)
    if not match:
        return None
    return edge((0, match.start()), (match.end(), len(text.rstrip("。"))))


def bounded(text):
    match = TERMINAL.fullmatch(text)
    if not match or len(list(CONNECTOR.finditer(text))) != 1:
        return None
    return edge(match.span("left"), match.span("right"))


def evaluate(hub, family, text, fragments):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    expected = [[text.index(word), text.index(word) + len(word)] for word in fragments] if fragments else None
    candidate = bounded(text)
    if expected:
        assert not any(claim["field"] in {"cost", "cost_max"} for claim in state["claims"])
    assert state["analysis"] is None
    native = [item["reason"] for item in turn["obligations"]]
    call(hub, "end", state)
    return {"family": family, "text": text, "expected_edge": expected,
            "first_connective": baseline(text), "bounded_edge": candidate,
            "native_obligation_reasons": native}


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [evaluate(hub, *case) for case in CASES]
    scores = {arm: {"matched_positive": sum(row[arm] == row["expected_edge"] for row in rows if row["expected_edge"]),
                    "false_candidate": sum(row[arm] is not None for row in rows if row["expected_edge"] is None)}
              for arm in ("first_connective", "bounded_edge")}
    print(json.dumps({"cases": rows, "scores": scores}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
