"""Trace fictional budget and non-budget option labels before host fallback."""
import json

from diagnose_cr04_revisions import call
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_language import interpret

CASES = (
    ("quoted_budget", "「本月预算500元以内，或者下月提供接送才考虑」只是举例。", ()),
    ("example_budget", "本月预算500元以内，或者下月提供接送才考虑，这只是举例。", ()),
    ("quoted_choice", "「坐公交或者步行」只是举例。", ()),
    ("example_choice", "坐公交或者步行，这只是举例。", ()),
    ("reported_budget", "同事说本月预算500元以内，或者下月提供接送才考虑。", ()),
    ("epistemic", "预算500元以内，或许会提供接送才考虑。", ()),
    ("choice", "我该选坐公交还是步行？", ("坐公交", "步行")),
    ("named_choice", "我该选「方案甲」，还是「方案乙」？", ("方案甲", "方案乙")),
)


def main():
    hub = ConversationHub()
    rows = {}
    for name, text, expected in CASES:
        interpretation = interpret(text, compose=True)
        view = call(hub, "start", question=text)
        rows[name] = {
            "text": text, "expected_explicit_options": expected, "parser_options": interpretation["options"],
            "host_options": [row["label"] for row in view["options"]],
            "blockers": [row["reason"] for row in view["semantic"]["blocking_obligations"]],
            "analysis": view["analysis"] is not None,
        }
        assert not rows[name]["analysis"]
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
