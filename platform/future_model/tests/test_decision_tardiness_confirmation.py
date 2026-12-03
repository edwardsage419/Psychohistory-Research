from datetime import UTC, datetime
import hmac
import json
import sqlite3

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import create_conversation_root, invoke
from psychohistory.decision_evidence import MAX_CLAIMS
from psychohistory import decision_records


PRIOR = "2024年二月选择了骑车上班，实际有三天迟到。坐公交会怎样我不知道。"
CHANGE = "记录更正一下，实际是两天迟到。"
SUBJECT = "2024-02骑车上班"
FIELD = "open_quantity:迟到天数"
DECISION = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。"


def request(hub, op, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, op, body, release=True)


def turn(view):
    return view["semantic"]["turns"][-1]


def candidate(item):
    return {"candidate_id": item["observation"]["id"], "source_revision": item["source_revision"]}


def approve(hub, view, item, **fields):
    return request(hub, "confirm_tardiness_observation", view, **candidate(item), confirmed=True, **fields)


def facts(view):
    return [c for c in view["claims"] if c["field"] == FIELD]


def test_source_confirmation_and_repeated_replacements_preserve_exact_chain():
    hub = ConversationHub(clock=lambda: datetime(2026, 11, 29, tzinfo=UTC))
    before = request(hub, "start", question=PRIOR)
    [observation] = turn(before)["historical_tardiness_observations"]
    with pytest.raises(PermissionError):
        request(hub, "confirm_tardiness_observation", before, **candidate(observation))
    found = approve(hub, before, observation)
    [first] = facts(found)
    assert (first["subject"], first["unit"], first["value"], first["status"]) == (SUBJECT, "day", "3", "USER_CONFIRMED")
    assert first["source"] == "2024年二月选择了骑车上班，实际有三天迟到"
    assert first["metadata"]["tardiness"]["basis_candidate_id"] == observation["observation"]["id"]
    change = request(hub, "turn", found, text=CHANGE)
    receipt = turn(change)["historical_tardiness_revision"]["current"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, change, receipt)
    with pytest.raises(ValueError, match="会话已更新"):
        approve(hub, found, receipt, prior_claim_id=first["id"])
    done = approve(hub, change, receipt, prior_claim_id=first["id"])
    first, second = facts(done)
    assert (first["status"], second["value"], second["supersedes"]) == ("SUPERSEDED", "2", first["id"])

    follow = request(hub, "turn", done, text="记录更正一下，实际有四天迟到。")
    linked = turn(follow)["historical_tardiness_revision"]
    assert linked["prior"]["observation"] == receipt["observation"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, follow, linked["current"], prior_claim_id=first["id"])
    final = approve(hub, follow, linked["current"], prior_claim_id=second["id"])
    first, second, third = facts(final)
    assert [c["status"] for c in (first, second, third)] == ["SUPERSEDED", "SUPERSEDED", "USER_CONFIRMED"]
    assert third["metadata"]["tardiness"]["basis_candidate_id"] == observation["observation"]["id"]
    withdrawn = request(hub, "withdraw_evidence", final, claim_ids=[third["id"]], confirmed=True)
    assert [c["status"] for c in facts(withdrawn)] == ["SUPERSEDED", "SUPERSEDED", "WITHDRAWN"]
    with pytest.raises(ValueError, match="原文已经使用"):
        approve(hub, withdrawn, linked["current"], prior_claim_id=second["id"])
    next_turn = request(hub, "turn", withdrawn, text=CHANGE)
    assert turn(next_turn)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"


