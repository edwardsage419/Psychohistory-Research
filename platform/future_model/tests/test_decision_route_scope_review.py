from hashlib import sha256
import json

import pytest

from psychohistory import decision_conversation
from psychohistory.contracts import canonical
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_records import DecisionRecords, _signature


STATION = "任何一套都必须离车站步行十五分钟以内。"
S02_BEFORE = "看中东边和西边两套房。" + STATION
S02_CHANGE = "步行上限改为十二分钟，其他条件保留。"
CLINIC = "任何一套都必须离诊所步行二十分钟以内。"
OLD_GENERIC_S02 = "01a68c5479f5a755d1de0aae58656437"
OLD_LINKED_WALK_REVISION = "9e6966136bb6b9107667fb7294ce4bf1"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def assert_anchor(anchor, text, expected):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    digest = sha256(text.encode()).hexdigest()
    assert anchor["source"] == text[start:end] == expected
    assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]


def route_selection(view):
    review = latest(view)["route_scope_review"]
    return {"candidate_id": review["current"]["target"]["id"], "source_revision": review["source_revision"]}


def test_route_confirmation_previews_bind_original_and_current_source():
    hub = ConversationHub()
    view = request(hub, "start", question="工作日" + STATION + "周末" + STATION)
    workday, weekend = view["semantic"]["pending_route_confirmations"]
    assert not view["claims"] and view["analysis"] is None
    assert (workday["time_scope"], weekend["time_scope"]) == ("工作日", "周末")
    assert all(item["destination"] == "车站" and item["scope"] == "任何一套都" and item["value"] == "15"
               and item["operation"] == "confirm_destination_bound" and item["prior"] is None
               for item in (workday, weekend))
    view = request(hub, "confirm_destination_bound", view, candidate_id=weekend["candidate_id"], confirmed=True)
    [original] = view["claims"]
    assert view["semantic"]["pending_route_confirmations"] == [workday]
    view = request(hub, "turn", view, text="周末" + S02_CHANGE)
    [change] = view["semantic"]["pending_route_confirmations"]
    assert change == {**route_selection(view), "operation": "confirm_route_scope_revision", "destination": "车站",
                      "time_scope": "周末", "scope": "任何一套都", "value": "12", "source": "周末步行上限改为十二分钟",
                      "prior": {key: original[key] for key in ("id", "value", "source")}}
    view = request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=original["id"],
                   confirmed=True)
    assert not view["semantic"].get("pending_route_confirmations")
    view = request(hub, "turn", view, text="周末车站的步行上限改为十分钟。")
    [named] = view["semantic"]["pending_route_confirmations"]
    assert (named["operation"], named["value"], named["time_scope"], named["prior"]["id"]) == (
        "confirm_destination_bound", "10", "周末", view["claims"][-1]["id"])


def test_route_preview_stays_hidden_for_legacy_and_unusable_source():
    hub = ConversationHub()
    legacy = invoke(hub, "start", {"question": STATION}, current=True)
    assert "pending_route_confirmations" not in legacy["semantic"]
    qualified = request(hub, "start", question=STATION + "这个只适用于周末。")
    assert "pending_route_confirmations" not in qualified["semantic"]
    repeated = request(hub, "start", question=STATION + STATION)
    assert len(latest(repeated)["frames"]) == 2 and "pending_route_confirmations" not in repeated["semantic"]
    unconfirmed = request(hub, "start", question=STATION)
    draft = request(hub, "turn", unconfirmed, text=S02_CHANGE)
    [replace] = draft["semantic"]["pending_route_confirmations"]
    assert replace["prior"] is None and replace["prior_source"]["value"] == "15"
    original = request(hub, "start", question=STATION)
    [frame] = latest(original)["frames"]
    original = request(hub, "confirm_destination_bound", original, candidate_id=frame["id"], confirmed=True)
    draft = request(hub, "turn", original, text=S02_CHANGE + "这个只给方案甲使用。")
    assert "pending_route_confirmations" not in draft["semantic"]
    original = request(hub, "start", question=STATION)
    original = request(hub, "confirm_destination_bound", original, candidate_id=frame["id"], confirmed=True)
    view = request(hub, "turn", original, text=S02_CHANGE)
    assert view["semantic"].get("pending_route_confirmations")
    [claim] = original["claims"]
    view = request(hub, "withdraw_evidence", view, claim_ids=[claim["id"]], confirmed=True)
    assert "pending_route_confirmations" not in view["semantic"]


def test_route_preview_cannot_use_a_prior_claim_from_the_same_source_turn():
    hub = ConversationHub()
    view = request(hub, "start", question=STATION)
    view = request(hub, "turn", view, text="任何一套都必须离车站步行十三分钟以内。车站的步行上限改为十二分钟。")
    [direct] = view["semantic"]["pending_route_confirmations"]
    assert direct["value"] == "13"
    result = request(hub, "confirm_destination_bound", view, candidate_id=direct["candidate_id"], confirmed=True)
    assert "pending_route_confirmations" not in result["semantic"]
    [claim] = result["claims"]
    [named] = latest(result)["destination_edit_candidates"]
    with pytest.raises(ValueError, match="更早的原始路线"):
        request(hub, "confirm_destination_bound", result, candidate_id=named["destination"]["id"],
                prior_claim_id=claim["id"], confirmed=True)


def test_explicit_scope_revision_preserves_the_confirmed_s02_route():
    hub = ConversationHub()
    before = request(hub, "start", question=S02_BEFORE)
    [frame] = [item for item in latest(before)["frames"] if item.get("destination_bound")]
    checked = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    [prior] = checked["claims"]
    view = request(hub, "turn", checked, text=S02_CHANGE)
    selection = {**route_selection(view), "prior_claim_id": prior["id"]}
    with pytest.raises(PermissionError):
        request(hub, "confirm_route_scope_revision", view, **selection)
    with pytest.raises(ValueError, match="原始路线"):
        request(hub, "confirm_route_scope_revision", view, **{**selection, "prior_claim_id": "0" * 32}, confirmed=True)
    with pytest.raises(ValueError, match="来源修订"):
        request(hub, "confirm_route_scope_revision", view, **{**selection, "source_revision": before["revision"]}, confirmed=True)
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm_route_scope_revision", checked, **selection, confirmed=True)
    result = request(hub, "confirm_route_scope_revision", view, **selection, confirmed=True)
    original, corrected = result["claims"]
    assert (original["status"], corrected["status"], corrected["supersedes"]) == ("SUPERSEDED", "USER_CONFIRMED", prior["id"])
    assert (corrected["field"], corrected["subject"], corrected["value"], corrected["unit"]) == (prior["field"], "车站", "12", "minute")
    assert corrected["source"] == "步行上限改为十二分钟"
    assert result["analysis"] is None
    assert latest(result)["route_scope_review"]["authority"] == "NONE"


