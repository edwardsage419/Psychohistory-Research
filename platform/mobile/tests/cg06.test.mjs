import test from 'node:test';
import assert from 'node:assert/strict';
import { readJointTrial } from '../src/decision.mjs';

test('joint trial is inert and inconsistent or unknown versions degrade', () => {
  const query = { version: '1.3.0', authority: 'NONE', scope: 'HYPOTHETICAL', status: 'INVARIANT',
    semantic_ir: { version: 'cg06/1', qualification: 'trial' }, totals: [110, 300], limits: [100, 300],
    deficit: [10, 0], outcomes: { '@joint': 'FAIL' } };
  const row = readJointTrial(JSON.parse(JSON.stringify(query)));
  assert.equal(row.yuanShort, 10);
  assert.equal(row.scope, 'DISPLAY_ONLY');
  for (const patch of [{ version: '2' }, { authority: 'LIVE' }, { status: 'UNKNOWN' },
    { deficit: [0, 0] }, { totals: [2 ** 54, 0] }, { outcomes: { '@joint': 'PASS' } }]) {
    assert.equal(readJointTrial({ ...query, ...patch }).status, 'UNKNOWN');
  }
});