def test_original_can_be_confirmed_separately_from_review_without_implicit_replacement():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    after = request(hub, "turn", before, text=CHANGE)
    review = turn(after)["historical_tardiness_revision"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, after, review["current"])
    original_draft, replacement_draft = facts(after)
    assert all(item["status"] == "REVIEW_REQUIRED" and item["confirmed_at"] is None
               for item in (original_draft, replacement_draft))
    assert replacement_draft["prior_ids"] == [original_draft["id"]]
    accepted = approve(hub, after, review["prior"])
    [original, still_pending] = facts(accepted)
    assert (original["id"], original["value"], original["status"]) == (original_draft["id"], "3", "USER_CONFIRMED")
    assert (still_pending["id"], still_pending["status"]) == (replacement_draft["id"], "REVIEW_REQUIRED")
    done = approve(hub, accepted, review["current"], prior_claim_id=original["id"])
    assert [(c["value"], c["status"]) for c in facts(done)] == [("3", "SUPERSEDED"), ("2", "USER_CONFIRMED")]
    assert facts(done)[-1]["id"] == replacement_draft["id"]
    assert facts(done)[-1]["metadata"]["source_proof"] == replacement_draft["metadata"]["source_proof"]


@pytest.mark.parametrize(("original_text", "change_text", "subject"), [
    (PRIOR, CHANGE, SUBJECT),
    ("2024年二月坐公交上班，实际有三天迟到。",
     "2024年二月坐公交上班，记录更正一下，实际是两天迟到。", "2024-02坐公交上班"),
])
def test_explicit_source_pair_replaces_a_preliminary_observation_without_confirming_it(original_text, change_text, subject):
    hub = ConversationHub()
    before = request(hub, "start", question=original_text)
    after = request(hub, "turn", before, text=change_text)
    review = turn(after)["historical_tardiness_revision"]
    prior = candidate(review["prior"])
    [proposal] = [item for item in after["semantic"]["pending_tardiness_confirmations"] if "prior_source" in item]
    assert proposal["prior"] is None and proposal["prior_source"] == {
        **prior, "value": "3", "source": original_text.split("。", 1)[0],
    }
    with pytest.raises(ValueError):
        approve(hub, after, review["current"], prior_source={**prior, "source_revision": prior["source_revision"] + 1})
    with pytest.raises(ValueError):
        approve(hub, after, review["current"], prior_source={**prior, "candidate_id": "0" * 24})
    with pytest.raises(PermissionError):
        request(hub, "confirm_tardiness_observation", after, **candidate(review["current"]), prior_source=prior)
    prior_draft, current_draft = facts(after)
    assert [(item["value"], item["status"], item["confirmed_at"]) for item in (prior_draft, current_draft)] == [
        ("3", "REVIEW_REQUIRED", None), ("2", "REVIEW_REQUIRED", None),
    ]
    assert current_draft["prior_ids"] == [prior_draft["id"]]
    for item in (prior_draft, current_draft):
        proof = item["metadata"]["source_proof"]
        assert proof["revision"] == item["source_revision"] and proof["anchor"]["source"] == item["source"]
    with pytest.raises(ValueError):
        request(hub, "confirm", after, claim_ids=[current_draft["id"]])
    checked = approve(hub, after, review["current"], prior_source=prior)
    original, current = facts(checked)
    assert (original["id"], current["id"]) == (prior_draft["id"], current_draft["id"])
    assert (original["subject"], original["value"], original["status"], original["confirmed_at"]) == (
        subject, "3", "OBSOLETE", None)
    assert (current["subject"], current["value"], current["status"], current["supersedes"],
            current["replaces_proposal"], current["prior_ids"]) == (subject, "2", "USER_CONFIRMED", None,
                                                                       original["id"], [original["id"]])
    assert not checked["semantic"].get("pending_tardiness_confirmations")
    with pytest.raises(ValueError):
        approve(hub, checked, review["prior"])
    follow = request(hub, "turn", checked, text="记录更正一下，实际有四天迟到。")
    newer = turn(follow)["historical_tardiness_revision"]["current"]
    final = approve(hub, follow, newer, prior_claim_id=current["id"])
    assert [item["status"] for item in facts(final)] == ["OBSOLETE", "SUPERSEDED", "USER_CONFIRMED"]
    assert facts(final)[-1]["metadata"]["tardiness"]["basis_source_revision"] == prior["source_revision"]


