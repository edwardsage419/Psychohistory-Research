"""Check stale witness rejection against independent payment and progress changes."""
from dataclasses import asdict
from hashlib import sha256
import json

from diagnose_cr08_payment_identity import qualification, solve

STAGES = (
    ("initial", 0, 0, 0, 6000, False, "absent", "FEASIBLE"),
    ("paid", 0, 1, 0, 4000, False, "exact", "FEASIBLE"),
    ("completed", 0, 1, 1, 4000, True, "exact", "FEASIBLE"),
    ("corrected_amount", 0, 2, 1, 5000, True, "partial", "REVIEW"),
    ("corrected_back", 0, 3, 1, 4000, True, "exact", "FEASIBLE"),
    ("completion_withdrawn", 0, 3, 2, 4000, False, "exact", "FEASIBLE"),
    ("refunded", 0, 4, 2, 6000, False, "refunded", "FEASIBLE"),
    ("next_day_unverified", 1, 4, 2, 6000, False, "refunded", "REVIEW"),
)


def project(day, ledger, progress, budget, completed, payment_status):
    scope = {"day": day, "ledger_revision": ledger, "progress_revision": progress,
             "budget_minor": budget, "prep_complete": completed, "payment_status": payment_status}
    digest = sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    qualified = payment_status == "FEASIBLE"
    if day or completed and not qualified:
        return {"scope": scope, "scope_sha256": digest, "status": "REVIEW", "witness": None, "authority": "NONE"}
    witness = solve(budget, completed, qualified)
    return {"scope": scope, "scope_sha256": digest, "status": "FEASIBLE" if witness else "INFEASIBLE",
            "witness": asdict(witness) if witness else None, "authority": "NONE"}


def matches(receipt, current):
    return current["witness"] is not None and receipt == current


def main():
    receipts, obsolete = {}, []
    for name, day, ledger, progress, budget, completed, payment, expected in STAGES:
        current = project(day, ledger, progress, budget, completed, qualification(payment))
        assert current["status"] == expected
        assert not any(matches(old, current) for old in receipts.values())
        obsolete.extend(f"{previous}->{name}" for previous, old in receipts.items() if old["witness"])
        assert matches(current, current) == (expected == "FEASIBLE")
        receipts[name] = current
    assert receipts["completed"]["witness"] == receipts["corrected_back"]["witness"]
    assert receipts["completed"]["scope_sha256"] != receipts["corrected_back"]["scope_sha256"]
    assert receipts["paid"]["witness"] == receipts["completion_withdrawn"]["witness"]
    assert receipts["paid"]["scope_sha256"] != receipts["completion_withdrawn"]["scope_sha256"]
    print(json.dumps({"receipts": receipts, "stale_witness_rejections": len(obsolete)}, indent=2))


if __name__ == "__main__":
    main()
