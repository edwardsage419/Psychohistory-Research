from datetime import UTC, date, datetime, timedelta
from itertools import product

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from psychohistory.api import create_app
from psychohistory.decision_composition import CompositionScope
from psychohistory.decision_knowledge_updates import PublicFactCache, PublicFactSource
from psychohistory.decision_records import DecisionRecords
from psychohistory.decision_resources import ResourceState
from psychohistory.decision_service import personal_data_root
from test_decision_records import snapshot as saved_decision


TODAY = date(2026, 11, 29)
FIRST, SECOND = "2026-11-29", "2026-11-30"


def resources(cash=4, *, reserve=1, events=(), tasks=(), minutes=(60, 60)):
    return ResourceState.model_validate({
        "as_of": FIRST, "reserve": reserve,
        "cash": {"currency": "CNY", "opening_balance": cash,
                 "balance_includes_through": FIRST, "events": list(events)},
        "capacity": [{"date": when, "minutes": amount}
                     for when, amount in zip((FIRST, SECOND), minutes) if amount is not None],
        "shared_tasks": list(tasks),
    })


def sample(**update):
    return {
        "confirmed": True, "exhaustive": True, "domain_id": "joint-case",
        "first_date": FIRST, "second_date": SECOND, "currency": "CNY",
        "worlds": [
            {"id": "x", "observation": "hidden", "required": ["a"]},
            {"id": "y", "observation": "hidden", "required": ["b"]},
        ],
        "fees": [{"id": "fa", "amount": 1}, {"id": "fb", "amount": 2}],
        "actions": [
            {"id": "a", "completes": ["a"], "fees": ["fa"], "minutes": 30, "slot": "second"},
            {"id": "b", "completes": ["b"], "fees": ["fb"], "minutes": 30, "slot": "second"},
            {"id": "both", "completes": ["a", "b"], "fees": ["fa", "fb"], "minutes": 30},
        ],
        **update,
    }


def scope_for(policy):
    return CompositionScope(
        session_instance="session", revision=1, authorization_epoch="authorization",
        evidence_epoch="evidence", domain_id=policy.domain_id, domain_version="joint-fixture-v1",
        unit=policy.currency, horizon=f"{policy.first_date}/{policy.second_date}",
        exhaustive=policy.exhaustive, worlds=tuple(row.id for row in policy.worlds),
    )


def query(data, state=None, **kwargs):
    from psychohistory.decision_policy import ConditionalPolicyInput, evaluate_conditional_policy

    policy = ConditionalPolicyInput.model_validate(data)
    return evaluate_conditional_policy(state or resources(), policy, scope=scope_for(policy),
                                       current_date=TODAY, **kwargs)


def points(result):
    return [(row["guaranteed_optional"], row["worst_cash"]) for row in result["frontier"]]


def test_paid_answer_can_make_a_policy_possible_and_abstention_can_remove_it():
    data = sample()
    data["actions"].pop()  # The two worlds have no common mandatory action.
    data["questions"] = [{"id": "reveal", "yes_worlds": ["x"], "cost": 1, "minutes": 15}]
    definite = query(data)
    assert definite["status"] == "CONDITIONAL_FEASIBLE"
    assert definite["admission"] == "NOT_ADMITTED"
    assert definite["authority"] == "NONE"
    assert points(definite) == [(False, "1.00")]
    assert definite["without_paid_questions"]["frontier"] == []
    assert definite["without_paid_questions"]["status"] == "NO_GUARANTEED_POLICY"
    assert definite["frontier"][0]["policy"]["question"] == "reveal"
    assert query({**data, "max_unanswered": 1})["status"] == "NO_GUARANTEED_POLICY"
    assert query(data, resources(3))["status"] == "NO_GUARANTEED_POLICY"


@pytest.mark.parametrize(("max_unanswered", "status", "frontier"), [
    (0, "CONDITIONAL_FEASIBLE", [{"guaranteed_optional": False, "worst_cash": "2.00"}]),
    (1, "NO_GUARANTEED_POLICY", []),
])
def test_no_purchase_baseline_retains_free_questions_and_abstention(max_unanswered, status, frontier):
    data = sample(max_unanswered=max_unanswered)
    data["actions"].pop()
    data["questions"] = [{"id": "reveal", "yes_worlds": ["x"], "cost": 0}]
    result = query(data)
    assert result["status"] == status
    assert result["without_paid_questions"] == {"status": status, "frontier": frontier}


