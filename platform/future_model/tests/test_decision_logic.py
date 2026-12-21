from fractions import Fraction
from itertools import combinations_with_replacement, product

from psychohistory.decision_continuity import bind_option_pairs
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import Correction
from psychohistory.decision_language import interpret
from psychohistory.decision_logic import compile_conditions, evaluate_conditions, evaluate_rule


OPTIONS = [{"id": "a", "label": "甲方案", "status": "CONFIRMED"},
           {"id": "b", "label": "乙方案", "status": "CONFIRMED"}]


def turn(text, *, ordered=False):
    semantic = interpret(text, known_options=[o["label"] for o in OPTIONS], compose=True)["semantic"]
    semantic["raw_turn"] = {"revision": 4, "raw_sha256": semantic["raw_sha256"]}
    semantic["ordered_pair"] = [o["label"] for o in OPTIONS] if ordered else None
    semantic["condition_rules"] = compile_conditions(semantic, OPTIONS, text=text)
    return semantic


def claim(subject="甲方案", value="20", field="duration_travel", unit="minute", status="USER_CONFIRMED"):
    return {"id": f"{subject}:{field}", "subject": subject, "value": value, "field": field,
            "unit": unit, "status": status, "kind": "measurement", "evidence_kind": "fact",
            "source": f"{subject}通勤{value}分钟", "source_revision": 2}


def test_composed_logic_has_grounded_atoms_and_reuses_the_same_scoped_quantity():
    statement = "如果甲方案通勤超过15分钟并且（乙方案准确率高于90%或者并非（甲方案通勤超过30分钟）），那么甲方案通勤必须低于20分钟。"
    semantic = turn(statement)
    result, = evaluate_conditions([semantic], [claim()], OPTIONS)
    assert (result["guard_status"], result["status"]) == ("TRUE", "FAIL")
    assert result["authority"] == "NONE"
    rule, = semantic["condition_rules"]
    compound = rule["guard"]
    left, right = compound["operands"]
    assert compound["operation"] == "and" and right["operation"] == "or"
    atom = left["anchor"]
    assert statement[atom["span"]["start"]:atom["span"]["end"]] == "甲方案通勤超过15分钟"
    assert left["key"] == rule["target"]["key"]
    assert result["evidence_ids"] == ["甲方案:duration_travel"]
    assert result["missing_evidence"] == [["b", "accuracy", "ratio", "current"]]


def test_unknown_never_defaults_false_and_ledger_changes_recompute():
    semantic = turn("若甲方案通勤超过一刻钟，甲方案通勤不能超过20分钟，否则甲方案通勤至少10分钟。")
    states = evaluate_conditions([semantic], [claim(status="WITHDRAWN")], OPTIONS)
    assert [(s["guard_status"], s["status"]) for s in states] == [("UNKNOWN", "UNKNOWN")] * 2
    states = evaluate_conditions([semantic], [claim(value="15")], OPTIONS)
    assert [(s["guard_status"], s["status"]) for s in states] == [("FALSE", "INACTIVE"), ("TRUE", "PASS")]
    states = evaluate_conditions([semantic], [claim(value="10..30")], OPTIONS)
    assert [(s["guard_status"], s["status"]) for s in states] == [("POSSIBLE", "POSSIBLE"), ("POSSIBLE", "PASS")]


def test_explicit_joint_support_uses_correlated_worlds_and_preserves_threshold_edges():
    rule, = turn("如果甲方案通勤超过15分钟，那么乙方案通勤不能超过20分钟。")["condition_rules"]
    a, b = tuple(rule["guard"]["key"]), tuple(rule["target"]["key"])
    joint = [{a: (0, 15), b: (21, 30)}, {a: (16, 20), b: (0, 20)}]
    flat = [{a: (0, 20), b: (0, 30)}]
    assert evaluate_rule(rule, joint, complete=True)["status"] == "PASS"
    assert evaluate_rule(rule, flat, complete=True)["status"] == "POSSIBLE"
    assert evaluate_rule(rule, flat, complete=False)["status"] == "UNKNOWN"
    assert evaluate_rule(rule, [{a: (Fraction(15), Fraction(15)), b: (21, 30)}], complete=True)["status"] == "INACTIVE"
    assert evaluate_rule(rule, flat, complete=True, budget=1)["status"] == "UNKNOWN"