def test_scope_revision_requires_the_original_route_to_be_confirmed_and_active():
    hub = ConversationHub()
    before = request(hub, "start", question=STATION)
    view = request(hub, "turn", before, text=S02_CHANGE)
    with pytest.raises(ValueError, match="原始路线"):
        request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id="0" * 32, confirmed=True)
    assert [item["status"] for item in view["claims"]] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]

    before = request(hub, "start", question=STATION)
    [frame] = latest(before)["frames"]
    checked = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    [prior] = checked["claims"]
    view = request(hub, "turn", checked, text=S02_CHANGE)
    withdrawn = request(hub, "withdraw_evidence", view, claim_ids=[prior["id"]], confirmed=True)
    assert "pending_route_confirmations" not in withdrawn["semantic"]
    with pytest.raises(ValueError, match="原始路线"):
        request(hub, "confirm_route_scope_revision", withdrawn, **route_selection(view), prior_claim_id=prior["id"], confirmed=True)


def test_route_scope_replaces_two_exact_sources_without_enabling_the_old_threshold(tmp_path):
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records)
    question = ("我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。"
                "我每周最多到岗4天。" + STATION)
    initial = request(hub, "start", question=question)
    checked = request(hub, "confirm", initial, accept_context=True,
                      claim_ids=[c["id"] for c in initial["claims"]],
                      option_ids=[option["id"] for option in initial["options"]])
    change = request(hub, "turn", checked, text=S02_CHANGE)
    [proposal] = change["semantic"]["pending_route_confirmations"]
    drafted = [item for item in change["claims"] if item["field"].startswith("route_walk_max:")]
    assert [item["status"] for item in drafted] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]
    assert change["analysis"] is None
    prior = proposal["prior_source"]
    assert prior["source"] == STATION[:-1] and prior["source_revision"] == initial["revision"]
    selector = {key: prior[key] for key in ("candidate_id", "source_revision")}
    options = route_selection(change)
    operation = "confirm_route_scope_revision"
    with pytest.raises(PermissionError):
        request(hub, operation, change, **options, prior_source=selector)
    with pytest.raises(ValueError):
        request(hub, operation, change, **options, prior_source={**selector, "candidate_id": "0" * 24}, confirmed=True)
    with pytest.raises(ValueError):
        request(hub, operation, change, **options, prior_source=selector, prior_claim_id="0" * 32, confirmed=True)
    with pytest.raises(ValueError):
        request(hub, operation, checked, **options, prior_source=selector, confirmed=True)

    final = request(hub, operation, change, **options, prior_source=selector, confirmed=True)
    old, new = [c for c in final["claims"] if c["field"].startswith("route_walk_max:")]
    assert (old["status"], old["confirmed_at"], old["value"]) == ("OBSOLETE", None, "15")
    assert (new["status"], new["value"], new["replaces_proposal"], new["supersedes"]) == (
        "USER_CONFIRMED", "12", old["id"], None,
    )
    assert final["analysis"] is None
    final = request(hub, "confirm", final, accept_context=True)
    for option, minutes in zip(final["options"], (11, 13), strict=True):
        final = request(hub, "record_destination_observation", final, option_id=option["id"], confirmed=True,
                        observation={"destination": "车站", "all_options": True, "interval": {
                            "lower": minutes, "upper": minutes, "unit": "minute", "kind": "fact",
                            "source": option["label"] + "到车站的实测记录",
                        }})
    assert not final["semantic"].get("blocking_obligations")
    assert [row["status"] for row in final["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    epoch = records.grant()["epoch"]
    saved = request(hub, "save", final, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(tmp_path).get(epoch, saved["decision_id"])["snapshots"]
    route_history = [row for row in snapshot["analysis"]["conversation"]["evidence_history"]
                     if row["field"] == new["field"]]
    assert [(row["source"], row["status"]) for row in route_history] == [
        (STATION[:-1], "OBSOLETE"), ("步行上限改为十二分钟", "USER_CONFIRMED"),
    ]
    backup = records.export(epoch)
    assert backup["backup_version"] == "1.11.0"
    assert json.loads(backup["payload"])["coverage"]["route_replacements"] is True
    with records._authorized(epoch) as (_, key):
        altered = json.loads(backup["payload"])
        altered["decisions"][0]["snapshots"][0]["route_replacements"][0]["prior"]["value"] = "14"
        payload = canonical(altered)
        incorrect = {**backup, "payload": payload, "signature": _signature(payload, key)}
    invalid = records.restore(epoch, incorrect)
    assert not invalid["eligible"] and "archived scope and minutes" in invalid["reason"]
    database = tmp_path / "records.sqlite3"
    database.rename(tmp_path / "before-route-restore.sqlite3")
    restarted = DecisionRecords(tmp_path)
    assert restarted.restore(epoch, backup)["eligible"] and not database.exists()
    assert restarted.restore(epoch, backup, confirm=True)["decision_count"] == 1
    assert restarted.restore(epoch, backup, confirm=True)["decision_count"] == 0
    [restored] = restarted.get(epoch, saved["decision_id"])["snapshots"]
    assert restored["analysis"] is None and restored["analysis_status"] == "RECOMPUTE_REQUIRED"
    [replacement] = restored["route_replacements"]
    assert replacement["authority"] == "NONE"
    for name, expected in (("prior", old), ("current", new)):
        endpoint = replacement[name]
        assert (endpoint["id"], endpoint["status"], endpoint["confirmed_at"]) == (
            expected["id"], expected["status"], expected["confirmed_at"],
        )
        assert endpoint["proof"]["anchor"]["source"] == expected["source"]
        assert endpoint["proof"]["revision"] == expected["source_revision"]
    assert replacement["current"]["replaces_proposal"] == replacement["prior"]["id"]
    assert restarted.saved_route_source(epoch, saved["decision_id"], old["id"])["status"] == "NO_CONFIRMED_MATCH"
    active = restarted.saved_route_source(epoch, saved["decision_id"], new["id"])
    assert active["status"] == "HISTORICAL_READBACK" and active["authority"] == "NONE"

    followup = request(hub, "turn", final, text="车站的步行上限改为十分钟。")
    [named] = followup["semantic"]["pending_route_confirmations"]
    latest = request(hub, "confirm_destination_bound", followup, candidate_id=named["candidate_id"],
                     prior_claim_id=new["id"], confirmed=True)
    latest = request(hub, "confirm", latest, accept_context=True)
    assert [row["status"] for row in latest["analysis"]["feasibility"]] == ["REJECT", "REJECT"]
    later_saved = request(hub, "save", latest, epoch=epoch, save_confirmed=True)
    [lineage] = later_saved["route_replacements"]
    assert lineage["current"]["status"] == "SUPERSEDED" and lineage["superseded_by"] == latest["claims"][-1]["id"]
    assert not restarted.restore(epoch, backup)["eligible"]
    latest = request(hub, "withdraw_evidence", latest, claim_ids=[latest["claims"][-1]["id"]], confirmed=True)
    assert latest["analysis"] is None
    assert [row["status"] for row in latest["claims"] if row["field"] == new["field"]] == [
        "OBSOLETE", "SUPERSEDED", "WITHDRAWN",
    ]


def test_a_short_yes_does_not_confirm_a_pair_of_route_sources():
    hub = ConversationHub()
    initial = request(hub, "start", question=STATION)
    change = request(hub, "turn", initial, text=S02_CHANGE)
    [proposal] = change["semantic"]["pending_route_confirmations"]
    selector = {key: proposal["prior_source"][key] for key in ("candidate_id", "source_revision")}
    reply = request(hub, "turn", change, text="对。")
    assert [item["status"] for item in reply["claims"]] == ["OBSOLETE", "OBSOLETE"]
    assert "pending_route_confirmations" not in reply["semantic"]
    with pytest.raises(ValueError):
        request(hub, "confirm_route_scope_revision", reply, **route_selection(change), prior_source=selector, confirmed=True)


def test_a_fresh_unconfirmed_route_can_be_replaced_after_an_earlier_source_was_withdrawn():
    hub = ConversationHub()
    initial = request(hub, "start", question=STATION)
    [candidate] = initial["semantic"]["pending_route_confirmations"]
    checked = request(hub, "confirm_destination_bound", initial, candidate_id=candidate["candidate_id"], confirmed=True)
    [old] = checked["claims"]
    withdrawn = request(hub, "withdraw_evidence", checked, claim_ids=[old["id"]], confirmed=True)
    restated = request(hub, "turn", withdrawn, text=STATION.replace("十五", "十四"))
    updated = request(hub, "turn", restated, text=S02_CHANGE)
    [proposal] = updated["semantic"]["pending_route_confirmations"]
    prior = proposal["prior_source"]
    assert prior["value"] == "14" and prior["source_revision"] == restated["revision"]
    selector = {key: prior[key] for key in ("candidate_id", "source_revision")}
    confirmed = request(hub, "confirm_route_scope_revision", updated, **route_selection(updated),
                        prior_source=selector, confirmed=True)
    assert [(c["value"], c["status"]) for c in confirmed["claims"]] == [
        ("15", "WITHDRAWN"), ("14", "OBSOLETE"), ("12", "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize(("before", "after"), [
    (STATION + CLINIC, S02_CHANGE),
    ("工作日" + STATION + "周末" + STATION, S02_CHANGE),
    ("中介说，" + STATION, S02_CHANGE),
    (STATION, S02_CHANGE + "这个只适用于周末。"),
    (STATION, "如果周末，步行上限改为十二分钟。"),
])
def test_unconfirmed_route_replacement_has_no_preview_for_ambiguous_or_qualified_sources(before, after):
    hub = ConversationHub()
    original = request(hub, "start", question=before)
    result = request(hub, "turn", original, text=after)
    assert not any(item.get("prior_source") for item in result["semantic"].get("pending_route_confirmations", ()))


def test_scope_revision_retains_weekend_and_cannot_select_same_destination_on_workdays():
    hub = ConversationHub()
    view = request(hub, "start", question="工作日" + STATION + "周末" + STATION)
    frames = [item for item in latest(view)["frames"] if item.get("destination_bound")]
    for frame in frames:
        view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    workday, weekend = view["claims"]
    view = request(hub, "turn", view, text="周末" + S02_CHANGE)
    with pytest.raises(ValueError, match="原始路线"):
        request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=workday["id"], confirmed=True)
    result = request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=weekend["id"], confirmed=True)
    assert [(c["field"], c["value"], c["status"]) for c in result["claims"]] == [
        (workday["field"], "15", "USER_CONFIRMED"), (weekend["field"], "15", "SUPERSEDED"),
        (weekend["field"], "12", "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize("text", [
    "步行上限改为十二分钟。这个只适用于周末。",
    "步行上限改为十二分钟。只给方案甲使用。",
    "如果周末地铁停运；先核对一下；步行上限改为十二分钟。",
    "步行上限改为十二分钟。这只是朋友的建议。",
    "步行上限改为十二分钟。先别作为实际筛选条件。",
])
def test_scope_revision_does_not_accept_qualified_source_as_a_global_edit(text):
    hub = ConversationHub()
    view = request(hub, "start", question=STATION)
    [frame] = latest(view)["frames"]
    view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    [original] = view["claims"]
    view = request(hub, "turn", view, text=text)
    if latest(view).get("route_scope_review"):
        with pytest.raises(ValueError, match="单独"):
            request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=original["id"], confirmed=True)
    assert view["claims"] == [original]


