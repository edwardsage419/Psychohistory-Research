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
    "open_global": "预算500元以内，或者提供接送。",
    "open_both_bounds": "预算500元以内，或者预算800元以内。",
    "inner_epistemic": "预算500元以内，或许会提供接送才考虑。",
    "reported": "同事说本月预算500元以内，或者下月提供接送才考虑。",
    "quoted": "「本月预算500元以内，或者下月提供接送才考虑」只是举例。",
    "example_suffix": "本月预算500元以内，或者下月提供接送才考虑，这只是举例。",
    "affirmed_conjunction": "预算500元以内，而且必须提供接送。",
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
            "options": [option["label"] for option in view["options"]],
            "analysis": view["analysis"] is not None,
        }
        assert not rows[name]["analysis"]
        if name in {"open_global", "open_both_bounds"}:
            confirmed = call(hub, "confirm", view, claim_ids=[row["id"] for row in view["claims"] if row["status"] == "PROVISIONAL"],
                             option_ids=[item["id"] for item in view["options"]], accept_context=True)
            assert confirmed["analysis"] is None and not confirmed["claims"]
            rows[name]["partial_confirmation"] = {
                "published": confirmed["analysis"] is not None,
                "confirmed_fields": [row["field"] for row in confirmed["claims"] if row["status"] == "USER_CONFIRMED"],
            }
    assert rows["bounded"]["blockers"] == [{"reason": "VERIFY_EXPRESSION", "source": CASES["bounded"][:-1]}]
    assert rows["global_control"]["claims"][0]["field"] == "cost_max"
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
