"""Probe schedule payment qualification and UTC rollover at the native entry point."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diagnose_cr04_revisions import call, create_conversation_root

TEXT = ("接下来六天可以排程。第二天已占用。准备资料可以在第一到第四天安排，耗时一天，花费20元。"
        "现场提交可以在第三到第六天安排，耗时一天，花费35元，需要先完成准备资料。"
        "必须完成现场提交。没有其他未入账承诺支出。")


def run(root):
    hub = create_conversation_root(root)
    now = datetime.now(UTC)
    today = now.date().isoformat()
    initial = call(hub, "start", question="安排进度")
    initial = call(hub, "update_resources", initial, confirmed=True, resources={
        "as_of": today, "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "80", "opening_date": today,
                 "covered_through": today, "events": []},
    })
    draft = call(hub, "ledger_schedule_language", initial, text=TEXT, track=True)["analysis"]
    tracked = call(hub, "ledger_schedule_language", initial, text=TEXT, track=True, confirmed=True,
                   proposal_sha256=draft["proposal_sha256"])
    start = tracked["tracked_schedule"]["analysis"]
    assert start["status"] == "FEASIBLE"
    event = {"id": "material-payment", "kind": "actual_expense", "amount": "20",
             "date": today, "source": "准备资料的款项已付"}
    paid = call(hub, "record_cash_event", tracked, confirmed=True, event=event)
    pause = paid["tracked_schedule"]
    assert pause == {"status": "PAUSED", "reason": "CASH_SCOPE_REVIEW_REQUIRED", "authority": "NONE"}
    try:
        call(hub, "ledger_schedule_language", paid, text=TEXT, track=True, confirmed=True,
             proposal_sha256=draft["proposal_sha256"])
    except ValueError:
        stale_rejected = True
    else:
        raise AssertionError("Previous proposal was accepted after payment")

    fresh = call(hub, "ledger_schedule_language", paid, text=TEXT, track=True)["analysis"]
    retracked = call(hub, "ledger_schedule_language", paid, text=TEXT, track=True, confirmed=True,
                     proposal_sha256=fresh["proposal_sha256"])
    reentered = retracked["tracked_schedule"]["analysis"]
    assert reentered["status"] == "INFEASIBLE"
    residual_text = ("接下来六天可以排程。第二天已占用。"
                     "现场提交可以在第三到第六天安排，耗时一天，花费35元。"
                     "必须完成现场提交。没有其他未入账承诺支出。")
    residual_draft = call(hub, "ledger_schedule_language", retracked, text=residual_text, track=True)["analysis"]
    residual = call(hub, "ledger_schedule_language", retracked, text=residual_text, track=True, confirmed=True,
                    proposal_sha256=residual_draft["proposal_sha256"])
    residual_status = residual["tracked_schedule"]["analysis"]["status"]
    assert residual_status == "FEASIBLE"

    class Tomorrow(datetime):
        @classmethod
        def now(cls, tz=None):
            return (now + timedelta(days=1)).astimezone(tz)

    with patch("psychohistory.decision_conversation.datetime", Tomorrow):
        rolled = call(hub, "turn", residual, text="今天再看看安排。")
    rollover = rolled["tracked_schedule"]
    assert rollover == {"status": "PAUSED", "reason": "DATE_OR_AUTHORITY_CHANGED", "authority": "NONE"}
    return {"initial": start["status"], "payment": pause, "old_proposal_rejected": stale_rejected,
            "unchanged_plan_resubmitted": reentered["status"], "manual_remaining_plan": residual_status, "rollover": rollover}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