def test_delayed_gain_cannot_fund_its_own_investment_or_other_first_day_cost():
    data = sample(
        worlds=[{"id": "x", "observation": "known", "required": ["a"],
                 "gain_after": {"invest": 5}}],
        fees=[{"id": "invest", "amount": 2}, {"id": "work", "amount": 4}],
        actions=[{"id": "invest", "fees": ["invest"], "slot": "first"},
                 {"id": "work", "completes": ["a"], "fees": ["work"], "slot": "second"}],
    )
    assert points(query(data, resources(3))) == [(False, "2.00")]
    assert query(data, resources(2))["status"] == "NO_GUARANTEED_POLICY"
    actual = query({**data, "actions": [data["actions"][0], {**data["actions"][1], "slot": "first"}]},
                   resources(3))
    assert actual["status"] == "NO_GUARANTEED_POLICY"


def test_unqualified_fee_is_unknown_but_known_reserve_failure_is_definite():
    data = sample(fees=[{"id": "fa", "amount": 1}, {"id": "fb"}])
    assert query(data)["status"] == "UNKNOWN"
    assert query(data, resources(1))["status"] == "NO_GUARANTEED_POLICY"
    resolved = query(data, resources(0))
    assert resolved["status"] == "NO_GUARANTEED_POLICY"
    assert resolved["frontier"] == []


def test_paid_shared_fee_is_charged_once_and_never_refunded_by_policy():
    data = sample(
        worlds=[{"id": "x", "required": ["a"]}], optional_goal="b",
        fees=[{"id": "shared", "amount": 1}, {"id": "extra", "amount": 1}],
        actions=[{"id": "a", "completes": ["a"], "fees": ["shared"]},
                 {"id": "b", "completes": ["b"], "fees": ["shared", "extra"]}],
    )
    assert points(query(data)) == [(False, "3.00"), (True, "2.00")]
    data["fees"][0]["reflected_payment_id"] = "purchase"
    payment = {"id": "purchase", "kind": "actual_expense", "amount": 1,
               "date": FIRST, "source": "receipt"}
    assert points(query(data, resources(events=[payment]))) == [(False, "4.00"), (True, "3.00")]
    refund = {"id": "refund", "kind": "actual_refund", "amount": 1, "refund_of": "purchase",
              "date": FIRST, "source": "receipt"}
    assert query(data, resources(events=[payment, refund]))["status"] == "UNKNOWN"


def test_opening_ledger_ignores_forecast_and_existing_tasks_compete_for_time():
    data = sample()
    data["actions"][2]["slot"] = "first"
    predicted = {"id": "estimate", "kind": "estimated_income", "amount": 100, "date": SECOND,
                 "source": "assumption"}
    assert query(data, resources(3, events=[predicted]))["status"] == "NO_GUARANTEED_POLICY"
    task = {"id": "established", "label": "Previously committed work", "total_minutes": 45,
            "completed_minutes": 0, "release": FIRST, "deadline": FIRST, "mode": "splittable"}
    assert query(data, resources(tasks=[task]))["status"] == "NO_GUARANTEED_POLICY"
    assert query(data, resources(minutes=(None, 60)))["status"] == "UNKNOWN"


def test_incomplete_and_inconsistent_domains_are_distinct():
    assert query(sample(exhaustive=False))["status"] == "UNKNOWN_COVERAGE"
    assert query(sample(worlds=[]))["status"] == "CONFLICT"
    with pytest.raises(ValidationError):
        query(sample(actions=[{"id": "a", "fees": ["bogus"]}]))


