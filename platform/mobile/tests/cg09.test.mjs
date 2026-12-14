import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import {readPortfolio} from '../src/decision.mjs';

test('CG09 isolated calendar and cash projections', () => {
  const cases = JSON.parse(readFileSync(new URL('portfolio.json',import.meta.url)));
  for (const [name,expected,q] of cases) assert.equal(readPortfolio(q).status,expected,name);
  for (const mutate of [ir=>ir.moves[0][3]++,ir=>ir.truncated=true,
      ir=>ir.accounts['学习'].currency='EUR',ir=>ir.assignments[0][0].job.minutes=200]) {
    const q = structuredClone(cases[1][2]);
    mutate(q.semantic_ir);
    assert.equal(readPortfolio(q).status,'UNKNOWN');
  }
});