@pytest.mark.parametrize("selection", ["pair", "original_alone", "replace_confirmed"])
def test_staged_tardiness_confirmation_rechecks_the_current_source_proofs(selection):
    hub = ConversationHub()
    first = request(hub, "start", question=PRIOR)
    view = request(hub, "turn", first, text=CHANGE)
    pair = turn(view)["historical_tardiness_revision"]
    if selection == "replace_confirmed":
        view = approve(hub, view, pair["prior"])
    row = hub._sessions[view["session_id"]]
    row.semantic_turns[-2]["raw_turn"]["raw_sha256"] = "0" * 64
    prior_state = row.ledger
    with pytest.raises(ValueError, match="原文"):
        if selection == "original_alone":
            approve(hub, view, pair["prior"])
        elif selection == "replace_confirmed":
            original = next(claim for claim in facts(view) if claim["status"] == "USER_CONFIRMED")
            approve(hub, view, pair["current"], prior_claim_id=original["id"])
        else:
            approve(hub, view, pair["current"], prior_source=candidate(pair["prior"]))
    assert hub._sessions[view["session_id"]].ledger == prior_state


def test_historical_pair_cannot_be_confirmed_from_a_later_turn():
    hub = ConversationHub()
    first = request(hub, "start", question=PRIOR)
    review = request(hub, "turn", first, text=CHANGE)
    pair = turn(review)["historical_tardiness_revision"]
    assert len(facts(review)) == 2
    follow = request(hub, "turn", review, text="也请比较通勤时长。")
    assert [claim["status"] for claim in facts(follow)] == ["OBSOLETE", "OBSOLETE"]
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, follow, pair["current"], prior_source=candidate(pair["prior"]))


def test_new_formal_evidence_expires_both_selections_in_a_historical_pair():
    hub = ConversationHub()
    view = request(hub, "start", question=DECISION)
    view = request(hub, "confirm", view, option_ids=[item["id"] for item in view["options"]])
    first = request(hub, "turn", view, text=PRIOR)
    review = request(hub, "turn", first, text=CHANGE)
    pair = turn(review)["historical_tardiness_revision"]
    later = request(hub, "record_destination_observation", review, option_id=view["options"][0]["id"], confirmed=True,
                    observation={"destination": "车站", "interval": {"lower": "11", "upper": "11", "unit": "minute",
                                                               "kind": "fact", "source": "实测步行十一分钟到车站"}})
    assert [claim["status"] for claim in facts(later)] == ["OBSOLETE", "OBSOLETE"]
    assert not later["semantic"].get("pending_tardiness_confirmations")
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, later, pair["prior"])
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, later, pair["current"], prior_source=candidate(pair["prior"]))


def test_raw_pair_cannot_replace_an_existing_confirmed_history_or_competing_scope():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    [observation] = turn(before)["historical_tardiness_observations"]
    confirmed = approve(hub, before, observation)
    changed = request(hub, "turn", confirmed, text=CHANGE)
    review = turn(changed)["historical_tardiness_revision"]
    with pytest.raises(ValueError):
        approve(hub, changed, review["current"], prior_source=candidate(observation))
    mixed = request(hub, "start", question=PRIOR + "2024年二月坐公交上班，实际有三天迟到。")
    latest = request(hub, "turn", mixed, text=CHANGE)
    review = turn(latest)["historical_tardiness_revision"]
    assert review["outcome"] == "AMBIGUOUS_PRIOR" and not latest["semantic"].get("pending_tardiness_confirmations")
    with pytest.raises(ValueError):
        approve(hub, latest, review["current"], prior_source=candidate(observation))


@pytest.mark.parametrize(("prior_tail", "change"), [
    ("", "记录更正一下，实际是两天迟到，这条更正作废。"),
    ("", "记录更正一下，实际是两天迟到，但这条只统计上半月。"),
    ("", "记录更正一下，实际是两天迟到。这个数字还没确认。"),
    ("", "记录更正一下，实际是两天迟到，不过那是三月份。"),
    ("", "原记录暂时不要用。记录更正一下，实际是两天迟到。"),
    ("，这只统计上半月。", CHANGE),
    ("。这条记录作废。", CHANGE),
    ("，以上是我同事的记录。", CHANGE),
    ("。坐公交是否也像这条记录一样只统计上半月我不知道。", CHANGE),
    ("。坐公交的人是否也和这条假设一样是三天我不知道。", CHANGE),
])
def test_qualified_source_pair_cannot_ignore_unconsumed_text(prior_tail, change):
    hub = ConversationHub()
    original = "2024年二月选择了骑车上班，实际有三天迟到"
    before = request(hub, "start", question=original + (prior_tail or "。"))
    after = request(hub, "turn", before, text=change)
    linked = turn(after)["historical_tardiness_revision"]
    assert not any("prior_source" in item for item in after["semantic"].get("pending_tardiness_confirmations", ()))
    with pytest.raises(ValueError):
        approve(hub, after, linked["current"], prior_source=candidate(linked["prior"]))
    assert not facts(after)


