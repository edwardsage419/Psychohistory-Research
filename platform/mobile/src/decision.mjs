import { normalizeDecision, canonicalDecision, decisionWorkflowVersion } from './decision-contract.mjs';
import { buildPlan, questionsFor } from './decision-plan.mjs';
import { stripText } from './core.mjs';
import { beginIntake } from './decision-intake.mjs';
import { modelCards, platformCapabilities } from './platform-contract.generated.mjs';
import * as scoring from './scoring.mjs';
import * as information from './information.mjs';
import { immediateAvailability, timingActions } from './timing.mjs';
import { timingInvestigation } from './timing-investigation.mjs';

export { normalizeDecision };
export const HUB_VERSION = decisionWorkflowVersion;
export const MOBILE_VERSION = platformCapabilities.mobile.package_version;
const gateId = 'c028_interval_feasibility';
const execution = Object.freeze({ available: false, authorization: 'NOT_REQUESTED', action_endpoint: 'OBSERVATION_ONLY' });
const optionPattern = /(?:我该|应该选择|我应该|我在考虑)([^，,。；;？?\n]{1,100}?)[，,]?\s*(?:还是|或者)([^。；;？?\n]{1,100})(?:[？?。]|$)/;
const englishOptions = /\b(?:should i|i am considering)\s+([^,.!?\n]{1,100}?),?\s+or\s+([^,.!?\n]{1,100})(?:[.?]|$)/i;

const handlers = new Map([
  [gateId, scoring.feasibility],
  ['comparability', scoring.score],
  ['pareto', scoring.dominance],
  ['weight_sensitivity', scoring.sensitivity],
  ['c034_joint_robustness', scoring.sensitivity],
  ['C029', scoring.regret], ['C030', scoring.regret], ['C031', scoring.regret],
  ['voi_point', information.informationValue],
  ['timing_actions', timingActions],
  ['timing_investigation', timingInvestigation],
]);
const unsupported = '此 v0.5 方法仍为桌面候选，移动端未实现其区间或策略证书。';
export const registry = Object.freeze(modelCards.map(card => Object.freeze({ ...card,
  mobile_support: handlers.has(card.model_id) ? 'SUPPORTED_SUBSET' : 'UNSUPPORTED',
})));
const methodIdentity = ({ model_id, version }) => `${model_id}@${version}`;
const implemented = registry.filter(card => card.mobile_support === 'SUPPORTED_SUBSET');
if (platformCapabilities.exchange.decision_state.workflow_version !== HUB_VERSION ||
    implemented.length !== handlers.size ||
    implemented.map(methodIdentity).join() !== platformCapabilities.shared_methods.map(methodIdentity).join()) {
  throw new Error('Cross-end capability manifest does not match the mobile workflow or method registry.');
}
const capabilityContract = Object.freeze({
  schema: platformCapabilities.schema, platform_version: platformCapabilities.platform_version,
  runtime: platformCapabilities.mobile.runtime,
});

export function start(question, { decisionId } = {}) {
  const match = typeof question === 'string' ? (optionPattern.exec(question) ?? englishOptions.exec(question)) : null;
  const suggestions = (match?.slice(1) ?? []).map(stripText).filter(Boolean).map(value => ({ field: 'options',
    value, source: '原文片段' }));
  const mode = 'GUIDED_CONFIRMATION';
  const decision_id = decisionId ?? Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('');
  const state = normalizeDecision({ decision_id, revision: 1, question, understanding_receipt: { mode, suggestions } });
  const questions = questionsFor(state);
  const intake = beginIntake(state);
  return { state, questions, intake, understanding: { mode, suggestions,
    message: '本机按原文措辞和当前证据提出澄清。请确认候选片段与结构化资料。' },
  plan: buildPlan(state, { questions, methods: [], feasibility: [], temporal_scope: {} }), execution };
}

function entry(card, status, reasons, result = null) { return { ...card, status, reasons, result }; }

function execute(card, state, feasible) {
  try {
    const method = handlers.get(card.model_id);
    const receipt = method(state, { feasible, model_id: card.model_id });
    if (receipt.model_id !== card.model_id || receipt.version !== card.version ||
        !['EXECUTED', 'INELIGIBLE', 'FAILED'].includes(receipt.status) || !Array.isArray(receipt.reasons) ||
        receipt.reasons.some(reason => typeof reason !== 'string')) throw new Error('invalid model receipt');
    if (receipt.status === 'EXECUTED') {
      if (typeof receipt.result?.summary !== 'string' || (receipt.result.leaders ?? []).some(id =>
        !feasible.some(option => option.id === id))) throw new Error('invalid model result');
      return entry(card, receipt.status, receipt.reasons, receipt.result);
    }
    return entry(card, receipt.status, receipt.reasons);
  } catch {
    return entry(card, 'FAILED', ['方法执行或输出校验失败；已隔离本次结果。']);
  }
}

