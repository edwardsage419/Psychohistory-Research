"""Replay budget alternatives whose branches have different time scopes."""
import json

from diagnose_cr04_revisions import call
from psychohistory.decision_conversation import ConversationHub

CASES = {
    "bounded": "预算500元以内，或者提供接送才考虑。",
    "time_before_budget": "本月预算500元以内，或者下月提供接送才考虑。",
    "time_after_budget": "预算本月500元以内，或者下月提供接送才考虑。",
    "two_periods": "本月预算500元以内，或者下月预算800元以内才考虑。",
    "recurring": "每月预算500元以内，或者每周补贴100元才考虑。",
    "open_alternative": "本月预算500元以内，或下月提供接送。",
    "conjunction": "本月预算500元以内，且下月预算800元以内。",
    "epistemic_control": "本月预算500元以内。下月或许提供接送。",
    "global_control": "预算500元以内。",
}


def main():
    hub = ConversationHub()
    rows = {}
    for name, text in CASES.items():
        view = call(hub, "start", question=text)
        claims = [{"kind": row["kind"], "field": row["field"], "source": row["source"]}
                  for row in view["claims"]]
        rows[name] = {
            "text": text, "claims": claims,
            "blockers": [{key: item[key] for key in ("reason", "source")}
                         for item in view["semantic"]["blocking_obligations"]],
            "question": view["summary"]["question"],
            "analysis": view["analysis"] is not None,
        }
        assert not rows[name]["analysis"]
    assert rows["bounded"]["blockers"] == [{"reason": "VERIFY_EXPRESSION", "source": CASES["bounded"][:-1]}]
    assert rows["global_control"]["claims"][0]["field"] == "cost_max"
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