def test_public_ticket_is_scoped_refreshed_and_versioned_even_for_unchanged_value():
    from psychohistory.decision_policy import policy_parameter_epoch, policy_parameter_scope, ConditionalPolicyInput

    data = sample(fees=[{"id": "fa", "amount": 1}, {"id": "fb", "world_amounts": {"x": 2}}])
    scope = scope_for(ConditionalPolicyInput.model_validate(data))

    def source(version):
        return PublicFactSource("fee-source", "https://example.org/fee.json", "fixture", version, "test", "CNY", 0)

    cache = PublicFactCache([source("v1")])
    payload = b'{"observed_on":"2026-11-29","value":"2"}'
    cache.stage("fee-source", source("v1").url, payload, as_of=TODAY)
    purpose = policy_parameter_scope(scope, "fb", "y")
    epoch = policy_parameter_epoch(scope)
    ticket = cache.qualify("fee-source", purpose, epoch=epoch, verify=lambda *_: True, as_of=TODAY)
    data["fees"][1]["qualification_tickets"] = {"y": ticket}
    qualified = query(data, fact_cache=cache)
    assert points(qualified) == [(False, "1.00")]
    assert qualified["parameter_dependencies"][0]["source_version"] == "v1"
    cache.set_source(source("v2"))
    cache.stage("fee-source", source("v2").url, payload, as_of=TODAY)
    assert query(data, fact_cache=cache)["status"] == "UNKNOWN"
    data["fees"][1]["qualification_tickets"]["y"] = cache.qualify(
        "fee-source", purpose, epoch=epoch, verify=lambda *_: True, as_of=TODAY)
    replacement = query(data, fact_cache=cache)
    assert points(replacement) == points(qualified)
    assert replacement["dependency_sha256"] != qualified["dependency_sha256"]


def test_native_route_uses_current_confirmed_resources_and_rejects_stale_revision(tmp_path):
    client = TestClient(create_app(tmp_path, tmp_path, token="local-test-token"),
                        headers={"Authorization": "Bearer local-test-token"})
    api = "/api/v9/decisions"
    started = client.post(f"{api}/start", json={"question": "我想先核对两个学习安排。"}).json()
    scope = {key: started[key] for key in ("session_id", "session_instance", "revision")}
    snapshot = today_resources()
    stored = client.post(f"{api}/update_resources", json={**scope, "confirmed": True, "resources": snapshot}).json()
    request = sample(first_date=snapshot["as_of"], second_date=snapshot["capacity"][1]["date"])
    rejected = client.post(f"{api}/conditional_policy", json={**scope, "request": request})
    assert rejected.status_code == 422
    result = client.post(f"{api}/conditional_policy", json={**scope, "revision": stored["revision"], "request": request})
    assert result.status_code == 200
    assert result.json()["authority"] == "NONE"
    assert points(result.json()["analysis"]) == [(False, "1.00")]


def today_resources():
    day = datetime.now(UTC).date()
    next_day = day + timedelta(days=1)
    snapshot = resources().model_dump(mode="json")
    snapshot["as_of"] = snapshot["cash"]["balance_includes_through"] = day.isoformat()
    snapshot["capacity"][0]["date"], snapshot["capacity"][1]["date"] = day.isoformat(), next_day.isoformat()
    return snapshot


def test_native_policy_consumes_permissioned_snapshot_and_rejects_after_revoke(tmp_path):
    source = today_resources()
    records = DecisionRecords(personal_data_root(tmp_path))
    epoch = records.grant()["epoch"]
    state, analysis = saved_decision()
    records.save(epoch, state, analysis, resource_state=source)
    grant = {"epoch": epoch, "decision_id": state["decision_id"]}
    token = "local-policy-test-token"
    api = "/api/v9/decisions"
    with TestClient(create_app(tmp_path, tmp_path, token=token), headers={"Authorization": f"Bearer {token}"}) as client:
        created = client.post(f"{api}/start", json={"question": "我想核对下一次学习费用。"}).json()
        scope = {key: created[key] for key in ("session_id", "session_instance", "revision")}
        permission = client.post(f"{api}/resource-grant", json={**grant, "confirmed": True}).json()
        reuse = {**grant, "reuse_epoch": permission["reuse_epoch"]}
        response = client.post(f"{api}/reuse_resources", json={**scope, **reuse})
        assert response.status_code == 200, response.text
        scope["revision"] = response.json()["revision"]
        request = sample(first_date=source["as_of"], second_date=source["capacity"][1]["date"])
        response = client.post(f"{api}/conditional_policy", json={**scope, "request": request})
        assert response.status_code == 200, response.text
        assert points(response.json()["analysis"]) == [(False, "1.00")]
        assert client.post(f"{api}/resource-revoke", json=reuse).status_code == 200
        stale = client.post(f"{api}/conditional_policy", json={**scope, "request": request})
        assert stale.status_code == 404
        assert records.status()["authorized"]  # Reuse revocation leaves bookkeeping consent in place.