def test_followup_keeps_a_confirmed_route_source_and_cannot_create_a_generic_limit():
    hub = ConversationHub()
    view = request(hub, "start", question=STATION)
    [frame] = latest(view)["frames"]
    view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    [original] = view["claims"]
    view = request(hub, "turn", view, text=S02_CHANGE)
    view = request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=original["id"], confirmed=True)
    _, corrected = view["claims"]
    for alias in ("步行上限", "走路上限", "走路时间上限", "步行时间上限"):
        view = request(hub, "turn", view, text=f"{alias}改为十分钟。")
        assert not any(claim["field"] == "duration_walk_max" for claim in view["claims"])
    view = request(hub, "turn", view, text="步行上限改为十分钟。")
    assert not any(claim["field"] == "duration_walk_max" for claim in view["claims"])
    assert latest(view)["route_revision_hold"]["reason"] == "CONFIRMED_ROUTE_SCOPE"
    view = request(hub, "turn", view, text="车站的步行上限改为十分钟。")
    [edit] = latest(view)["destination_edit_candidates"]
    assert edit["prior_frame_id"] == frame["id"]
    updated = request(hub, "confirm_destination_bound", view, candidate_id=edit["destination"]["id"],
                      prior_claim_id=corrected["id"], confirmed=True)
    assert [(claim["value"], claim["status"]) for claim in updated["claims"]] == [
        ("15", "SUPERSEDED"), ("12", "SUPERSEDED"), ("10", "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize("prior_text", [STATION + "这个只适用于周末。", "如果地铁停运；先提醒一下；" + STATION])
def test_scope_revision_rechecks_the_original_source_beyond_the_confirmed_claim(prior_text, monkeypatch):
    hub = ConversationHub()
    view = request(hub, "start", question=prior_text)
    [frame] = [item for item in latest(view)["frames"] if item.get("destination_bound")]
    with monkeypatch.context() as legacy:
        legacy.setattr(decision_conversation, "route_source_allows_confirmation", lambda *_: True)
        view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    [original] = view["claims"]
    view = request(hub, "turn", view, text=S02_CHANGE)
    with pytest.raises(ValueError, match="核对原始路线"):
        request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=original["id"], confirmed=True)
    assert view["claims"] == [original]


def test_named_followup_to_a_reviewed_route_requires_the_same_standalone_source():
    hub = ConversationHub()
    view = request(hub, "start", question=STATION)
    [frame] = latest(view)["frames"]
    view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    [original] = view["claims"]
    view = request(hub, "turn", view, text=S02_CHANGE)
    updated = request(hub, "confirm_route_scope_revision", view, **route_selection(view), prior_claim_id=original["id"], confirmed=True)
    view = request(hub, "turn", updated, text="车站的步行上限改为十分钟。这个只适用于周末。")
    [edit] = latest(view)["destination_edit_candidates"]
    with pytest.raises(ValueError, match="单独"):
        request(hub, "confirm_destination_bound", view, candidate_id=edit["destination"]["id"],
                prior_claim_id=updated["claims"][-1]["id"], confirmed=True)
    assert view["claims"] == updated["claims"]


@pytest.mark.parametrize("text", [
    STATION + "这个只适用于周末。",
    STATION + "只在周末这么筛选。",
    STATION + "只统计周末。",
    STATION + "仅供参考。",
    STATION + "只给方案甲使用。",
    STATION + "这只是朋友的建议。",
    STATION + "先别作为实际筛选条件。",
    "如果地铁停运；先提醒一下；" + STATION,
    "先别作为实际筛选条件；" + STATION,
    "只给方案甲使用；" + STATION,
    "仅供举例；" + STATION,
])
def test_original_route_confirmation_rejects_unresolved_scope_qualifiers(text):
    hub = ConversationHub()
    view = request(hub, "start", question=text)
    [frame] = [item for item in latest(view)["frames"] if item.get("destination_bound")]
    with pytest.raises(ValueError, match="适用范围"):
        request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    assert not view["claims"] and view["analysis"] is None


@pytest.mark.parametrize("qualification", ["这个只适用于周末。", "只在周末执行。", "以上仅供参考。"])
def test_named_edit_rejects_dependent_scope_and_retains_independent_budget(qualification):
    hub = ConversationHub()
    view = request(hub, "start", question=STATION)
    [frame] = latest(view)["frames"]
    view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    [old] = view["claims"]
    bad = request(hub, "turn", view, text="车站的步行上限改为十二分钟。" + qualification)
    [proposed] = latest(bad)["destination_edit_candidates"]
    with pytest.raises(ValueError, match="适用范围"):
        request(hub, "confirm_destination_bound", bad, candidate_id=proposed["destination"]["id"],
                prior_claim_id=old["id"], confirmed=True)
    independent = request(hub, "turn", bad, text="车站的步行上限改为十二分钟。预算最多400元。")
    [proposal] = latest(independent)["destination_edit_candidates"]
    result = request(hub, "confirm_destination_bound", independent, candidate_id=proposal["destination"]["id"],
                     prior_claim_id=old["id"], confirmed=True)
    assert [(c["subject"], c["value"], c["status"]) for c in result["claims"]] == [
        ("车站", "15", "SUPERSEDED"), ("", "400", "PROVISIONAL"), ("车站", "12", "USER_CONFIRMED"),
    ]


def test_route_is_independent_of_a_later_budget_qualification():
    hub = ConversationHub()
    view = request(hub, "start", question=STATION + "预算最多400元。这个只适用于周末。")
    [frame] = [item for item in latest(view)["frames"] if item.get("destination_bound")]
    result = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    assert any(item["kind"] == "route_bound" and item["status"] == "USER_CONFIRMED" for item in result["claims"])


@pytest.mark.parametrize("shared", [False, True])
def test_named_route_qualifiers_distinguish_the_last_edit_from_both_edits(shared):
    hub = ConversationHub()
    view = request(hub, "start", question=STATION + CLINIC)
    for frame in [item for item in latest(view)["frames"] if item.get("destination_bound")]:
        view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    original = {item["subject"]: item["id"] for item in view["claims"]}
    suffix = "以上两条只适用于周末。" if shared else "这个只适用于周末。"
    view = request(hub, "turn", view, text="车站的步行上限改为十二分钟。诊所的步行上限改为十八分钟。" + suffix)
    station, clinic = latest(view)["destination_edit_candidates"]
    with pytest.raises(ValueError, match="适用范围"):
        request(hub, "confirm_destination_bound", view, candidate_id=clinic["destination"]["id"],
                prior_claim_id=original["诊所"], confirmed=True)
    data = {"candidate_id": station["destination"]["id"], "prior_claim_id": original["车站"], "confirmed": True}
    if shared:
        with pytest.raises(ValueError, match="适用范围"):
            request(hub, "confirm_destination_bound", view, **data)
    else:
        result = request(hub, "confirm_destination_bound", view, **data)
        assert [(item["subject"], item["value"], item["status"]) for item in result["claims"]] == [
            ("车站", "15", "SUPERSEDED"), ("诊所", "20", "USER_CONFIRMED"), ("车站", "12", "USER_CONFIRMED"),
        ]


def test_explicit_route_revision_recomputes_only_with_matching_measurements():
    hub = ConversationHub()
    decision = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗4天。"
    view = request(hub, "start", question=decision + STATION)
    [frame] = [item for item in latest(view)["frames"] if "destination_bound" in item]
    view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    original = next(item for item in view["claims"] if item["kind"] == "route_bound")
    assert "route_measurement_targets" not in view["semantic"]
    view = request(hub, "confirm", view, claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
                   option_ids=[o["id"] for o in view["options"]], accept_context=True)
    assert view["analysis"] is None
    [target] = view["semantic"]["route_measurement_targets"]
    assert (target["bound_claim_id"], target["destination"], target["time_scope"], target["value"]) == (
        original["id"], "车站", "", "15")
    assert target["options"] == [{"id": option["id"], "label": option["label"], "record": None} for option in view["options"]]
    for option in view["options"]:
        minutes = 11 if option["label"] == "方案甲" else 13
        view = request(hub, "record_destination_observation", view, option_id=option["id"], confirmed=True,
                       observation={"destination": "车站", "all_options": True, "interval": {
                           "lower": minutes, "upper": minutes, "unit": "minute", "kind": "fact",
                           "source": option["label"] + "到车站的实测记录",
                       }})
        [target] = view["semantic"]["route_measurement_targets"]
        selected = next(item for item in target["options"] if item["id"] == option["id"])
        stored = next(item for item in view["claims"] if item["field"].startswith("route_walk_observed:" + option["id"] + ":"))
        assert selected["record"] == {"id": stored["id"], "lower": str(minutes), "upper": str(minutes), "source": stored["source"]}
    assert {item["label"]: item["status"] for item in view["analysis"]["feasibility"]} == {"方案甲": "ACCEPT", "方案乙": "ACCEPT"}
    review = request(hub, "turn", view, text=S02_CHANGE)
    assert review["analysis"] is None
    result = request(hub, "confirm_route_scope_revision", review, **route_selection(review), prior_claim_id=original["id"], confirmed=True)
    assert result["analysis"] is None and not result["semantic"]["blocking_obligations"]
    [revised_target] = result["semantic"]["route_measurement_targets"]
    assert (revised_target["value"], revised_target["options"]) == ("12", target["options"])
    result = request(hub, "confirm", result, accept_context=True)
    assert {item["label"]: item["status"] for item in result["analysis"]["feasibility"]} == {"方案甲": "ACCEPT", "方案乙": "REJECT"}
    assert any(c["field"] == "onsite_max" and c["status"] == "USER_CONFIRMED" for c in result["claims"])
    retired = request(hub, "withdraw_evidence", result, claim_ids=[revised_target["bound_claim_id"]], confirmed=True)
    assert "route_measurement_targets" not in retired["semantic"] and retired["analysis"] is None


def test_s02_receipt_preserves_the_exact_route_without_granting_confirmation():
    hub = ConversationHub()
    before = request(hub, "start", question=S02_BEFORE)
    [frame] = [item for item in latest(before)["frames"] if item.get("destination_bound")]
    confirmed = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    after = request(hub, "turn", confirmed, text=S02_CHANGE)
    receipt = latest(after)["route_scope_review"]
    assert receipt["outcome"] == "PRIOR_ROUTE_SCOPE_REVIEW" and receipt["authority"] == "NONE"
    assert (receipt["prior_revision"], receipt["source_revision"]) == (before["revision"], after["revision"])
    assert receipt["prior_frame_id"] == frame["id"]
    assert_anchor(receipt["prior_source"], S02_BEFORE, STATION.rstrip("。"))
    assert_anchor(receipt["prior"]["destination"], S02_BEFORE, "车站")
    assert_anchor(receipt["prior"]["scope"], S02_BEFORE, "任何一套都")
    assert_anchor(receipt["prior"]["duration"]["anchor"], S02_BEFORE, "十五分钟")
    current = receipt["current"]
    assert all(current[key] is None for key in ("destination", "time_scope", "option_scope"))
    assert current["duration"]["lower"] == "12" and current["operator"] == "<="
    assert_anchor(current["target"], S02_CHANGE, "步行上限改为十二分钟")
    assert_anchor(current["duration"]["anchor"], S02_CHANGE, "十二分钟")
    assert any(item["source"] == STATION.rstrip("。") for item in after["semantic"]["blocking_obligations"])
    assert not latest(after).get("destination_edit_candidates")
    [route] = after["claims"]
    assert route["status"] == "USER_CONFIRMED" and route["value"] == "15"
    assert receipt["generic_draft_withheld"] is True
    assert latest(after)["edits"][0]["needs_target"] and "原条件" in after["summary"]["question"]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[OLD_GENERIC_S02])
    with pytest.raises(ValueError, match="当前轮唯一的路线候选"):
        request(hub, "confirm_destination_bound", after, candidate_id=current["target"]["id"],
                prior_claim_id=route["id"], confirmed=True)
    ack = request(hub, "turn", after, text="对。")
    assert "route_scope_review" not in latest(ack)
    assert [(claim["field"], claim["status"]) for claim in ack["claims"]] == [(route["field"], "USER_CONFIRMED")]
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm_destination_bound", after, candidate_id=current["target"]["id"], confirmed=True)
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", after, claim_ids=[OLD_GENERIC_S02])

    named = request(hub, "turn", ack, text="车站的步行上限改为十二分钟。")
    [candidate] = latest(named)["destination_edit_candidates"]
    assert candidate["prior_source_revision"] == receipt["prior_revision"]
    checked = request(hub, "confirm_destination_bound", named, candidate_id=candidate["destination"]["id"],
                      prior_claim_id=route["id"], confirmed=True)
    assert [(item["subject"], item["value"], item["status"]) for item in checked["claims"]] == [
        ("车站", "15", "SUPERSEDED"), ("车站", "12", "USER_CONFIRMED"),
    ]


