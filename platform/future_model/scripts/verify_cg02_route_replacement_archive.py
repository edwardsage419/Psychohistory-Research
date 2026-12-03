"""Verify two-source route history after authenticated and offline signed cold restore."""

import argparse
import asyncio
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from psychohistory import api
from psychohistory.decision_api import PREFIX_V05
from psychohistory.decision_evidence import EvidenceSource
from psychohistory.decision_service import personal_data_root
from verify_cg02_route_source_replacement import replay
import verify_v14_runtime as transports


def inspect_snapshot(snapshot):
    assert snapshot["analysis"] is None and snapshot["analysis_status"] == "RECOMPUTE_REQUIRED"
    [item] = snapshot["route_replacements"]
    assert item["authority"] == "NONE" and item["superseded_by"] is None
    original, replacement = (item[name] for name in ("prior", "current"))
    assert original["status"] == "OBSOLETE" and original["confirmed_at"] is None
    assert replacement["status"] == "USER_CONFIRMED" and replacement["replaces_proposal"] == original["id"]
    old, new = (EvidenceSource.model_validate(endpoint["proof"]) for endpoint in (original, replacement))
    assert old.revision < new.revision == replacement["proposal_replacement_revision"]
    assert (original["value"], replacement["value"], item["field"], item["subject"], item["unit"]) == (
        "15", "12", "route_walk_max::任何一套都", "车站", "minute",
    )
    limits = [row for row in snapshot["state"]["constraints"] if row["id"].startswith("talk-route-")]
    assert len(limits) == 1 and limits[0]["threshold"] == "12"
    return {"scope": item["field"], "subject": item["subject"], "authority": item["authority"],
            "derived_analysis": snapshot["analysis_status"], "prior": old.model_dump(mode="json"),
            "current": new.model_dump(mode="json"), "active_threshold": limits[0]["threshold"]}


async def cold_restore(post, root, epoch, result, *, version, coverage, inspect):
    backup = await post("export", {"epoch": epoch})
    assert backup["backup_version"] == version
    assert json.loads(backup["payload"])["coverage"][coverage] is True
    db = root / "records.sqlite3"
    db.rename(root / "before-cold-restore.sqlite3")
    args = {"epoch": epoch, "backup": backup}
    assert (await post("restore", args))["eligible"] and not db.exists()
    assert (await post("restore", {**args, "confirm": True}))["decision_count"] == 1
    assert (await post("restore", {**args, "confirm": True}))["decision_count"] == 0
    record = await post("record", {"epoch": epoch, "decision_id": result["decision_id"]})
    return inspect(record["snapshots"])


async def api_archive(model, digest, run_replay, restore):
    factory = api.create_conversation_root
    roots = []

    def capture(root, **kwargs):
        roots.append(personal_data_root(root))
        return factory(root, **kwargs)

    with patch.object(api, "create_conversation_root", capture):
        async with transports.authenticated_api(model, digest) as client:
            async def post(operation, payload):
                response = await client.client.post(f"{PREFIX_V05}/{operation}", json=payload)
                response.raise_for_status()
                return response.json()

            epoch = (await post("consent", {}))["epoch"]
            result = await run_replay(client, save_epoch=epoch)
            [root] = roots
            return await restore(post, root, epoch, result)


async def offline_archive(model, digest, run_replay, restore):
    with TemporaryDirectory(prefix="cg02-archive-") as directory:
        async def records(operation, payload=None):
            result = run([sys.executable, "-c", transports.OFFLINE_BOOTSTRAP, "--data", directory,
                          "decision-v05", operation], input=json.dumps(payload), text=True, encoding="utf-8",
                         capture_output=True, timeout=30, check=True)
            return json.loads(result.stdout)

        epoch = (await records("grant"))["epoch"]
        with patch.object(transports, "TemporaryDirectory", lambda **kwargs: nullcontext(directory)):
            async with transports.offline_cli(model, digest) as client:
                result = await run_replay(client, save_epoch=epoch)
        return await restore(records, personal_data_root(Path(directory)), epoch, result)


async def archive_native(model, digest, *, run_replay, version, coverage, inspect):
    async def restore(post, root, epoch, result):
        return await cold_restore(post, root, epoch, result, version=version, coverage=coverage, inspect=inspect)

    api_result = await api_archive(model, digest, run_replay, restore)
    cli_result = await offline_archive(model, digest, run_replay, restore)
    assert api_result == cli_result
    result = {"backup_version": version, "authenticated_api": api_result, "offline_cli": cli_result}
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**result, "sha256": sha256(encoded).hexdigest()}


async def native(model, digest):
    def inspect(snapshots):
        [snapshot] = snapshots
        return inspect_snapshot(snapshot)

    return await archive_native(model, digest, run_replay=replay, version="1.11.0", coverage="route_replacements",
                                inspect=inspect)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