def test_unresolved_reference_or_temporal_scope_stays_diagnostic_without_rebinding():
    semantic = turn("如果它通勤超过15分钟，那么甲方案通勤不能超过20分钟。")
    assert evaluate_conditions([semantic], [claim()], OPTIONS)[0]["status"] == "UNKNOWN"
    assert evaluate_conditions([turn("如果前者通勤超过15分钟，那么前者通勤必须低于20分钟。")],
                               [claim()], OPTIONS)[0]["status"] == "UNKNOWN"
    semantic = turn("如果前者通勤超过15分钟，那么前者通勤必须低于20分钟。", ordered=True)
    assert evaluate_conditions([semantic], [claim()], list(reversed(OPTIONS)))[0]["status"] == "FAIL"
    result, = evaluate_conditions([semantic], [claim()], [OPTIONS[1]])
    assert result["status"] == "UNKNOWN"
    result, = evaluate_conditions([semantic], [claim()], [{**OPTIONS[0], "status": "PROVISIONAL"}, OPTIONS[1]])
    assert result["reason"] == "UNCONFIRMED_SUBJECT"
    semantic = turn("如果甲方案下月通勤超过15分钟，那么甲方案通勤必须低于20分钟。")
    assert evaluate_conditions([semantic], [claim()], OPTIONS)[0]["status"] == "UNKNOWN"


def test_pair_declared_later_in_source_cannot_retroactively_bind_an_ordinal():
    relation = "如果前者通勤超过15分钟，那么前者通勤必须低于20分钟。"
    text = relation + "我想在乙方案和甲方案之间选。" + relation
    semantic = interpret(text, known_options=[o["label"] for o in OPTIONS], compose=True)["semantic"]
    bind_option_pairs(text, semantic, [], OPTIONS)
    early, late = compile_conditions(semantic, OPTIONS, text=text, reference_pair=semantic["reference_pair"])
    assert early["reason"] == "UNSUPPORTED_EXPRESSION"
    assert late["guard"]["key"][0] == late["target"]["key"][0] == "b"


def test_booked_period_and_basis_never_borrow_from_an_incompatible_claim():
    semantic = turn("如果甲方案税后月薪高于15000元，那么乙方案每周工时不超过38小时。")
    salary = {**claim(field="income", unit="yuan/month", value="16000"), "source": "甲方案税前月薪16000元"}
    hours = {**claim(subject="乙方案", field="hours", unit="hours/week", value="40"), "source": "乙方案每周工时40小时"}
    result, = evaluate_conditions([semantic], [salary, hours], OPTIONS)
    assert result["status"] == "UNKNOWN"
    assert result["missing_evidence"] == [["a", "income", "yuan/month", "month:税后"]]
    salary["source"] = salary["source"].replace("税前", "税后")
    assert evaluate_conditions([semantic], [salary, hours], OPTIONS)[0]["status"] == "FAIL"
    hours["value"] = "38"
    assert evaluate_conditions([semantic], [salary, hours], OPTIONS)[0]["status"] == "PASS"


def test_monthly_income_cannot_stand_in_for_a_displaced_calendar_month():
    hub = ConversationHub()
    view = hub.start("比较甲方案和乙方案。甲方案：税后月薪16000元。乙方案：每周工时40小时。", release=True)
    view = hub.confirm(
        view["session_id"], view["revision"], session_instance=view["session_instance"],
        option_ids=[option["id"] for option in view["options"]], accept_context=True,
        claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
    )
    view = hub.turn(
        view["session_id"], view["revision"], session_instance=view["session_instance"],
        text="如果甲方案上月税后工资高于15000元，那么乙方案每周工时不超过38小时。",
    )
    displaced, = view["semantic"]["condition_evaluations"]
    assert (displaced["status"], displaced["evidence_ids"]) == ("UNKNOWN", [])
    view = hub.turn(
        view["session_id"], view["revision"], session_instance=view["session_instance"],
        text="如果甲方案税后月薪高于15000元，那么乙方案每周工时不超过38小时。",
    )
    _, recurring = view["semantic"]["condition_evaluations"]
    assert (recurring["status"], len(recurring["evidence_ids"])) == ("FAIL", 2)