def test_route_scope_hold_preserves_an_independent_budget_in_the_same_turn():
    hub = ConversationHub()
    before = request(hub, "start", question=S02_BEFORE)
    after = request(hub, "turn", before, text=S02_CHANGE + "预算最多400元。")
    assert latest(after)["route_scope_review"]["generic_draft_withheld"] is True
    [budget] = after["claims"]
    assert (budget["field"], budget["value"], budget["status"]) == ("cost_max", "400", "PROVISIONAL")
    checked = request(hub, "confirm", after, claim_ids=[budget["id"]])
    assert checked["claims"][0]["status"] == "USER_CONFIRMED"


def test_an_established_generic_limit_can_be_revised_with_a_route_in_context():
    hub = ConversationHub()
    view = request(hub, "start", question="步行最多二十分钟。")
    [original] = view["claims"]
    view = request(hub, "confirm", view, claim_ids=[original["id"]])
    view = request(hub, "turn", view, text=STATION)
    [frame] = latest(view)["frames"]
    view = request(hub, "confirm_destination_bound", view, candidate_id=frame["id"], confirmed=True)
    edit = request(hub, "turn", view, text=S02_CHANGE)
    assert "route_scope_review" not in latest(edit)
    [draft] = [item for item in edit["claims"] if item["kind"] == "revision"]
    assert draft["prior_ids"] == [original["id"]]
    checked = request(hub, "confirm", edit, corrections=[{"claim_id": draft["id"], "supersedes": original["id"]}])
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        ("20", "SUPERSEDED"), ("15", "USER_CONFIRMED"), ("12", "USER_CONFIRMED"),
    ]


