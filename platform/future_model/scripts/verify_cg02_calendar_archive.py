"""Check signed calendar evidence through native save, backup and readback."""

import argparse
import asyncio
from contextlib import nullcontext
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from psychohistory import api
from psychohistory.decision_api import PREFIX_V05
from psychohistory.decision_service import personal_data_root
from verify_cg02_calendar_provenance import ConversationHub, controlled_ingest, replay
import verify_v14_runtime as transports


def checked_sources(snapshot):
    assert snapshot["analysis_status"] == "RECOMPUTE_REQUIRED" and snapshot["analysis"] is None
    audit = snapshot["calendar_sources"]
    assert audit["authority"] == "NONE"
    inputs = {}
    rule = None
    sources = []
    for entry in audit["entries"]:
        binding = entry["binding"]
        months = binding.get("month_sources", [])
        if "month_source" in binding:
            months = [binding["month_source"]]
        assert all(entry["source"][month["start"]:month["end"]] == month["source"] for month in months)
        sources.append({key: entry[key] for key in ("field", "subject", "value", "source", "status", "calendar_reference")}
                       | {"month_sources": months})
        if entry["field"] == "historical_budget":
            [key] = binding["keys"]
            inputs[key["option_id"], key["period"]] = Decimal(entry["value"])
        elif entry["field"] == "historical_condition":
            rule = binding
    assert rule is not None and all(key["period"] == "2026-11" for key in rule["keys"])
    tested, limited = (inputs[key["option_id"], key["period"]] for key in rule["keys"])
    lower, upper = map(Decimal, rule["thresholds"])
    assert tested > lower and limited <= upper
    return sources


async def api_archive(model, digest):
    factory = api.create_conversation_root
    roots = []

    def capture_root(root, **kwargs):
        roots.append(personal_data_root(root))
        return factory(root, **kwargs)

    with (patch.object(api, "create_conversation_root", capture_root),
          patch.object(ConversationHub, "_ingest", controlled_ingest(ConversationHub._ingest))):
        async with transports.authenticated_api(model, digest) as client:
            async def post(operation, payload):
                response = await client.client.post(f"{PREFIX_V05}/{operation}", json=payload)
                response.raise_for_status()
                return response.json()

            epoch = (await post("consent", {}))["epoch"]
            saved = await replay(client, save_epoch=epoch)
            backup = await post("export", {"epoch": epoch})
            assert backup["backup_version"] == "1.10.0"
            [root] = roots
            db = root / "records.sqlite3"
            db.rename(root / "before-calendar-restore.sqlite3")
            args = {"epoch": epoch, "backup": backup}
            assert (await post("restore", args))["eligible"] and not db.exists()
            assert (await post("restore", {**args, "confirm": True}))["decision_count"] == 1
            assert (await post("restore", {**args, "confirm": True}))["decision_count"] == 0
            record = await post("record", {"epoch": epoch, "decision_id": saved["decision_id"]})
            [snapshot] = record["snapshots"]
            return checked_sources(snapshot)


async def cli_archive(model, digest):
    fixture = (
        'sys.path.insert(0, "scripts")\n'
        'from verify_cg02_calendar_provenance import ConversationHub, controlled_ingest\n'
        'ConversationHub._ingest = controlled_ingest(ConversationHub._ingest)\n'
    )
    bootstrap = transports.OFFLINE_BOOTSTRAP.replace('runpy.run_module', fixture + 'runpy.run_module', 1)
    with TemporaryDirectory(prefix="cg02-calendar-archive-") as directory:
        root = personal_data_root(Path(directory))

        def records(operation, payload=None):
            process = run([sys.executable, "-c", transports.OFFLINE_BOOTSTRAP, "--data", directory,
                           "decision-v05", operation], input=json.dumps(payload), text=True, encoding="utf-8",
                          capture_output=True, timeout=30, check=True)
            return json.loads(process.stdout)

        epoch = records("grant")["epoch"]
        with (patch.object(transports, "TemporaryDirectory", lambda **kwargs: nullcontext(directory)),
              patch.object(transports, "OFFLINE_BOOTSTRAP", bootstrap)):
            async with transports.offline_cli(model, digest) as client:
                saved = await replay(client, save_epoch=epoch)
        backup = records("export", {"epoch": epoch})
        assert backup["backup_version"] == "1.10.0"
        db = root / "records.sqlite3"
        db.rename(root / "before-calendar-restore.sqlite3")
        args = {"epoch": epoch, "backup": backup}
        assert records("restore", args)["eligible"] and not db.exists()
        assert records("restore", {**args, "confirm": True})["decision_count"] == 1
        assert records("restore", {**args, "confirm": True})["decision_count"] == 0
        [snapshot] = records("record", {"epoch": epoch, "decision_id": saved["decision_id"]})["snapshots"]
        return checked_sources(snapshot)


async def native(model, digest):
    api_sources = await api_archive(model, digest)
    cli_sources = await cli_archive(model, digest)
    assert api_sources == cli_sources
    outcome = {"backup_version": "1.10.0", "evidence": api_sources, "derived_analysis": "RECOMPUTE_REQUIRED",
               "historical_recomputation": "PASS", "authority": "NONE"}
    encoded = json.dumps(outcome, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**outcome, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