def test_native_cash_correction_replaces_actual_debit_and_invalidates_old_policy(tmp_path):
    snapshot = today_resources()
    cash = snapshot["cash"]
    cash["opening_date"] = cash.pop("balance_includes_through")
    cash["covered_through"] = snapshot["as_of"]
    cash["opening_balance"] = "5"
    request = sample(first_date=snapshot["as_of"], second_date=snapshot["capacity"][1]["date"])
    token = "local-correction-test-token"
    api = "/api/v9/decisions"
    with TestClient(create_app(tmp_path, tmp_path, token=token), headers={"Authorization": f"Bearer {token}"}) as client:
        created = client.post(f"{api}/start", json={"question": "我想核对订课费用。"}).json()
        scope = {key: created[key] for key in ("session_id", "session_instance", "revision")}
        stored = client.post(f"{api}/update_resources", json={**scope, "confirmed": True, "resources": snapshot})
        assert stored.status_code == 200, stored.text
        scope["revision"] = stored.json()["revision"]
        initial = client.post(f"{api}/conditional_policy", json={**scope, "request": request}).json()
        assert points(initial["analysis"]) == [(False, "2.00")]

        debit = {"id": "paid-info", "kind": "actual_expense", "date": snapshot["as_of"],
                 "amount": "2", "source": "Fictional receipt"}
        recorded = client.post(f"{api}/record_cash_event", json={**scope, "event": debit, "confirmed": True})
        assert recorded.status_code == 200, recorded.text
        assert client.post(f"{api}/conditional_policy", json={**scope, "request": request}).status_code == 422
        scope["revision"] = recorded.json()["revision"]
        later = client.post(f"{api}/conditional_policy", json={**scope, "request": request}).json()
        assert later["analysis"]["status"] == "NO_GUARANTEED_POLICY"

        corrected = client.post(f"{api}/record_cash_event", json={**scope, "confirmed": True,
                                "corrects": "paid-info", "event": {**debit, "amount": "1"}})
        assert corrected.status_code == 200, corrected.text
        scope["revision"] = corrected.json()["revision"]
        latest = client.post(f"{api}/conditional_policy", json={**scope, "request": request}).json()
        assert latest["dependency_sha256"] != initial["dependency_sha256"]
        assert points(latest["analysis"]) == [(False, "1.00")]