def test_confirmed_predecessor_does_not_authorize_a_cropped_correction():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    [observation] = turn(before)["historical_tardiness_observations"]
    original_view = approve(hub, before, observation)
    [original] = facts(original_view)
    changed = request(hub, "turn", original_view, text="记录更正一下，实际是两天迟到，这条更正作废。")
    linked = turn(changed)["historical_tardiness_revision"]
    assert not changed["semantic"].get("pending_tardiness_confirmations")
    with pytest.raises(ValueError):
        approve(hub, changed, linked["current"], prior_claim_id=original["id"])
    assert facts(changed) == [original]


@pytest.mark.parametrize(("text", "expected"), [
    ("2024年二月坐公交上班，实际有两天迟到。2024年三月骑车上班，实际有三天迟到。",
     {("2024-02", "BUS"), ("2024-03", "BICYCLE")}),
    ("我每周最多到岗两天。2024年二月选择了骑车上班，实际有三天迟到。", {("2024-02", "BICYCLE")}),
])
def test_distinct_complete_statements_do_not_hide_observation_confirmations(text, expected):
    hub = ConversationHub()
    view = request(hub, "start", question=text)
    pending = view["semantic"].get("pending_tardiness_confirmations", ())
    assert {(item["month"], item["mode"]) for item in pending} == expected
    for record in turn(view)["historical_tardiness_observations"]:
        view = approve(hub, view, record)
    assert len(facts(view)) == len(expected)


def test_published_observation_cannot_change_the_source_bound_month_or_value():
    hub = ConversationHub()
    view = request(hub, "start", question=PRIOR)
    [item] = turn(view)["historical_tardiness_observations"]
    item.update(month="2024-03", value="12")
    result = approve(hub, view, item)
    [claim] = facts(result)
    assert (claim["subject"], claim["value"]) == (SUBJECT, "3")


def test_current_view_offers_only_the_exact_tardiness_source_that_can_be_confirmed():
    hub = ConversationHub()
    view = request(hub, "start", question=PRIOR)
    view = request(hub, "turn", view, text=CHANGE)
    review = turn(view)["historical_tardiness_revision"]
    [initial] = [item for item in view["semantic"]["pending_tardiness_confirmations"] if "prior_source" not in item]
    assert initial == {**candidate(review["prior"]), "month": "2024-02", "mode": "BICYCLE", "value": "3",
                       "source": "2024年二月选择了骑车上班，实际有三天迟到", "prior": None}
    view = approve(hub, view, review["prior"])
    [original, pending] = facts(view)
    assert pending["status"] == "REVIEW_REQUIRED"
    [replacement] = view["semantic"]["pending_tardiness_confirmations"]
    assert replacement == {**candidate(review["current"]), "month": "2024-02", "mode": "BICYCLE", "value": "2",
                           "source": CHANGE.removesuffix("。"),
                           "prior": {"id": original["id"], "value": "3", "source": original["source"]}}
    view = approve(hub, view, review["current"], prior_claim_id=original["id"])
    assert not view["semantic"].get("pending_tardiness_confirmations")
    view = request(hub, "turn", view, text="记录更正一下，实际是两天迟到吗？")
    assert not view["semantic"].get("pending_tardiness_confirmations")


