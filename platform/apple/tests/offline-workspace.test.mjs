import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';
import { analyze as browserAnalyze } from '../../mobile/src/decision.mjs';

const bundle = new URL('../Sources/DecisionProtocol/Resources/OfflineEngine.js', import.meta.url);
const sha256 = text => createHash('sha256').update(text).digest('hex');
const fixture = '我该留在虚构岗位甲，还是接受虚构岗位乙？每周最多到岗两天。';

function workspace() {
  assert.ok(existsSync(bundle), 'The Apple target must ship the on-device engine bundle.');
  const sandbox = {};
  runInNewContext(readFileSync(bundle, 'utf8'), sandbox);
  let next = 0;
  const call = sandbox.PsychohistoryOffline.createOfflineWorkspace(sha256, () => (++next).toString(16).padStart(32, '0'));
  return (operation, input = {}) => JSON.parse(call(operation, JSON.stringify(input)));
}

function success(response) {
  assert.equal(response.ok, true, response.message);
  return response.value;
}

function prepare(run) {
  const initial = success(run('start', { text: fixture }));
  assert.equal(initial.question, fixture);
  assert.equal(initial.options.length, 0);
  assert.ok(initial.claims.some(row => row.role === 'constraint' && row.source.includes('每周最多到岗两天')));
  assert.equal(run('analyze').ok, false);
  for (const { id } of initial.claims) success(run('resolve', { id, action: 'accept' }));
  const turn = success(run('turn', { text: '一天。' }));
  const measure = turn.claims.find(row => row.role === 'measurement');
  assert.equal(measure.subject, '留在虚构岗位甲');
  assert.equal(measure.unit, 'days/week');
  success(run('resolve', { id: measure.id, action: 'accept' }));
  let draft = success(run('deadline', { text: '周五' }));
  draft = success(run('objective', { label: '每周到岗天数', unit: 'days/week', direction: 'min' }));
  const [first, second] = draft.options;
  const [limit] = draft.constraints;
  const [objective] = draft.objectives;
  success(run('quantity', { optionId: second.id, fieldId: limit.id, target: 'measurements',
    lower: '3', upper: '3', kind: 'fact', source: '岗位乙书面条件' }));
  success(run('quantity', { optionId: first.id, fieldId: objective.id, target: 'scores',
    lower: '1', upper: '1', kind: 'fact', source: '岗位甲书面条件' }));
  success(run('quantity', { optionId: second.id, fieldId: objective.id, target: 'scores',
    lower: '3', upper: '3', kind: 'fact', source: '岗位乙书面条件' }));
  return { first, second, limit };
}

test('packaged offline intake computes through the shared hard-constraint gate', async () => {
  const run = workspace();
  const { first, second } = prepare(run);
  assert.equal(run('analyze').ok, false);
  const confirmed = success(run('confirm', { constraints: true, context: true }));
  const report = success(run('analyze')).report;
  assert.match(report.input_hash, /^[0-9a-f]{64}$/);
  assert.equal(report.capability_contract.runtime, 'OFFLINE_NATIVE');
  assert.equal(report.execution.available, false);
  assert.deepEqual(report.feasibility.map(({ option_id, status }) => [option_id, status]), [
    [first.id, 'ACCEPT'], [second.id, 'REJECT'],
  ]);
  const input = JSON.parse(success(run('export')));
  const browser = await browserAnalyze({ ...input, revision: confirmed.revision, confirmed: true, constraints_confirmed: true });
  assert.equal(report.input_hash, browser.input_hash);
  assert.deepEqual(report.feasibility, browser.feasibility);
});

test('an edited draft invalidates its analysis and keeps unresolved candidates explicit', () => {
  const run = workspace();
  prepare(run);
  success(run('confirm', { constraints: true, context: true }));
  const first = success(run('analyze'));
  const text = '  现在把每周到岗上限改为四天。  ';
  const revised = success(run('turn', { text }));
  assert.ok(revised.revision > first.revision);
  assert.equal(revised.report, null);
  assert.equal(revised.confirmed, false);
  assert.equal(revised.supplements.at(-1), text);
  assert.equal(run('analyze').ok, false);
  assert.ok(revised.claims.some(row => row.status === 'PROVISIONAL'));
  assert.equal(run('confirm', { constraints: true, context: true }).ok, false);
});

test('workspace import creates an unconfirmed draft and excludes remote receipts', () => {
  const run = workspace();
  prepare(run);
  success(run('confirm', { constraints: true, context: true }));
  const before = success(run('analyze'));
  const exported = JSON.parse(success(run('export')));
  assert.equal(exported.confirmed, false);
  assert.equal(exported.constraints_confirmed, false);
  assert.equal(exported.workflow_version, '0.5.0');
  exported.confirmed = exported.constraints_confirmed = true;
  const imported = success(run('import', { text: JSON.stringify(exported) }));
  assert.notEqual(imported.decision_id, before.decision_id);
  assert.equal(imported.confirmed, false);
  assert.equal(imported.constraints_confirmed, false);
  assert.equal(imported.report, null);
  assert.equal(run('analyze').ok, false);
  const turn = success(run('turn', { text: '合同来源待核对。' }));
  assert.equal(turn.imported, true);
  assert.equal(run('confirm', { constraints: true, context: true }).ok, false);
  assert.equal(success(run('confirm', { constraints: true, context: true, importReview: true })).confirmed, true);
  assert.equal(run('import', { text: JSON.stringify({ ...exported, conversation_version: '0.8.0' }) }).ok, false);
  assert.equal(success(run('view')).decision_id, imported.decision_id);
});

test('CG09 bundled read-only portfolio projection', () => {
  const sandbox = {};
  runInNewContext(readFileSync(bundle, 'utf8'), sandbox);
  const cases = JSON.parse(readFileSync(new URL('../../mobile/tests/portfolio.json',import.meta.url)));
  for (const [name,expected,q] of cases) {
    assert.equal(sandbox.PsychohistoryOffline.readPortfolio(q).status,expected,name);
  }
});

test('CG10 bundle computes resolved trial gaps only', () => {
  const sandbox = {};
  runInNewContext(readFileSync(bundle, 'utf8'), sandbox);
  const s = JSON.parse(readFileSync(new URL('../../mobile/tests/cg10.json', import.meta.url)));
  const result = sandbox.PsychohistoryOffline.resourceGaps(s);
  assert.deepEqual(JSON.parse(JSON.stringify(result.plans)), s.expected);
  s.events[1].kind = 'withdraw';
  assert.equal(sandbox.PsychohistoryOffline.resourceGaps(s).status, 'UNKNOWN');
});