function recognizeEvidence(evidence) {
  return evidence.map(row => ({ ...row, evidence_status: row.kind === 'synthetic' ? 'SYNTHETIC' :
    row.kind === 'unknown' || row.verification === 'unverified' || !stripText(row.source) || !stripText(row.scope) ? 'UNKNOWN' : 'USER_ATTESTED' }));
}

function finish(state, values) {
  const gaps = [...new Set(values.gaps)];
  const report = { ...values, gaps, priority_gap: gaps[0] ?? null,
    mobile_version: MOBILE_VERSION, hub_version: HUB_VERSION, capability_contract: capabilityContract,
    execution, evidence_retrieval: 'USER_SOURCE_REQUIRED',
    evidence: recognizeEvidence(state.evidence), scientific_effectiveness: 'UNVERIFIED',
    trace: [{ phase: 'CONFIRMATION', status: values.status === 'CLARIFY' ? 'PENDING' : 'CONFIRMED' },
      ...values.methods.map(({ model_id, version, status, reasons }) => ({ phase: 'METHOD', model_id, version, status, reasons }))] };
  return { ...report, plan: buildPlan(state, report) };
}

export async function analyze(input) {
  const state = normalizeDecision(input);
  const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(canonicalDecision(state)));
  const input_hash = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
  return analyzeNormalized(state, input_hash);
}

export function analyzeLocally(input, sha256) {
  const state = normalizeDecision(input);
  const inputHash = sha256(canonicalDecision(state));
  if (typeof inputHash !== 'string' || !/^[a-f0-9]{64}$/.test(inputHash)) throw new Error('无法核对本次分析摘要。');
  return analyzeNormalized(state, inputHash);
}

function analyzeNormalized(state, input_hash) {
  const questions = questionsFor(state);
  const base = { decision_id: state.decision_id, revision: state.revision, input_hash, questions };
  if (questions.length) {
    const methods = registry.map(card => card.mobile_support === 'UNSUPPORTED' ? entry(card, 'UNSUPPORTED', [unsupported]) :
      entry(card, 'INELIGIBLE', ['先完成问题澄清并确认输入。']));
    return finish(state, { ...base, status: 'CLARIFY', feasibility: [], methods, temporal_scope: {}, conditional_scope: false,
      advice: ['请先完成澄清。'], risks: [], gaps: questions.map(question => question.prompt) });
  }

  const gate = execute(registry[0], state, state.options);
  const feasibility = gate.result?.feasibility ?? [];
  const accept = new Set(feasibility.filter(row => row.status === 'ACCEPT').map(row => row.option_id));
  const feasible = state.options.filter(option => accept.has(option.id));
  const timed = state.timing?.confirmed;
  const temporal = new Map(timed ? feasible.map(option => [option.id, immediateAvailability(state.timing, option.id)]) : []);
  const current = timed ? feasible.filter(option => temporal.get(option.id) === 'FEASIBLE') : feasible;
  const executed = new Set(gate.status === 'EXECUTED' ? [`${gateId}@${gate.version}`] : []);
  const methods = [gate];
  for (const card of registry.slice(1)) {
    const candidates = card.candidate_scope === 'structural' ? feasible : current;
    const missing = (card.depends_on ?? []).filter(key => !executed.has(key));
    let outcome;
    if (card.mobile_support === 'UNSUPPORTED') outcome = entry(card, 'UNSUPPORTED', [unsupported]);
    else if (!feasible.length) outcome = entry(card, 'INELIGIBLE', ['当前没有已确认通过硬约束的方案。']);
    else if (!candidates.length) outcome = entry(card, 'INELIGIBLE', ['当前时点没有已确认可用的方案。']);
    else if (missing.length) outcome = entry(card, 'INELIGIBLE', missing.map(key => `前置方法尚未成功执行：${key}`));
    else outcome = execute(card, state, candidates);
    methods.push(outcome);
    if (outcome.status === 'EXECUTED') executed.add(`${card.model_id}@${card.version}`);
  }

  const advice = [], risks = [], gaps = [], leaderSets = new Set();
  const conditional_scope = feasibility.some(row => row.status === 'UNRESOLVED');
  if (conditional_scope) risks.push('可行性未决的方案暂不排名。比较仅适用于当前已通过底线的方案。');
  if ([...temporal.values()].includes('EXPIRED')) risks.push('已到期的方案从当前比较中排除，时机分析保留其机会窗口。');
  if ([...temporal.values()].includes('UNKNOWN')) risks.push('时间可用性待核实的方案暂不进入当前比较。');
  if (state.scenarios.length) risks.push('结论随所列情景与效用尺度变化。');
  if (state.timing?.investigation && methods.some(x => x.model_id === 'voi_point' && x.status === 'EXECUTED')) {
    risks.push('点值信息比较假设信号及时到达；有调查时长时同时查看行动时机。');
  }
  const constraintLabels = new Map(state.constraints.map(x => [x.id, x.label]));
  for (const row of feasibility) for (const check of row.checks) {
    if (['UNKNOWN', 'POSSIBLE'].includes(check.status)) gaps.push(`${row.label} · ${constraintLabels.get(check.constraint_id)}：${check.reason}`);
  }
  const labels = new Map(feasible.map(x => [x.id, x.label]));
  for (const method of methods) {
    if (method.status !== 'EXECUTED') {
      if (method.status !== 'UNSUPPORTED') gaps.push(...method.reasons);
      continue;
    }
    gaps.push(...(method.result.gaps ?? []));
    if (method.result.leaders?.length) {
      const names = method.result.leaders.map(id => labels.get(id));
      leaderSets.add([...method.result.leaders].sort().join(','));
      advice.push(`${method.title}的条件性结果：${names.join('、')}。${method.result.summary}`);
    }
  }
  if (leaderSets.size > 1) risks.push('适用方法给出不同的优选集合。请检查各方法的假设与取舍。');
  if (!advice.length) advice.push(!feasible.length ? '请核实底线及其来源。' : !current.length ? '请核对期限或补充替代方案。' :
    '请参照各方法的条件性比较与待补信息。');
  const status = methods.some(method => ![gateId, 'comparability'].includes(method.model_id) && method.status === 'EXECUTED') ? 'ANALYZED' : 'UNRESOLVED';
  return finish(state, { ...base, status, feasibility, methods, temporal_scope: Object.fromEntries(temporal), conditional_scope, advice, risks, gaps });
}