def test_a_direct_walk_limit_can_still_be_established_after_a_route():
    hub = ConversationHub()
    prior = request(hub, "start", question=STATION)
    after = request(hub, "turn", prior, text="步行最多十二分钟。")
    assert "route_scope_review" not in latest(after)
    [generic] = after["claims"]
    assert (generic["field"], generic["value"], generic["status"]) == ("duration_walk_max", "12", "PROVISIONAL")


def test_explicit_time_selects_the_matching_prior_and_keeps_other_dimensions_unknown():
    hub = ConversationHub()
    before = request(hub, "start", question="周末" + STATION + "工作日" + CLINIC)
    change = "周末步行上限改为十二分钟。预算最多400元。"
    after = request(hub, "turn", before, text=change)
    receipt = latest(after)["route_scope_review"]
    assert receipt["prior"]["destination"]["source"] == "车站"
    assert_anchor(receipt["current"]["time_scope"], change, "周末")
    assert receipt["current"]["destination"] is None and receipt["current"]["option_scope"] is None
    assert any(claim["field"] == "cost_max" and claim["value"] == "400" for claim in after["claims"])


@pytest.mark.parametrize(("before", "change"), [
    (STATION + CLINIC, S02_CHANGE),
    (STATION + "步行最多二十分钟。", S02_CHANGE),
    (STATION + "周末" + STATION, "周末" + S02_CHANGE),
    (STATION + "这是朋友转述的。", S02_CHANGE),
    (STATION, "如果下雨\n" + S02_CHANGE),
    (STATION, "朋友说；" + S02_CHANGE),
    (STATION, "「例句。" + S02_CHANGE + "」"),
    (STATION, "步行上限改为少于十二分钟。"),
    (STATION, "步行上限改为十二分钟。前提是地铁开通。"),
    (STATION, "步行上限改为十二分钟。步行时间最多十分钟。"),
])
def test_route_review_rejects_ambiguous_or_dependent_sources(before, change):
    hub = ConversationHub()
    view = request(hub, "start", question=before)
    view = request(hub, "turn", view, text=change)
    assert "route_scope_review" not in latest(view)


