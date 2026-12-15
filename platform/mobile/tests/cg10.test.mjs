import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import {resourceGaps} from '../src/decision.mjs';

test('CG10 shared resource projection agrees with full Python replay', () => {
  const snapshot = JSON.parse(readFileSync(new URL('cg10.json', import.meta.url)));
  assert.deepEqual(resourceGaps(snapshot).plans, snapshot.expected);
  for (const change of [s => s.generation++, s => s.events.pop() && s.events.shift(),
      s => s.events.push(s.events[0]), s => s.events[1].branch = 'live',
      s => s.events[1].dependencies.push('stale'), s => s.events[0].kind = 'proposal']) {
    const bad = structuredClone(snapshot);
    change(bad);
    assert.equal(resourceGaps(bad).status, 'UNKNOWN');
  }
});