// CG06 historical display only. Never import a trial as a decision or action.
export function readJointTrial(query) {
  const invalid = Object.freeze({ status: 'UNKNOWN', authority: 'NONE', scope: 'DISPLAY_ONLY' });
  const current = query?.version === '1.4.0' && query.semantic_ir?.version === 'cg07/1';
  const previous = query?.version === '1.3.0' && query.semantic_ir?.version === 'cg06/1';
  if ((!current && !previous) || query.scope !== 'HYPOTHETICAL'
    || query.authority !== 'NONE' || query.status !== 'INVARIANT'
    || query.semantic_ir.qualification !== 'trial'
    || ![query.totals, query.limits, query.deficit].every(pair => Array.isArray(pair)
      && pair.length === 2 && [0, 1].every(i => Number.isSafeInteger(pair[i]) && pair[i] >= 0))) return invalid;
  const shortage = query.totals.map((value, i) => Math.max(0, value - query.limits[i]));
  const status = shortage.some(Boolean) ? 'FAIL' : 'PASS';
  if (query.outcomes?.['@joint'] !== status || shortage.some((value, i) => value !== query.deficit[i])) return invalid;
  if (current) {
    const frame = query.semantic_ir.frame;
    const scale = frame?.money_scale ?? 1;
    if (!frame || frame.issue !== '' || query.semantic_ir.authority !== 'NONE'
        || !['USD','EUR','CNY','GBP','JPY','HKD','CAD','TWD','KRW','AUD'].includes(frame.currency)
        || ![1,100].includes(scale) || !Array.isArray(frame.limits) || frame.limits.length !== 2
        || frame.limits[0] !== query.limits[0] || frame.limits[1] !== query.limits[1]) return invalid;
    const costs = Object.values(frame.costs ?? {});
    if (!costs.length || costs.length > 10 || !costs.every(pair => Array.isArray(pair) && pair.length === 2
        && [0,1].every(i => Number.isSafeInteger(pair[i]) && pair[i] >= 0))
        || ![0,1].every(i => costs.reduce((sum,pair) => sum + pair[i], 0) === query.totals[i])) return invalid;
    return Object.freeze({ ...invalid, status, currency: frame.currency, scale, money: query.totals[0],
      moneyShort: shortage[0], minutes: query.totals[1], minutesShort: shortage[1] });
  }
  return Object.freeze({ ...invalid, status, yuan: query.totals[0], minutes: query.totals[1],
    yuanShort: shortage[0], minutesShort: shortage[1] });
}