def test_displaced_evidence_cannot_populate_a_recurring_income_predicate():
    semantic = turn("如果甲方案税后月薪高于15000元，那么乙方案每周工时不超过38小时。")
    salary = {**claim(field="income", unit="yuan/month", value="16000"), "source": "甲方案上月税后工资16000元"}
    hours = {**claim(subject="乙方案", field="hours", unit="hours/week", value="40"), "source": "乙方案每周工时40小时"}
    result, = evaluate_conditions([semantic], [salary, hours], OPTIONS)
    assert result["status"] == "UNKNOWN"
    assert result["evidence_ids"] == [hours["id"]]


def test_quoted_question_and_hypothetical_separate_from_current_ledger():
    for statement in (
        "老板说，如果甲方案通勤超过15分钟，那么甲方案通勤必须低于20分钟。",
        "如果甲方案通勤超过15分钟，那么甲方案通勤必须低于20分钟？",
        "假设甲方案通勤超过15分钟，那么甲方案通勤必须低于20分钟。",
    ):
        result, = evaluate_conditions([turn(statement)], [claim()], OPTIONS)
        assert result["status"] == "UNKNOWN" and not result["evidence_ids"]


def test_unsupported_future_qualifier_blocks_its_entire_branch():
    for continuation in ("，但仅限明年。", "。这个条件仅限明年。"):
        semantic = turn("如果甲方案通勤超过15分钟，那么甲方案通勤必须低于20分钟" + continuation)
        evaluations = evaluate_conditions([semantic], [claim()], OPTIONS)
        assert evaluations and all(value["status"] == "UNKNOWN" for value in evaluations)
    semantic = turn("如果甲方案通勤超过15分钟，那么甲方案通勤必须低于20分钟，否则继续现状。")
    assert [value["status"] for value in evaluate_conditions([semantic], [claim()], OPTIONS)] == ["FAIL", "UNKNOWN"]


def test_unless_and_suffix_comparison_keep_the_trigger_and_endpoint_direction():
    semantic = turn("除非甲方案通勤低于15分钟，否则乙方案通勤必须在20分钟以内。")
    breached = [claim(value="15"), claim(subject="乙方案", value="21")]
    assert evaluate_conditions([semantic], breached, OPTIONS)[0]["status"] == "FAIL"
    breached[0]["value"] = "14"
    assert evaluate_conditions([semantic], breached, OPTIONS)[0]["status"] == "INACTIVE"
    breached[0]["value"] = "15"
    breached[1]["value"] = "20"
    assert evaluate_conditions([semantic], breached, OPTIONS)[0]["status"] == "PASS"


def test_outer_box_proves_universal_claims_without_inventing_joint_variation():
    semantic = turn("如果甲方案通勤超过15分钟，那么乙方案通勤不能超过20分钟。")
    left = claim(value="10..30")
    right = claim(subject="乙方案", value="10..30")
    result, = evaluate_conditions([semantic], [left, right], OPTIONS)
    assert result["status"] == "UNKNOWN"  # Multiple marginal intervals.
    right["value"] = "10..20"
    assert evaluate_conditions([semantic], [left, right], OPTIONS)[0]["status"] == "PASS"
    assert evaluate_conditions([semantic], [left, right, {**right, "status": "CONFLICT"}],
                               OPTIONS)[0]["status"] == "UNKNOWN"