def test_route_review_does_not_suggest_a_withdrawn_route():
    hub = ConversationHub()
    before = request(hub, "start", question=STATION)
    [frame] = latest(before)["frames"]
    view = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    [claim] = view["claims"]
    view = request(hub, "withdraw_evidence", view, claim_ids=[claim["id"]], confirmed=True)
    view = request(hub, "turn", view, text=S02_CHANGE)
    assert "route_scope_review" not in latest(view)
    assert view["claims"][0]["status"] == "WITHDRAWN"


def test_route_review_does_not_reach_back_past_another_user_turn():
    hub = ConversationHub()
    before = request(hub, "start", question=STATION)
    next_turn = request(hub, "turn", before, text="预算最多400元。")
    after = request(hub, "turn", next_turn, text=S02_CHANGE)
    assert "route_scope_review" not in latest(after)


def test_v08_does_not_publish_route_scope_review():
    hub = ConversationHub()
    before = hub.start(STATION, current=True)
    after = hub.turn(before["session_id"], before["revision"], S02_CHANGE, session_instance=before["session_instance"])
    assert "route_scope_review" not in latest(after)


@pytest.mark.parametrize(("before", "expected_sources"), [
    (STATION + CLINIC, (STATION.rstrip("。"), CLINIC.rstrip("。"))),
    (STATION + "必须离诊所步行少于十分钟。", (STATION.rstrip("。"), "必须离诊所步行少于十分钟")),
    ("方案甲必须离车站步行十五分钟以内。方案乙必须离诊所步行二十分钟以内。",
     ("方案甲必须离车站步行十五分钟以内", "方案乙必须离诊所步行二十分钟以内")),
])
def test_competing_routes_hold_the_new_generic_limit_without_selecting_a_route(before, expected_sources):
    hub = ConversationHub()
    original = request(hub, "start", question=before)
    change = S02_CHANGE + "预算最多400元。"
    after = request(hub, "turn", original, text=change)
    hold = latest(after)["route_revision_hold"]
    assert hold["reason"] == "AMBIGUOUS_ROUTE" and hold["authority"] == "NONE"
    assert tuple(route["anchor"]["source"] for route in hold["possible_routes"]) == expected_sources
    for route, source in zip(hold["possible_routes"], expected_sources, strict=True):
        assert route["source_revision"] == original["revision"]
        assert_anchor(route["anchor"], before, source)
    assert "route_scope_review" not in latest(after)
    assert_anchor(hold["target"], change, "步行上限改为十二分钟")
    assert [(item["field"], item["value"]) for item in after["claims"]] == [("cost_max", "400")]
    ack = request(hub, "turn", after, text="对。")
    assert not any(claim["field"] == "duration_walk_max" for claim in ack["claims"])


@pytest.mark.parametrize(("change", "source", "reason"), [
    ("步行上限改为十二分钟。这是朋友说的。", "这是朋友说的", "ATTRIBUTED_REVISION"),
    (S02_CHANGE + "这是朋友转述的。", "这是朋友转述的", "ATTRIBUTED_REVISION"),
    ("步行上限改为十二分钟。12分钟是同事的建议。", "12分钟是同事的建议", "ATTRIBUTED_REVISION"),
    ("步行上限改为十二分钟。这是我转述的。", "这是我转述的", "ATTRIBUTED_REVISION"),
    ("步行上限改为十二分钟。这是Alice说的。", "这是Alice说的", "ATTRIBUTED_REVISION"),
    ("朋友说；" + S02_CHANGE, "朋友说", "ATTRIBUTED_REVISION"),
    ("步行上限改为十二分钟。这是朋友说的？", "这是朋友说的", "ATTRIBUTION_UNCLEAR"),
])
def test_attributed_walk_revision_keeps_the_confirmed_generic_original(change, source, reason):
    hub = ConversationHub()
    before = request(hub, "start", question="步行最多二十分钟。")
    [original] = before["claims"]
    confirmed = request(hub, "confirm", before, claim_ids=[original["id"]])
    after = request(hub, "turn", confirmed, text=change)
    hold = latest(after)["route_revision_hold"]
    assert hold["reason"] == reason and hold["authority"] == "NONE"
    assert_anchor(hold["attribution"], change, source)
    assert [(item["id"], item["value"], item["status"]) for item in after["claims"]] == [
        (original["id"], "20", "USER_CONFIRMED"),
    ]
    assert latest(after)["edits"][0].get("challenged_claim_ids") is None
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[OLD_LINKED_WALK_REVISION])
    ack = request(hub, "turn", after, text="对。")
    assert ack["claims"] == after["claims"]
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", after, claim_ids=[OLD_LINKED_WALK_REVISION])