// Read-only projection. Recompute every period before showing any conclusion.
export function readHorizon(query) {
  const invalid = { authority: 'NONE', status: 'UNKNOWN', scope: 'DISPLAY_ONLY' };
  const ir = query?.semantic_ir;
  const rows = ir?.ledger?.rows;
  if (query?.version !== '1.4.0' || ir?.version !== 'cg08/1' || query.authority !== 'NONE'
      || ir.authority !== 'NONE' || ir.ledger?.authority !== 'NONE' || query.scope !== 'HYPOTHETICAL'
      || query.status !== 'INVARIANT' || !['CNY','USD','EUR'].includes(ir.currency)
      || !Array.isArray(rows) || rows.length < 2 || rows.length > 6 || !Array.isArray(ir.jobs)
      || ir.jobs.length > 12 || !ir.plan?.carry || ir.plan.authority !== 'NONE'
      || ir.plan.scope?.[2] !== ir.currency || ir.plan.scope[1] !== ir.account) return invalid;
  const amount = n => Number.isSafeInteger(n) && n >= 0 && n <= 1e12;
  if (!ir.jobs.every(j => j && amount(j.first) && j.first < rows.length && j.first === j.last
    && amount(j.price) && amount(j.minutes))) return invalid;
  let status = 'PASS';
  for (const [i,r] of rows.entries()) {
    if (!r || r.period !== i || (i === 0 ? !amount(r.opening) : r.opening !== rows[i-1].closing)
        || ![r.early,r.late,r.reserve,r.minimum,r.due,r.available,r.excluded].every(amount)) return invalid;
    const jobs = ir.jobs.filter(j => j.first === i);
    const low = r.opening + r.early - r.due - r.spend;
    if (r.spend !== jobs.reduce((s,j) => s+j.price,0) || r.minutes !== jobs.reduce((s,j) => s+j.minutes,0)
        || r.closing !== low+r.late || r.gap !== Math.max(0,r.reserve+r.minimum-low)
        || r.overtime !== Math.max(0,r.minutes-r.available)) return invalid;
    if (r.gap || r.overtime) status = 'FAIL';
  }
  if (status !== query.outcomes?.['@joint'] || ir.ledger.feasible !== (status === 'PASS')
      || ir.ledger.closing !== rows.at(-1).closing || ir.ledger.gap !== Math.max(...rows.map(r => r.gap))) return invalid;
  return { ...invalid, status, currency: ir.currency, closing: ir.ledger.closing, gap: ir.ledger.gap };
}

