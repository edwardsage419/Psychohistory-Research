"""Exercise a pinned model and ledger-based schedule through API and socket-denied CLI."""
import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime
import json
import os
from pathlib import Path
from statistics import median
from subprocess import PIPE, Popen
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from evaluate_v07_public import ROOT, Replay, bind, replay_api
from v07_offline_check import OFFLINE_BOOTSTRAP

PREFIX = "/api/v9/decisions"
TEXT = ("接下来六天可以排程。第二天已占用。准备资料可以在第一到第四天安排，耗时一天，花费20元。"
        "现场提交可以在第三到第六天安排，耗时一天，花费35元，需要先完成准备资料。"
        "必须完成现场提交。没有其他未入账承诺支出。")


@asynccontextmanager
async def offline_cli(model, digest):
    class Client:
        async def post(self, route, json):
            operation = route.rsplit("/", 1)[-1]
            child.stdin.write(encode({"operation": operation, "data": json}) + "\n")
            child.stdin.flush()
            raw = child.stdout.readline()
            if not raw:
                raise RuntimeError("Offline CLI ended before replying")
            return SimpleNamespace(status_code=200, json=lambda: decode(raw))

    encode, decode = json.dumps, json.loads
    with TemporaryDirectory(prefix="ph-v14-offline-") as directory, Popen(
        [sys.executable, "-c", OFFLINE_BOOTSTRAP, "--data", directory, "decision-v09",
         "--candidate-model", str(model), "--candidate-sha256", digest],
        stdin=PIPE, stdout=PIPE, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONPATH": str(ROOT / "platform/future_model/src")},
    ) as child:
        try:
            yield Replay(Client(), PREFIX)
        finally:
            child.stdin.close()
            if child.wait(timeout=10):
                raise RuntimeError("Offline CLI exited unsuccessfully")


@asynccontextmanager
async def authenticated_api(model, digest):
    from psychohistory import api

    create = api.create_app
    with patch.object(api, "create_app", lambda *args, **kwargs: create(
        *args, **kwargs, candidate_model=model, candidate_sha256=digest,
    )):
        async with replay_api(PREFIX, ROOT) as client:
            yield client


async def replay(transport, model, digest):
    async with transport(model, digest) as client:
        view = await client.request("start", {
            "question": "如果夜班有值守，青禾的工资不能低于一万，墨竹的通勤少于四十分钟。朋友说工资至少有一万元。"
        })
        [reading] = [p for p in view["semantic"]["turns"][-1]["alternative_parses"]
                     if p["key"] == "structured_zh@0.14.0"]
        assert reading["authority"] == "NONE" and view["analysis"] is None
        assert [c["reading"] for c in reading["candidates"]] == ["conditional", "conditional", "reported"]
        assert [c["kind"] for c in reading["candidates"]] == ["lower_inclusive", "upper_strict", "none"]
        today = datetime.now(UTC).date().isoformat()
        view = await client.request("update_resources", {**bind(view), "confirmed": True, "resources": {
            "as_of": today, "reserve": "20", "cash": {"currency": "CNY", "opening_balance": "80",
                "opening_date": today, "covered_through": today, "events": []}}})
        results = []
        for index in range(2):
            request = {**bind(view), "text": TEXT}
            draft = (await client.request("ledger_schedule_language", request))["analysis"]
            assert draft["status"] == "NEEDS_CONFIRMATION"
            result = (await client.request("ledger_schedule_language", {**request, "confirmed": True,
                "proposal_sha256": draft["proposal_sha256"]}))["analysis"]
            results.append({key: result[key] for key in ("status", "witness", "reason", "budget_minor")})
            if index == 0:
                view = await client.request("record_cash_event", {**bind(view), "confirmed": True, "event": {
                    "id": "actual-fee", "kind": "actual_expense", "amount": "10", "date": today, "source": "追加实付"}})
        assert results[0]["status"] == "FEASIBLE" and results[0]["witness"]["cost"] == 5500
        assert results[1]["status"] == "INFEASIBLE" and result["budget_adjustment_minor"] == 500
        await client.request("end", bind(view))
        return {"candidate_relations": [c["kind"] for c in reading["candidates"]],
                "schedule_cases": results, "minimum_additional_cash_minor": result["budget_adjustment_minor"],
                "requests": dict(client.calls), "start_ms": round(median(client.samples), 3)}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {"scope": "AUTHOR_SYNTHETIC_DEVELOPMENT", "artifact_sha256": args.sha256}
    for transport in (authenticated_api, offline_cli):
        result[transport.__name__] = await replay(transport, args.model.resolve(), args.sha256)
    for key in ("candidate_relations", "schedule_cases", "minimum_additional_cash_minor"):
        assert result["authenticated_api"][key] == result["offline_cli"][key]
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print("Authenticated API and socket-denied CLI agree on the model proposals and the revised ledger schedule.")


if __name__ == "__main__":
    asyncio.run(main())
