function check(value, description) { if (!value) throw new Error(description); }
check(typeof fetch === 'undefined' && typeof structuredClone === 'undefined', 'missing required headless boundary');
load('platform/apple/Sources/DecisionProtocol/Resources/OfflineEngine.js');
let nonce = 0;
// The Node suite verifies the SHA-256 value. This check isolates JavaScriptCore compatibility.
const dispatch = PsychohistoryOffline.createOfflineWorkspace(canonical => {
  check(canonical.includes('days/week'), 'digest did not see confirmed canonical state');
  return '6'.repeat(64);
}, () => String(++nonce).padStart(32, '0'));
function call(op, payload = {}) { return JSON.parse(dispatch(op, JSON.stringify(payload))); }
function accept(op, payload) { const response = call(op, payload); check(response.ok, response.message); return response.value; }
const draft = accept('start', { text: '我该留在虚构岗位甲，还是接受虚构岗位乙？每周最多到岗两天。' });
check(call('analyze').ok === false, 'unreviewed draft computed');
for (const claim of draft.claims) accept('resolve', { id: claim.id, action: 'accept' });
const turn = accept('turn', { text: '一天。' });
check(turn.supplements[0] === '一天。', 'raw follow-up was not retained');
accept('resolve', { id: turn.claims.find(row => row.role === 'measurement').id, action: 'accept' });
accept('deadline', { text: '周五' });
const checked = accept('objective', { label: '到岗天数', unit: 'days/week', direction: 'min' });
accept('quantity', { optionId: checked.options[1].id, fieldId: checked.constraints[0].id, target: 'measurements',
  lower: '3', upper: '3', kind: 'fact', source: '书面条件' });
accept('confirm', { constraints: true, context: true });
const report = accept('analyze').report;
check(report.feasibility[0].status === 'ACCEPT' && report.feasibility[1].status === 'REJECT', 'incorrect feasibility');
check(report.capability_contract.runtime === 'OFFLINE_NATIVE' && report.execution.available === false, 'incorrect capabilities');
const imported = accept('import', { text: accept('export') });
check(imported.decision_id !== draft.decision_id && imported.confirmed === false, 'import adopted old authority');
check(call('analyze').ok === false, 'unreviewed import computed');
print('JavaScriptCore offline probe passed');