def test_full_ledger_does_not_offer_a_tardiness_confirmation():
    hub = ConversationHub()
    midpoint = MAX_CLAIMS // 2
    view = request(hub, "start", question="".join(f"预算最多{amount}元。" for amount in range(1, midpoint + 1)))
    view = request(hub, "turn", view, text="".join(f"预算最多{amount}元。" for amount in range(midpoint + 1, MAX_CLAIMS + 1)))
    assert len(view["claims"]) == MAX_CLAIMS
    view = request(hub, "turn", view, text=PRIOR)
    assert turn(view)["historical_tardiness_observations"]
    assert not view["semantic"].get("pending_tardiness_confirmations")


def test_repeated_spans_and_equal_values_in_other_scopes_cannot_select_an_original():
    hub = ConversationHub()
    first = request(hub, "start", question=PRIOR)
    [stale] = turn(first)["historical_tardiness_observations"]
    repeated = request(hub, "turn", first, text=PRIOR)
    [current] = turn(repeated)["historical_tardiness_observations"]
    assert stale["observation"]["id"] == current["observation"]["id"]
    with pytest.raises(ValueError, match="当前"):
        approve(hub, repeated, stale)
    own = approve(hub, repeated, current)
    other = request(hub, "turn", own, text="2024年二月坐公交上班，实际有三天迟到。")
    [bus] = turn(other)["historical_tardiness_observations"]
    accepted = approve(hub, other, bus)
    bicycle, bus_claim = facts(accepted)
    correction = request(hub, "turn", accepted, text=CHANGE)
    item = turn(correction)["historical_tardiness_revision"]["current"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, correction, item, prior_claim_id=bicycle["id"])
    result = approve(hub, correction, item, prior_claim_id=bus_claim["id"])
    assert [(c["subject"], c["status"]) for c in facts(result)] == [
        (SUBJECT, "USER_CONFIRMED"), ("2024-02坐公交上班", "SUPERSEDED"), ("2024-02坐公交上班", "USER_CONFIRMED"),
    ]


def test_pending_manual_entry_cannot_compete_with_the_same_source_bound_scope():
    hub = ConversationHub()
    manual = request(hub, "start", question=f"记录「{SUBJECT}」的「迟到天数」为三天。")
    [pending] = facts(manual)
    narrative = request(hub, "turn", manual, text=PRIOR)
    [observation] = turn(narrative)["historical_tardiness_observations"]
    with pytest.raises(ValueError, match="待核对"):
        approve(hub, narrative, observation)
    cleared = request(hub, "confirm", narrative, dismiss_claim_ids=[pending["id"]])
    original = approve(hub, cleared, observation)
    dismissed, first = facts(original)
    assert (dismissed["id"], dismissed["status"], first["status"]) == (pending["id"], "DISMISSED", "USER_CONFIRMED")
    generic = request(hub, "turn", original, text=f"把「{SUBJECT}」的「迟到天数」改为两天。")
    assert facts(generic) == [dismissed, first]
    assert "历史回执" in turn(generic)["open_quantity_question"]


@pytest.mark.parametrize("value", ["三十天", "1.5天", "两分钟"])
def test_manual_calendar_month_accepts_only_possible_whole_days(value):
    hub = ConversationHub()
    view = request(hub, "start", question=f"记录「{SUBJECT}」的「迟到天数」为{value}。")
    assert not facts(view)
    assert "整天" in turn(view)["open_quantity_question"]


@pytest.mark.parametrize("change", [
    "纠正2024年三月骑车上班的记录，有两天迟到。",
    "记录更正一下，如果骑车上班，实际是两天迟到。",
    "记录更正一下，实际是两天迟到吗？",
    "记录更正一下，实际迟到两次。",
    "记录更正一下，实际是两天迟到。这是小林说的。",
    "记录更正一下，实际是两天迟到。只统计上半月。",
])
def test_unsupported_review_cannot_replace_confirmed_original(change):
    hub = ConversationHub()
    view = request(hub, "start", question=PRIOR)
    [original] = turn(view)["historical_tardiness_observations"]
    view = approve(hub, view, original)
    [first] = facts(view)
    view = request(hub, "turn", view, text=change)
    review = turn(view).get("historical_tardiness_revision")
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, view, review["current"] if review else original, prior_claim_id=first["id"])
    assert facts(view) == [first]