// Check fixed-period trial results from the host. No payment or storage capability.
export function readPortfolio(query) {
  const unknown = { authority: 'NONE', status: 'UNKNOWN', scope: 'DISPLAY_ONLY' };
  const ir = query?.semantic_ir;
  const amount = x => Number.isSafeInteger(x) && x >= 0 && x <= 1e12;
  if (query?.version !== '1.4.0' || query.authority !== 'NONE' || query.scope !== 'HYPOTHETICAL'
      || query.status !== 'INVARIANT' || ir?.version !== 'cg09/1' || ir.authority !== 'NONE'
      || ir.truncated !== false || ir.lexical_complete !== true || ir.qualification !== 'unconfirmed'
      || !Array.isArray(ir.calendar) || !ir.calendar.length || ir.calendar.length > 6
      || !ir.calendar.every(amount) || !Array.isArray(ir.moves) || ir.moves.length > 80
      || !Array.isArray(ir.assignments) || !Array.isArray(ir.results)
      || !ir.assignments.length || ir.assignments.length > 128
      || ir.assignments.length !== ir.candidate_count || ir.results.length !== ir.candidate_count
      || !ir.accounts || Array.isArray(ir.accounts)) return unknown;
  const accounts = Object.entries(ir.accounts);
  if (accounts.length < 2 || accounts.length > 12) return unknown;
  const n = ir.calendar.length;
  const flows = new Map();
  for (const [name, a] of accounts) {
    if (!name || a?.owner !== 'self' || !/^[A-Z]{3}$/.test(a.currency) || !amount(a.opening)
        || !Array.isArray(a.periods) || a.periods.length !== n
        || !a.periods.every(w => w && [w.early,w.late,w.expected,w.reserve,w.floor,w.due].every(amount))) return unknown;
    flows.set(name, Array(n).fill(0));
  }
  for (const move of ir.moves) {
    if (!Array.isArray(move) || move.length !== 4) return unknown;
    const [a,b,t,value] = move;
    if (!flows.has(a) || !flows.has(b) || a === b || !amount(t) || t >= n || !amount(value)
        || ir.accounts[a].currency !== ir.accounts[b].currency) return unknown;
    flows.get(a)[t] -= value;
    flows.get(b)[t] += value;
  }
  for (const [i,items] of ir.assignments.entries()) {
    if (!Array.isArray(items) || items.length > 20) return unknown;
    const costs = new Map([...flows].map(([key, row]) => [key, row.slice()]));
    const left = ir.calendar.slice();
    const done = new Map();
    let ok = true;
    for (const item of items) {
      const j = item?.job;
      if (!j || !costs.has(item.account) || !j.name || done.has(j.name) || j.mandatory !== true
          || j.first !== j.last || !amount(j.first) || j.first >= n || j.split_unit !== null
          || j.pay_by !== null || !amount(j.minutes) || !amount(j.price)
          || !Array.isArray(j.needs) || !j.needs.every(k => done.has(k))) return unknown;
      if (j.needs.some(k => done.get(k) >= j.first)) ok = false;
      done.set(j.name,j.first);
      left[j.first] -= j.minutes;
      costs.get(item.account)[j.first] -= j.price;
    }
    for (const [name,a] of accounts) {
      let cash = a.opening;
      for (const [t,w] of a.periods.entries()) {
        cash += w.early + costs.get(name)[t] - w.due;
        if (cash < w.floor + w.reserve) ok = false;
        cash += w.late;
      }
    }
    const status = ok && left.every(x => x >= 0) ? 'PASS' : 'FAIL';
    const r = ir.results[i];
    if (r?.authority !== 'NONE' || r.complete !== true || status !== r.outcome
        || query.outcomes?.['@joint'] !== status) return unknown;
  }
  return {...unknown, status:query.outcomes['@joint']};
}

// Current, resolved trial heads only. The host owns replay, consent and expiry.
export function resourceGaps(snapshot) {
  const unknown = { authority: 'NONE', status: 'UNKNOWN' };
  const rows = snapshot?.events;
  const tick = n => Number.isSafeInteger(n) && n >= 0;
  const label = s => typeof s === 'string' && s.length > 0 && s.length <= 256;
  if (snapshot?.schema !== 'cg10/events/1' || snapshot.authority !== 'NONE'
      || !tick(snapshot.generation) || !Array.isArray(rows) || !rows.length || rows.length > 256) return unknown;
  const ids = new Set(), entities = new Set(), caps = new Map(), used = new Map();
  for (const e of rows) {
    if (e?.branch !== 'trial' || e.generation !== snapshot.generation || !label(e.source)
        || !label(e.uid) || ids.has(e.uid) || !label(e.entity) || entities.has(e.entity)
        || ![e.occurred,e.valid,e.known,e.recorded].every(tick)
        || !tick(e.version) || !e.version || e.replaces !== null
        || !['capacity','plan'].includes(e.kind) || !Array.isArray(e.dependencies)
        || e.dependencies.length || !Array.isArray(e.quantities)
        || !e.quantities.length || e.quantities.length > 128) return unknown;
    ids.add(e.uid);
    entities.add(e.entity);
    const seen = new Set();
    for (const pair of e.quantities) {
      if (!Array.isArray(pair) || pair.length !== 2) return unknown;
      const [key, n] = pair;
      if (!label(key) || !tick(n) || seen.has(key)) return unknown;
      seen.add(key);
      if (e.kind === 'capacity') {
        if (caps.has(key)) return unknown;
        caps.set(key, n);
      } else {
        const total = (used.get(key) ?? 0) + n;
        if (!tick(total)) return unknown;
        used.set(key, total);
      }
    }
  }
  if (!used.size || [...used.keys()].some(k => !caps.has(k))) return unknown;
  const plans = Object.fromEntries(rows.filter(e => e.kind === 'plan').map(e =>
    [e.uid, Object.fromEntries(e.quantities.map(([k]) => [k, used.get(k) - caps.get(k)]))]));
  return { authority: 'NONE', status: 'COMPUTED', plans };
}