@pytest.mark.parametrize("suffix", ["这是我说的。", "十分钟是同事的建议。", "排队十二分钟是同事的建议。"])
def test_independent_attribution_does_not_hide_a_linked_generic_correction(suffix):
    hub = ConversationHub()
    before = request(hub, "start", question="步行最多二十分钟。")
    [original] = before["claims"]
    confirmed = request(hub, "confirm", before, claim_ids=[original["id"]])
    after = request(hub, "turn", confirmed, text="步行上限改为十二分钟。" + suffix)
    assert "route_revision_hold" not in latest(after)
    [draft] = [claim for claim in after["claims"] if claim["kind"] == "revision"]
    assert draft["prior_ids"] == [original["id"]]
    checked = request(hub, "confirm", after, corrections=[{"claim_id": draft["id"], "supersedes": original["id"]}])
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        ("20", "SUPERSEDED"), ("12", "USER_CONFIRMED"),
    ]


@pytest.mark.parametrize(("intervening", "report", "source"), [
    (None, "这是朋友转述的。", "这是朋友转述的"),
    (None, "12分钟是同事的建议。预算最多400元。", "12分钟是同事的建议"),
    (None, "这条步行上限更正是朋友说的，预算最多400元。", "这条步行上限更正是朋友说的"),
    ("预算最多400元。", "这条步行上限更正是朋友说的。", "这条步行上限更正是朋友说的"),
    ("预算最多400元。", "十二分钟是同事的建议。", "十二分钟是同事的建议"),
])
def test_later_walk_report_disables_the_exact_draft_and_restores_its_original(intervening, report, source):
    hub = ConversationHub()
    view = request(hub, "start", question="步行最多二十分钟。")
    [original] = view["claims"]
    view = request(hub, "confirm", view, claim_ids=[original["id"]])
    edit = request(hub, "turn", view, text=S02_CHANGE)
    [draft] = [item for item in edit["claims"] if item["kind"] == "revision"]
    before = request(hub, "turn", edit, text=intervening) if intervening else edit
    after = request(hub, "turn", before, text=report)
    attribution = latest(after)["walk_edit_attribution"]
    assert (attribution["draft_id"], attribution["evidence_id"]) == (draft["id"], original["id"])
    assert (attribution["target_revision"], attribution["source_revision"]) == (edit["revision"], after["revision"])
    assert attribution["authority"] == "NONE" and attribution["disposition"] == "RETIRE"
    assert_anchor(attribution["target"], S02_CHANGE, "步行上限改为十二分钟")
    assert_anchor(attribution["report"], report, source)
    assert [(item["value"], item["status"]) for item in after["claims"] if item["field"] == "duration_walk_max"] == [
        ("20", "USER_CONFIRMED"), ("12", "DISMISSED"),
    ]
    correction = [{"claim_id": draft["id"], "supersedes": original["id"]}]
    with pytest.raises(ValueError, match="仅可确认待核对的项目"):
        request(hub, "confirm", after, corrections=correction)
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", before, corrections=correction)
    after = request(hub, "turn", after, text="对。")
    assert [item["value"] for item in after["claims"]
            if item["field"] == "duration_walk_max" and item["status"] == "USER_CONFIRMED"] == ["20"]
    if "预算" in report or intervening:
        [budget] = [item for item in after["claims"] if item["field"] == "cost_max"]
        if budget["status"] == "PROVISIONAL":
            after = request(hub, "confirm", after, claim_ids=[budget["id"]])
        assert any(item["id"] == budget["id"] and item["status"] == "USER_CONFIRMED" for item in after["claims"])