@pytest.mark.parametrize("qualification", ["只统计上半月", "这只是第一周数据", "这不是我的记录", "以上是假设"])
def test_qualified_raw_observation_cannot_be_selected_for_a_full_month(qualification):
    hub = ConversationHub()
    original = request(hub, "start", question=PRIOR)
    [candidate] = turn(original)["historical_tardiness_observations"]
    view = request(hub, "start", question=f"2024年二月选择了骑车上班，实际有三天迟到。{qualification}。")
    assert not turn(view).get("historical_tardiness_observations")
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, view, candidate)


def prepared_tardiness(tmp_path):
    hub = create_conversation_root(tmp_path)
    view = request(hub, "start", question=DECISION)
    view = request(hub, "turn", view, text=PRIOR)
    [original] = turn(view)["historical_tardiness_observations"]
    view = approve(hub, view, original)
    [first] = facts(view)
    view = request(hub, "turn", view, text=CHANGE)
    view = approve(hub, view, turn(view)["historical_tardiness_revision"]["current"], prior_claim_id=first["id"])
    view = request(hub, "confirm", view, claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
                   option_ids=[o["id"] for o in view["options"]], accept_context=True)
    epoch = hub.records.grant()["epoch"]
    return hub, view, epoch


@pytest.fixture
def saved_tardiness(tmp_path):
    hub, view, epoch = prepared_tardiness(tmp_path)
    saved = request(hub, "save", view, epoch=epoch, save_confirmed=True)
    return hub, view, saved, epoch


def test_saved_readback_uses_the_confirmed_historical_source_and_local_grant(saved_tardiness):
    hub, view, saved, epoch = saved_tardiness
    reader = request(hub, "start", question="查看以前的通勤记录。")
    options = {"epoch": epoch, "decision_id": saved["decision_id"], "text": f"查前次记录的「{SUBJECT}」的「迟到天数」。"}
    with pytest.raises(PermissionError):
        request(hub, "recall_open_quantity", reader, **options)
    recall = request(hub, "recall_open_quantity", reader, confirmed=True, **options)
    [value] = recall["values"]
    assert (recall["status"], recall["authority"], value["value"], value["source"]) == (
        "HISTORICAL_READBACK", "NONE", "2", CHANGE.removesuffix("。"),
    )
    history = saved["analysis"]["conversation"]["evidence_history"]
    assert [c["status"] for c in history if c["field"] == FIELD] == ["SUPERSEDED", "USER_CONFIRMED"]
    [corrected] = [c for c in facts(view) if c["status"] == "USER_CONFIRMED"]
    withdrawn = request(hub, "withdraw_evidence", view, claim_ids=[corrected["id"]], confirmed=True)
    assert request(hub, "recall_open_quantity", reader, confirmed=True, **options)["values"] == [value]
    saved_again = request(hub, "save", withdrawn, epoch=epoch, save_confirmed=True)
    assert saved_again["decision_id"] == saved["decision_id"]
    assert request(hub, "recall_open_quantity", reader, confirmed=True, **options)["status"] == "NO_CONFIRMED_MATCH"
    hub.records.revoke(epoch)
    with pytest.raises(PermissionError):
        request(hub, "recall_open_quantity", reader, confirmed=True, **options)


