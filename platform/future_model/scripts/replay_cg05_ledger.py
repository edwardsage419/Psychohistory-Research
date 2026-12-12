"""Exercise two signed sources, a real correction, reversal, and cold restore."""
import asyncio
import json
from pathlib import Path
from verify_cg02_funding_archive import archive_native, inspect_independent, replay_independent, PAYMENT
from replay_cg04_ledger import Probe


class Aligned(Probe):
    async def request(self, op, data):
        if op == 'save':
            identity = {key: data[key] for key in ('session_id', 'revision')}

            async def ask(prefix):
                return await self.transport.request('decision_query', dict(
                    **identity, scenario_text=prefix + '，假设另有支出5.01人民币'))

            candidate = await ask(PAYMENT + '、「芷川器材」的押金')
            assert candidate['identity']['candidates'] == [['book'], ['deposit']]
            assert candidate['reason'] == 'TASK_IDENTITY_REQUIRED' and 'analysis' not in candidate
            trial = await ask('book、deposit')
            assert trial['authority'] == 'NONE' and trial['scope'] == 'HYPOTHETICAL'
            assert len(trial['identity']['tasks']) == 2
            current = await self.transport.request('decision_query', identity)
            assert trial['analysis']['budget_minor'] == current['analysis']['budget_minor'] - 501
            assert trial['identity']['parent'] == current['dependency_sha256']
        return await super().request(op, data)


async def exercise(client, *, save_epoch):
    probe = Aligned(client)
    result = await replay_independent(probe, save_epoch=save_epoch)
    assert probe.budgets == [14500, 13500, 14500]
    return result


if __name__ == '__main__':
    print(json.dumps(asyncio.run(archive_native(
        Path('models/v15_competing_nominal_roles_fusion_zh.json').resolve(),
        'f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7',
        run_replay=exercise, version='1.15.0', coverage='independent_funding_schedule',
        inspect=inspect_independent)), indent=2))
