"""Run CG02's signed two-receipt lifecycle with a read-only probe before each save."""
import asyncio
import json
from pathlib import Path

from verify_cg02_funding_archive import archive_native, inspect_independent, replay_independent


class Probe:
    def __init__(self, client):
        self.transport = client
        self.budgets = []

    def __getattr__(self, name):
        return getattr(self.transport, name)

    async def request(self, op, data):
        if op == "save":
            identity = {key: data[key] for key in ("session_id", "revision")}
            query = await self.transport.request("decision_query", identity)
            assert len(query["evidence"]["active"]) == 2 and query["authority"] == "NONE"
            budget = query["analysis"]["budget_minor"]
            self.budgets.append(budget)
            branch = await self.transport.request("decision_query", {**identity, "scenario_text": "假设多花5.01人民币"})
            assert branch["analysis"]["budget_minor"] == budget - 501 and not branch["analysis"]["witness"]
            assert await self.transport.request("decision_query", identity) == query
        return await self.transport.request(op, data)


async def exercise(client, *, save_epoch):
    probe = Probe(client)
    result = await replay_independent(probe, save_epoch=save_epoch)
    assert probe.budgets == [14500, 13500, 14500]
    return result


if __name__ == "__main__":
    model = Path("models/v15_competing_nominal_roles_fusion_zh.json").resolve()
    digest = "f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7"
    print(json.dumps(asyncio.run(archive_native(model, digest, run_replay=exercise, version="1.15.0",
                     coverage="independent_funding_schedule", inspect=inspect_independent)), ensure_ascii=False, indent=2))