@pytest.mark.parametrize("withdraw", [False, True])
def test_signed_readback_preserves_preliminary_and_confirmed_source_origins(tmp_path, withdraw):
    hub = create_conversation_root(tmp_path)
    view = request(hub, "start", question=DECISION)
    view = request(hub, "turn", view, text=PRIOR)
    view = request(hub, "turn", view, text=CHANGE)
    linked = turn(view)["historical_tardiness_revision"]
    view = approve(hub, view, linked["current"], prior_source=candidate(linked["prior"]))
    original, current = facts(view)
    view = request(hub, "confirm", view, claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
                   option_ids=[o["id"] for o in view["options"]], accept_context=True)
    if withdraw:
        view = request(hub, "withdraw_evidence", view, claim_ids=[current["id"]], confirmed=True)
    epoch = hub.records.grant()["epoch"]
    saved = request(hub, "save", view, epoch=epoch, save_confirmed=True)
    backup = hub.records.export(epoch)
    assert backup["backup_version"] == "1.8.0"
    [record] = json.loads(backup["payload"])["decisions"]
    earlier, later = record["snapshots"][-1]["tardiness_history"]
    assert (earlier["status"], earlier["confirmed_at"]) == ("OBSOLETE", None)
    assert (later["status"], later["supersedes"], later["replaces_proposal"]) == (
        "WITHDRAWN" if withdraw else "USER_CONFIRMED", None, original["id"])
    saved_db = hub.records.root / "records.sqlite3"
    saved_db.rename(tmp_path / "before-restore.sqlite3")
    hub = create_conversation_root(tmp_path)
    assert hub.records.restore(epoch, backup)["eligible"] and not saved_db.exists()
    assert hub.records.restore(epoch, backup, confirm=True)["decision_count"] == 1 and saved_db.exists()
    restored = hub.records.get(epoch, saved["decision_id"])["snapshots"][-1]
    assert restored["tardiness_history"] == [earlier, later]
    reader = request(hub, "start", question="查看以前的通勤记录。")
    readback = request(hub, "recall_open_quantity", reader, confirmed=True, epoch=epoch,
                       decision_id=saved["decision_id"], text=f"查前次记录的「{SUBJECT}」的「迟到天数」。")
    assert [item["value"] for item in readback["values"]] == ([] if withdraw else ["2"])
    assert readback["authority"] == "NONE"


@pytest.mark.parametrize("withdraw", [False, True], ids=["active", "withdrawn"])
def test_cold_restore_preserves_the_signed_tardiness_history(tmp_path, saved_tardiness, withdraw):
    hub, view, saved, epoch = saved_tardiness
    decision_id = saved["decision_id"]
    original, latest = facts(view)
    early_backup = hub.records.export(epoch)
    if withdraw:
        view = request(hub, "withdraw_evidence", view, claim_ids=[latest["id"]], confirmed=True)
        request(hub, "save", view, epoch=epoch, save_confirmed=True)
        assert not hub.records.restore(epoch, early_backup)["eligible"]

    backup = hub.records.export(epoch)
    assert backup["backup_version"] == "1.5.0"
    payload = json.loads(backup["payload"])
    assert payload["coverage"]["tardiness_history"] is True
    [record] = payload["decisions"]
    history = record["snapshots"][-1]["tardiness_history"]
    assert [entry["status"] for entry in history] == ["SUPERSEDED", "WITHDRAWN" if withdraw else "USER_CONFIRMED"]
    assert [entry["binding"] for entry in history] == [c["metadata"]["tardiness"] for c in facts(view)]
    assert history[-1]["supersedes"] == original["id"]
    assert history[-1]["source"] == CHANGE.removesuffix("。")
    assert history[-1].get("withdrawn_revision") == facts(view)[-1].get("withdrawn_revision")
    tampered = backup["payload"].replace(history[-1]["binding"]["source_sha256"], "0" * 64)
    assert tampered != backup["payload"]
    assert not hub.records.restore(epoch, {**backup, "payload": tampered})["eligible"]
    with sqlite3.connect(hub.records.root / "consent.sqlite3") as db:
        key = db.execute("SELECT signing_key FROM consent").fetchone()[0]
    signature = hmac.new(key, tampered.encode(), "sha256").hexdigest()
    amended = hub.records.restore(epoch, {**backup, "payload": tampered, "signature": signature})
    assert not amended["eligible"] and "incomplete or corrupted" in amended["reason"]

    database = hub.records.root / "records.sqlite3"
    for cycle in (1, 2):
        database.rename(tmp_path / f"copy-before-restore-{cycle}.sqlite3")
        hub = create_conversation_root(tmp_path)
        preview = hub.records.restore(epoch, backup)
        assert preview["eligible"] and preview["isolated"] and not database.exists()
        assert hub.records.restore(epoch, backup, confirm=True)["decision_count"] == 1
        restored = hub.records.get(epoch, decision_id)["snapshots"][-1]
        assert restored["analysis_status"] == "RECOMPUTE_REQUIRED" and restored["analysis"] is None
        assert restored["tardiness_history"] == history
        reader = request(hub, "start", question="查看以前的通勤记录。")
        readback = request(hub, "recall_open_quantity", reader, epoch=epoch, decision_id=decision_id, confirmed=True,
                           text=f"查前次记录的「{SUBJECT}」的「迟到天数」。")
        assert readback["authority"] == "NONE"
        assert readback["status"] == ("NO_CONFIRMED_MATCH" if withdraw else "HISTORICAL_READBACK")
        assert [item["value"] for item in readback["values"]] == ([] if withdraw else ["2"])
        backup = hub.records.export(epoch)
        [exported] = json.loads(backup["payload"])["decisions"]
        assert exported["snapshots"][-1]["tardiness_history"] == history
    hub.records.revoke(epoch)
    with pytest.raises(PermissionError):
        hub.records.get(epoch, decision_id)


