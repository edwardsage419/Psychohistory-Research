import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {readHorizon} from '../src/decision.mjs';

test('CG08 checks timing even with positive closing cash', () => {
  const input = JSON.parse(readFileSync(new URL('horizon.json',import.meta.url)));
  assert.deepEqual(readHorizon(input),{authority:'NONE',scope:'DISPLAY_ONLY',currency:'CNY',status:'FAIL',gap:40,closing:10});
  for (const mutate of [q=>q.semantic_ir.ledger.rows[1].gap=0,q=>q.semantic_ir.jobs[0].minutes=10,
    q=>q.semantic_ir.version='future',q=>q.semantic_ir.ledger.rows.pop(),q=>q.authority='ACTION']) {
    const copy=structuredClone(input);
    mutate(copy);
    assert.equal(readHorizon(copy).status,'UNKNOWN');
  }
});
