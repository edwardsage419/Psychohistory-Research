import test from 'node:test';
import assert from 'node:assert/strict';
import { readJointTrial } from '../src/decision.mjs';

test('CG07 displays the original currency and validates both resource totals', () => {
  const frame = { currency: 'USD', limits: [200, 60], costs: { a: [201, 60] }, issue: '', money_scale: 100 };
  const query = { version: '1.4.0', authority: 'NONE', scope: 'HYPOTHETICAL', status: 'INVARIANT',
    semantic_ir: { version: 'cg07/1', authority: 'NONE', qualification: 'trial', frame },
    totals: [201, 60], limits: [200, 60], deficit: [1, 0], outcomes: { '@joint': 'FAIL' } };
  const result = readJointTrial(query);
  assert.equal(result.moneyShort, 1);
  assert.equal(result.currency, 'USD');
  assert.equal(result.scale, 100);
  assert.equal(result.authority, 'NONE');
  for (const patch of [{ costs: {} }, { issue: 'scope' }, { currency: 'UNKNOWN' }, { money_scale: 0 }]) {
    query.semantic_ir.frame = { ...frame, ...patch };
    assert.equal(readJointTrial(query).status, 'UNKNOWN');
  }
});