@pytest.mark.parametrize("upgrade", ["intact_restore", "restore", "mixed_restore", "multi_snapshot_restore"])
def test_legacy_tardiness_analysis_can_admit_its_original_audit(tmp_path, monkeypatch, upgrade):
    hub, view, epoch = prepared_tardiness(tmp_path)
    with monkeypatch.context() as legacy:
        legacy.setattr(decision_records, "_tardiness_history", lambda analysis: [])
        saved = request(hub, "save", view, epoch=epoch, save_confirmed=True)
    legacy_backup = hub.records.export(epoch)
    assert legacy_backup["backup_version"] == "1.4.0" and "tardiness_history" not in saved
    total_decisions = 1
    if upgrade == "mixed_restore":
        new_hub, new_view, same_epoch = prepared_tardiness(tmp_path)
        assert same_epoch == epoch
        request(new_hub, "save", new_view, epoch=epoch, save_confirmed=True)
        legacy_backup = hub.records.export(epoch)
        assert legacy_backup["backup_version"] == "1.5.0"
        total_decisions = 2
    elif upgrade == "multi_snapshot_restore":
        [current] = [entry for entry in facts(view) if entry["status"] == "USER_CONFIRMED"]
        view = request(hub, "withdraw_evidence", view, claim_ids=[current["id"]], confirmed=True)
        with monkeypatch.context() as legacy:
            legacy.setattr(decision_records, "_tardiness_history", lambda analysis: [])
            saved = request(hub, "save", view, epoch=epoch, save_confirmed=True)
        legacy_backup = hub.records.export(epoch)
        assert legacy_backup["backup_version"] == "1.4.0"

    if upgrade in {"intact_restore", "multi_snapshot_restore"}:
        assert request(hub, "save", view, epoch=epoch, save_confirmed=True) == saved
        assert hub.records.restore(epoch, legacy_backup)["eligible"]
        assert hub.records.export(epoch)["backup_version"] == "1.4.0"
        assert hub.records.restore(epoch, legacy_backup, confirm=True)["decision_count"] == 1
    else:
        database = hub.records.root / "records.sqlite3"
        database.rename(tmp_path / "legacy-records.sqlite3")
        hub = create_conversation_root(tmp_path)
        assert hub.records.restore(epoch, legacy_backup)["eligible"] and not database.exists()
        assert hub.records.restore(epoch, legacy_backup, confirm=True)["decision_count"] == total_decisions
    snapshots = hub.records.get(epoch, saved["decision_id"])["snapshots"]
    assert all(snapshot["tardiness_history"] for snapshot in snapshots)
    upgraded = snapshots[-1]
    assert upgraded["revision"] == saved["revision"]
    assert upgraded["analysis_status"] == ("AVAILABLE" if upgrade in {"intact_restore", "multi_snapshot_restore"} else "RECOMPUTE_REQUIRED")
    assert [entry["binding"] for entry in upgraded.get("tardiness_history", [])] == [
        entry["metadata"]["tardiness"] for entry in facts(view)
    ]
    assert hub.records.export(epoch)["backup_version"] == "1.5.0"
    assert hub.records.restore(epoch, legacy_backup, confirm=True)["decision_count"] == 0
