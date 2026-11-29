"""Check route key isolation against the actual immutable evidence ledger."""
import json

from psychohistory.decision_evidence import EvidenceLedger, confirm_claim, draft_claims, withdraw_claims
from psychohistory.decision_language import interpret
from psychohistory.decision_semantics import native_numeric_bound


def payload(text):
    [frame] = interpret(text, compose=True)["semantic"]["frames"]
    bound = frame["destination_bound"]
    timing = bound.get("time_scope", {}).get("source", "")
    scope = bound.get("scope", {}).get("source", "")
    return {"kind": "fact", "role": "route_bound", "field": f"route_walk_max:{timing}:{scope}",
            "subject": bound["destination"]["source"], "value": bound["duration"]["lower"],
            "unit": "minute", "source": frame["source"],
            "metadata": {"scope": "source-confirmed-inclusive-upper", "channel": "user_self_report"}}


def denied(action):
    try:
        action()
    except ValueError:
        return True
    raise AssertionError("Unqualified route revision accepted")


def main():
    rows = [payload(text) for text in (
        "工作日必须离车站步行十五分钟以内。",
        "周末必须离车站步行十分钟以内。",
        "周末必须离诊所步行八分钟以内。",
    )]
    assert len({(row["field"], row["subject"]) for row in rows}) == 3
    assert all(not native_numeric_bound(row["field"]) for row in rows)
    ledger = draft_claims(EvidenceLedger(), [*rows, rows[0]], source_revision=1)
    assert len(ledger.entries) == 3
    ids = [entry.claim_id for entry in ledger.entries]
    for claim_id in ids:
        ledger = confirm_claim(ledger, claim_id)
    revised = {**rows[1], "value": "12", "role": "revision", "source": "周末车站的步行上限改为十二分钟"}
    for wrong in (ids[0], ids[2]):
        invalid = {**revised, "metadata": {**revised["metadata"], "revision_binding": {"prior_claim_id": wrong}}}
        denied(lambda: draft_claims(ledger, [invalid], source_revision=2))
    revised["metadata"] = {**revised["metadata"], "revision_binding": {"prior_claim_id": ids[1]}}
    ledger = draft_claims(ledger, [revised], source_revision=2)
    edit_id = ledger.entries[-1].claim_id
    denied(lambda: confirm_claim(ledger, edit_id))
    ledger = confirm_claim(ledger, edit_id, mode="correct", supersedes=ids[1])
    confirmed = [entry["status"] for entry in ledger.trace()["entries"]]
    assert confirmed == ["USER_CONFIRMED", "SUPERSEDED", "USER_CONFIRMED", "USER_CONFIRMED"]
    ledger = withdraw_claims(ledger, [edit_id], revision=3)
    withdrawn = [entry["status"] for entry in ledger.trace()["entries"]]
    assert withdrawn == ["USER_CONFIRMED", "SUPERSEDED", "USER_CONFIRMED", "WITHDRAWN"]
    print(json.dumps({"distinct_route_keys": 3, "duplicates_ignored": 1, "cross_identity_bindings_rejected": 2,
                      "unqualified_confirm_rejected": True, "after_correction": confirmed,
                      "after_withdrawal": withdrawn}, indent=2))


if __name__ == "__main__":
    main()