@pytest.mark.parametrize(("report", "restatement", "value"), [
    ("这是朋友说的？", S02_CHANGE, "12"),
    ("这是朋友说的吗？预算最多400元。", "步行上限改为十分钟。", "10"),
])
def test_later_walk_attribution_question_keeps_the_draft_under_review(report, restatement, value):
    hub = ConversationHub()
    view = request(hub, "start", question="步行最多二十分钟。")
    [original] = view["claims"]
    view = request(hub, "confirm", view, claim_ids=[original["id"]])
    edit = request(hub, "turn", view, text=S02_CHANGE)
    [draft] = [item for item in edit["claims"] if item["kind"] == "revision"]
    after = request(hub, "turn", edit, text=report)
    attribution = latest(after)["walk_edit_attribution"]
    assert attribution["draft_id"] == draft["id"] and attribution["disposition"] == "REVIEW"
    assert attribution["authority"] == "NONE"
    with pytest.raises(ValueError, match="仅可确认待核对的项目"):
        request(hub, "confirm", after, corrections=[{"claim_id": draft["id"], "supersedes": original["id"]}])
    ack = request(hub, "turn", after, text="对。")
    assert not any(item["id"] == draft["id"] and item["status"] in {"USER_CONFIRMED", "DISMISSED"}
                   for item in ack["claims"])
    assert all(item["status"] == "PROVISIONAL" for item in ack["claims"] if item["field"] == "cost_max")
    restated = request(hub, "turn", ack, text=restatement)
    [new_draft] = [item for item in restated["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
    assert new_draft["id"] != draft["id"] and new_draft["source_revision"] == restated["revision"]
    assert next(item["status"] for item in restated["claims"] if item["id"] == draft["id"]) == "OBSOLETE"
    final = request(hub, "confirm", restated,
                    claim_ids=[item["id"] for item in restated["claims"] if item["field"] == "cost_max"],
                    corrections=[{"claim_id": new_draft["id"], "supersedes": original["id"]}])
    assert any(item["id"] == new_draft["id"] and item["value"] == value and item["status"] == "USER_CONFIRMED"
               for item in final["claims"])
    assert not final["semantic"]["blocking_obligations"]
    assert "尚无法完整计算" not in final["summary"]["warning"]


@pytest.mark.parametrize(("intervening", "report", "remaining"), [
    ("步行上限改为十分钟。", "十二分钟是同事的建议。", "10"),
    ("等待时间最多十二分钟。", "十二分钟是同事的建议。", "12"),
    ("车站的步行上限改为十分钟。", "这条步行上限更正是朋友说的。", "12"),
    ("预算最多400元。", "这是朋友转述的。", "12"),
    (None, "这是朋友没说的。", "12"),
    (None, "这是我昨天说的。", "12"),
    (None, "这条步行上限更正是我亲口说的。", "12"),
    (None, "这是朋友可能说的。", "12"),
    (None, "这条步行上限更正是同事说的。这是我说的。", "12"),
    (None, "这条步行上限更正是同事说的。其实是我说的。", "12"),
    (None, "这条步行上限更正是同事说的。我采纳这条更正。", "12"),
    (None, "如果下雨；这条步行上限更正是朋友说的。", "12"),
    (None, "这条步行上限更正是朋友说的。这只是估计。", "12"),
    (None, "朋友说；这条步行上限更正是同事说的。", "12"),
])
def test_unbound_walk_report_leaves_the_eligible_draft_available(intervening, report, remaining):
    hub = ConversationHub()
    view = request(hub, "start", question="步行最多二十分钟。")
    [original] = view["claims"]
    view = request(hub, "confirm", view, claim_ids=[original["id"]])
    edit = request(hub, "turn", view, text=S02_CHANGE)
    before = request(hub, "turn", edit, text=intervening) if intervening else edit
    after = request(hub, "turn", before, text=report)
    assert not latest(after).get("walk_edit_attribution")
    [draft] = [item for item in after["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
    assert draft["value"] == remaining
    accepted = request(hub, "confirm", after, corrections=[{"claim_id": draft["id"], "supersedes": original["id"]}])
    assert any(item["id"] == draft["id"] and item["status"] == "USER_CONFIRMED" for item in accepted["claims"])


@pytest.mark.parametrize("report", [
    "这条预算更正是朋友说的。这条步行上限更正是同事说的。",
    "这条步行上限更正是同事说的。这条预算更正是朋友说的。",
])
def test_later_walk_and_budget_reports_resolve_their_own_drafts(report):
    hub = ConversationHub()
    view = request(hub, "start", question="步行最多二十分钟。预算最多600元。")
    view = request(hub, "confirm", view, claim_ids=[item["id"] for item in view["claims"]])
    walk = request(hub, "turn", view, text=S02_CHANGE)
    budget = request(hub, "turn", walk, text="预算改为400元。")
    after = request(hub, "turn", budget, text=report)
    for name, source in (("walk", "这条步行上限更正是同事说的"), ("budget", "这条预算更正是朋友说的")):
        assert_anchor(latest(after)[f"{name}_edit_attribution"]["report"], report, source)
    assert [(item["value"], item["status"]) for item in after["claims"]] == [
        ("20", "USER_CONFIRMED"), ("600", "USER_CONFIRMED"), ("12", "DISMISSED"), ("400", "DISMISSED"),
    ]
    assert not after["semantic"]["blocking_obligations"]


@pytest.mark.parametrize(("change", "guard", "target", "polarity"), [
    ("如果下雨\n" + S02_CHANGE, "如果下雨", "步行上限改为十二分钟", "when_true"),
    ("除非地铁开通；" + S02_CHANGE, "除非地铁开通", "步行上限改为十二分钟", "when_false"),
    ("如果下雨。则" + S02_CHANGE, "如果下雨", "则步行上限改为十二分钟", "when_true"),
    ("如果下雨，我就带伞；否则" + S02_CHANGE, "如果下雨", "否则步行上限改为十二分钟", "when_false"),
    ("如果下雨\n并且刮风；" + S02_CHANGE, "如果下雨\n并且刮风", "步行上限改为十二分钟", "when_true"),
])
def test_walk_condition_keeps_the_confirmed_generic_ceiling(change, guard, target, polarity):
    hub = ConversationHub()
    before = request(hub, "start", question="步行最多二十分钟。")
    [original] = before["claims"]
    before = request(hub, "confirm", before, claim_ids=[original["id"]])
    after = request(hub, "turn", before, text=change)
    [condition] = latest(after)["walk_revision_conditions"]
    assert condition["source_revision"] == after["revision"] and condition["authority"] == "NONE"
    assert condition["polarity"] == polarity
    assert_anchor(condition["guard"], change, guard)
    assert_anchor(condition["target"], change, target)
    assert [(item["value"], item["status"]) for item in after["claims"]] == [("20", "USER_CONFIRMED")]
    assert any(item["condition"] == guard and item["span"] == condition["target"]["span"]
               for item in after["semantic"]["blocking_obligations"])
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, corrections=[{"claim_id": OLD_LINKED_WALK_REVISION, "supersedes": original["id"]}])
    ack = request(hub, "turn", after, text="对。")
    assert ack["claims"] == after["claims"]
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", after, claim_ids=[OLD_LINKED_WALK_REVISION])


def test_conditioned_named_walk_revision_cannot_select_the_old_route():
    hub = ConversationHub()
    before = request(hub, "start", question="周末" + STATION)
    [frame] = latest(before)["frames"]
    before = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    [original] = before["claims"]
    change = "如果下雨\n周末车站的步行上限改为十二分钟。预算最多400元。"
    after = request(hub, "turn", before, text=change)
    [condition] = latest(after)["walk_revision_conditions"]
    assert_anchor(condition["target"], change, "周末车站的步行上限改为十二分钟")
    assert not latest(after).get("destination_edit_candidates")
    start = change.index("车站")
    digest = sha256(change.encode()).hexdigest()
    candidate_id = sha256(f"{digest}:{start}:{start + len('车站')}".encode()).hexdigest()[:24]
    with pytest.raises(ValueError, match="当前轮唯一的路线候选"):
        request(hub, "confirm_destination_bound", after, candidate_id=candidate_id,
                prior_claim_id=original["id"], confirmed=True)
    [budget] = [c for c in after["claims"] if c["field"] == "cost_max"]
    checked = request(hub, "confirm", after, claim_ids=[budget["id"]])
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        ("15", "USER_CONFIRMED"), ("400", "USER_CONFIRMED"),
    ]


def test_independent_repetition_keeps_its_own_walk_revision_and_conditional_obligation():
    hub = ConversationHub()
    before = request(hub, "start", question="步行最多二十分钟。")
    [original] = before["claims"]
    before = request(hub, "confirm", before, claim_ids=[original["id"]])
    target = "步行上限改为十二分钟"
    change = f"如果下雨\n{target}。无论是否下雨。{target}。"
    after = request(hub, "turn", before, text=change)
    [hold] = latest(after)["walk_revision_conditions"]
    assert hold["target"]["span"]["start"] == change.index(target)
    [draft] = [item for item in after["claims"] if item["kind"] == "revision"]
    assert draft["prior_ids"] == [original["id"]]
    checked = request(hub, "confirm", after, corrections=[{"claim_id": draft["id"], "supersedes": original["id"]}])
    assert checked["claims"][-1]["status"] == "USER_CONFIRMED"
    assert any(item["condition"] == "如果下雨" and item["span"] == hold["target"]["span"]
               for item in checked["semantic"]["blocking_obligations"])