def test_shared_host_recalculates_a_source_bound_rule_after_correction_and_withdrawal():
    hub = ConversationHub()
    view = hub.start("方案甲：通勤20分钟。方案乙：通勤12分钟。"
                     "如果方案甲通勤超过一刻钟，那么方案甲通勤必须低于20分钟。", release=True)

    def status(snapshot):
        return snapshot["semantic"]["condition_evaluations"][0]["status"]

    def review(snapshot, **kwargs):
        return hub.confirm(
            snapshot["session_id"], snapshot["revision"], session_instance=snapshot["session_instance"],
            option_ids=[item["id"] for item in snapshot["options"]], accept_context=True,
            claim_ids=[item["id"] for item in snapshot["claims"] if item["status"] == "PROVISIONAL"], **kwargs)

    assert status(view) == "UNKNOWN"
    view = review(view)
    assert status(view) == "FAIL"
    old = next(item for item in view["claims"] if item["subject"] == "方案甲")
    view = hub.turn(view["session_id"], view["revision"], "方案甲通勤改为18分钟。",
                    session_instance=view["session_instance"])
    assert status(view) == "UNKNOWN"
    revised = next(item for item in view["claims"] if item["status"] == "PROVISIONAL")
    view = review(view, corrections=[Correction(claim_id=revised["id"], supersedes=old["id"])])
    assert status(view) == "PASS"
    view = hub.withdraw_evidence(view["session_id"], view["revision"], [revised["id"]], confirmed=True,
                                 session_instance=view["session_instance"])
    assert status(view) == "UNKNOWN"


def _author_grid_cases():
    """Compare exact cells with a dense oracle and two simpler alternatives."""
    families = (
        ("如果甲方案运输距离高于1公里，那么乙方案包裹重量不超过1公斤。", Fraction(1000)),
        ("如果甲方案通勤超过1小时，那么乙方案单次时长不超过一小时。", Fraction(60)),
        ("如果甲方案准确率超过一成，那么乙方案准确率不得超过一成。", Fraction(1, 10)),
    )
    counts = {"rectangles": 0, "joint_sets": 0, "midpoint_mismatches": 0, "cartesian_mismatches": 0}
    bounds = list(combinations_with_replacement(range(3), 2))
    corners = list(product((0, 2), repeat=2))

    def oracle(points):
        triggers = [x > 1 for x, _ in points]
        violations = [x > 1 and y > 1 for x, y in points]
        return ("INACTIVE" if not any(triggers) else "PASS" if not any(violations)
                else "FAIL" if all(violations) else "POSSIBLE")

    for expression, scale in families:
        rule, = turn(expression)["condition_rules"]
        a, b = tuple(rule["guard"]["key"]), tuple(rule["target"]["key"])
        for (lo_a, hi_a), (lo_b, hi_b) in product(bounds, repeat=2):
            expected = oracle(list(product(
                (Fraction(x, 2) for x in range(2 * lo_a, 2 * hi_a + 1)),
                (Fraction(y, 2) for y in range(2 * lo_b, 2 * hi_b + 1)),
            )))
            box = {a: (lo_a * scale, hi_a * scale), b: (lo_b * scale, hi_b * scale)}
            assert evaluate_rule(rule, [box], complete=True)["status"] == expected
            counts["rectangles"] += 1
            counts["midpoint_mismatches"] += oracle([((lo_a + hi_a) / 2, (lo_b + hi_b) / 2)]) != expected
        for mask in range(1, 1 << len(corners)):
            points = [values for i, values in enumerate(corners) if mask & (1 << i)]
            expected = oracle(points)
            support = [{a: (x * scale, x * scale), b: (y * scale, y * scale)} for x, y in points]
            assert evaluate_rule(rule, support, complete=True)["status"] == expected
            xs, ys = zip(*points)
            widening = {a: (min(xs) * scale, max(xs) * scale), b: (min(ys) * scale, max(ys) * scale)}
            counts["joint_sets"] += 1
            counts["cartesian_mismatches"] += evaluate_rule(rule, [widening], complete=True)["status"] != expected
    return counts


def test_authored_threshold_grid_preserves_correlation_and_interval_information():
    counts = _author_grid_cases()
    assert counts["midpoint_mismatches"] and counts["cartesian_mismatches"]