def test_small_correlated_frontiers_match_independent_path_and_threshold_replay():
    world_pairs = tuple(product((0, 1), repeat=2))
    goals = ("a", "b")
    actions = (None, "invest", "a", "b", "all", "optional")
    fee_sets = (set(), {"invest"}, {"shared", "a"}, {"shared", "b"}, {"shared", "a", "b"},
                {"shared", "optional"})
    completed = (set(), set(), {"a"}, {"b"}, {"a", "b"}, {"optional"})
    fees = {"shared": 1, "invest": 1, "a": 1, "b": 2, "optional": 1}
    choices = {"type": frozenset({2, 3}), "goal": frozenset({1, 3})}
    comparisons = 0
    for support, cash, gain, fee, abstention in product(
        ((0,), (1, 2), (0, 3), (0, 1, 2, 3)), range(1, 6), (0, 3), (0, 1), (0, 1),
    ):
        def terminal(worlds, balance, optional, target):
            # Collect valid whole paths separately by world. Then join paths
            # by common first action and equal second action per observed type.
            permitted = {}
            for w in worlds:
                gain_type, goal_id = world_pairs[w]
                permits = set()
                for early, late in product(range(len(actions)), repeat=2):
                    if late == 1 or (early == late and early != 0):
                        continue
                    first_spend = sum(fees[key] for key in fee_sets[early])
                    total_spend = sum(fees[key] for key in fee_sets[early] | fee_sets[late])
                    release = gain if early == 1 and gain_type == 0 else 0
                    fulfills = completed[early] | completed[late]
                    if (balance >= 1 + first_spend and balance + release >= target + total_spend
                            and goals[goal_id] in fulfills and (not optional or "optional" in fulfills)):
                        permits.add((early, late))
                permitted[w] = permits
            return any(all(
                any(all((early, late) in permitted[w] for w in worlds if world_pairs[w][0] == gain_type)
                    for late in range(len(actions))) for gain_type in (0, 1)
            ) for early in range(len(actions)))

        def can_guarantee(worlds, balance, unused, abstentions, optional, target):
            return terminal(worlds, balance, optional, target) or any(
                balance - fee >= 1 and (yes := worlds & choices[key]) and (no := worlds - yes)
                and can_guarantee(yes, balance - fee, unused - {key}, abstentions, optional, target)
                and can_guarantee(no, balance - fee, unused - {key}, abstentions, optional, target)
                and (not abstentions or can_guarantee(worlds, balance - fee, unused - {key},
                                                      abstentions - 1, optional, target))
                for key in unused
            )

        worlds = frozenset(support)
        expected = {}
        for optional, target in product((False, True), range(1, cash + gain + 1)):
            if can_guarantee(worlds, cash, set(choices), abstention, optional, target):
                expected[optional] = target
            comparisons += 1
        if True in expected and expected[False] <= expected[True]:
            del expected[False]
        payload = sample(
            worlds=[{"id": str(w), "observation": str(world_pairs[w][0]), "required": [goals[world_pairs[w][1]]],
                     "gain_after": {"invest": gain if world_pairs[w][0] == 0 else 0}} for w in support],
            fees=[{"id": key, "amount": value} for key, value in fees.items()],
            actions=[{"id": name, "fees": sorted(fee_sets[i]), "completes": sorted(completed[i]),
                      "slot": "first" if name == "invest" else "either"}
                     for i, name in enumerate(actions) if name is not None],
            optional_goal="optional", max_unanswered=abstention,
            questions=[{"id": key, "cost": fee, "yes_worlds": [str(w) for w in sorted(group & worlds)]}
                       for key, group in choices.items() if group & worlds and worlds - group],
        )
        result = query(payload, resources(cash))
        assert result["frontier_complete"]
        assert points(result) == [(k, f"{v}.00") for k, v in expected.items()], payload
    assert comparisons == 1440


def test_policy_cash_basis_distinguishes_replayed_and_unapplied_events():
    earlier = (TODAY - timedelta(days=1)).isoformat()
    events = [
        {"id": "earlier", "kind": "actual_expense", "amount": 2, "date": earlier, "source": "fictional"},
        {"id": "today", "kind": "actual_expense", "amount": 1, "date": FIRST, "source": "fictional"},
        {"id": "estimate", "kind": "estimated_income", "amount": 100, "date": SECOND, "source": "fictional"},
    ]
    reported = resources(cash=4, events=events).model_dump(mode="python")
    data = sample(fees=[{"id": "fa", "amount": 1, "reflected_payment_id": "today"},
                        {"id": "fb", "amount": 1, "reflected_payment_id": "earlier"}])
    result = query(data, ResourceState.model_validate(reported))
    assert result["cash_basis"] == {
        "kind": "REPORTED_BALANCE", "anchor_date": FIRST, "applied_event_ids": [],
        "unreplayed_actual_event_ids": ["earlier", "today"], "estimated_event_ids": ["estimate"],
    }
    assert result["opening_balance"] == "4.00"
    assert result["fee_payment_evidence"][0] == {
        "fee_id": "fa", "world": "x", "payment_id": "today", "match": "MATCHED", "cash_replayed": False,
    }
    replayed = {**reported, "cash": {**reported["cash"], "balance_includes_through": None,
                                  "opening_date": FIRST, "covered_through": FIRST}}
    result = query(data, ResourceState.model_validate(replayed))
    assert result["cash_basis"] == {
        "kind": "REPLAYED_OPENING_BALANCE", "anchor_date": FIRST, "applied_event_ids": ["today"],
        "unreplayed_actual_event_ids": ["earlier"], "estimated_event_ids": ["estimate"],
    }
    assert result["opening_balance"] == "3.00"

    assert result["fee_payment_evidence"][:2] == [
        {"fee_id": "fa", "world": "x", "payment_id": "today", "match": "MATCHED",
         "cash_replayed": True},
        {"fee_id": "fb", "world": "x", "payment_id": "earlier", "match": "RECONCILIATION_REQUIRED",
         "cash_replayed": False},
    ]
