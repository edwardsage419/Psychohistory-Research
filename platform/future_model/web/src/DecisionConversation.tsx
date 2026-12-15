import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { DecisionEditor } from './DecisionEditor';
import { DecisionConditionalCancellation } from './DecisionConditionalCancellation';
import { DecisionPublicFacts } from './DecisionPublicFacts';
import { DecisionRouteMeasurements } from './DecisionRouteMeasurements';
import { DecisionResources } from './DecisionResources';
import { DecisionHistory } from './DecisionHistory';
import { DecisionResults, IntervalChart, type ResultScope } from './DecisionResults';
import { structuredIssue } from './DecisionWorkbench';
import type { Claim, ConversationStatus, ConversationView, DatedCancellationResult } from './decisionConversationTypes';
import type { Api, DecisionState, PersonalApiVersion, PreferenceVersion } from './decisionTypes';
import { acceptConversationView, mutationIdentity, partialObservations, type ConversationApiVersion, type ConversationHandle } from './conversationProtocol';
import './conversation.css';

const noFilter: ResultScope = { options: 'all', methods: 'all' };
const endpoint = (name: string) => `decisions/${name}`;
const evidenceLabels: Record<string, string> = { PROVISIONAL: '待核对', USER_CONFIRMED: '由你核对', EXTERNALLY_VERIFIED: '已由外部来源核实', DISMISSED: '已略过', OBSOLETE: '待核对内容已更新', SUPERSEDED: '已被替换', WITHDRAWN: '已停止使用', CONFLICT: '来源有冲突', INCOMPARABLE: '口径不可比较', UNKNOWN: '仍未知' };
const feasibilityLabels: Record<string, string> = { ACCEPT: '通过底线', REJECT: '未通过底线', UNRESOLVED: '底线待核实' };
const conditionLabels: Record<string, string> = {
  PASS: '已核对的数值满足条件要求', FAIL: '已核对的数值违反条件要求',
  INACTIVE: '触发条件不成立', POSSIBLE: '在部分已给范围内成立', UNKNOWN: '仍需依据',
};
const sharedTimeLabels: Record<string, string> = {
  FITS_TIME_BUDGET: '合计时间在上限内', FEASIBLE: '当前时段能安排',
  INFEASIBLE: '合计时间冲突', POSSIBLE: '部分情况下可行', UNKNOWN: '安排待核对',
};
const displayUnits: Record<string, string> = {
  minute: '分钟', meter: '米', gram: '克', liter: '升', ratio: '比例', yuan: '元',
  'yuan/month': '元/月', 'hours/week': '小时/周', 'days/week': '天/周',
};
const commuteModes = { BICYCLE: '骑车上班', BUS: '坐公交上班', SUBWAY: '坐地铁上班', WALK: '步行上班', CAR: '开车上班' };
const operators: Record<string, string> = { '>=': '至少', '>': '超过', '<=': '至多', '<': '低于' };
const isPending = (claim: Claim) => claim.status === 'PROVISIONAL';
const isConstraint = (claim: Claim) => claim.kind.endsWith('constraint') || /_max$|_min$|move_allowed/.test(claim.field);

function readback(claim: Claim) {
  return claim.source || [claim.subject, claim.value, claim.unit].filter(Boolean).join(' ');
}

function List({ items }: { items: string[] }) {
  if (!items.length) return null;
  return <ul>{items.map((item, index) => <li key={index}>{item}</li>)}</ul>;
}

function TrackedTrial({ api, view }: { api: Api; view: ConversationView }) {
  const [text, setText] = useState('');
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState(false);
  async function preview() {
    setPending(true);
    setMessage('');
    try {
      const result = await api<{
        session_instance: string; revision: number; status: string; authority: string;
        identity?: { candidates: string[][] }; question?: string;
        analysis?: { status: string; budget_adjustment_minor?: number; currency: string; minor_unit_digits: number };
      }>(endpoint('decision_query'), { ...mutationIdentity(view, 'v9'), ...(text ? { scenario_text: text } : {}) });
      if (result.session_instance !== view.session_instance || result.revision !== view.revision
          || result.authority !== 'NONE' || result.status === 'UNKNOWN' || !result.analysis) {
        if (result.session_instance === view.session_instance && result.revision === view.revision &&
            result.authority === 'NONE' && result.identity && result.question) {
          setMessage(result.question + result.identity.candidates.map(c => c.join(' 或 ') || '未找到').join('、'));
        } else setMessage('无法确认。请核对当前到账、排程与支出币种。');
        return;
      }
      const { status, budget_adjustment_minor: gap, currency, minor_unit_digits: digits } = result.analysis;
      const finding = status === 'FEASIBLE' ? '可行' : status === 'INFEASIBLE' ? '不可行' : '待核实';
      setMessage((text ? '假设下' : '当前排程') + finding +
        (gap != null && Number.isSafeInteger(gap) ? `，缺口 ${(gap / 10 ** digits).toFixed(digits)} ${currency}` : ''));
    } catch {
      setMessage('未取得当前排程，请重新核对版本。');
    } finally {
      setPending(false);
    }
  }
  return <section aria-label="排程试算">
    <h3>核对共同预算</h3>
    <p>可先用付款名称核对任务，再输入「编号一、编号二，假设另有支出50人民币」。整份排程只扣一次。</p>
    <label>额外支出（可选）<input disabled={pending} value={text} placeholder="假设多花50人民币"
      onChange={e => { setText(e.target.value); setMessage(''); }}/></label>
    <button type="button" disabled={pending} onClick={preview}>只读复算排程</button>
    <p role="status">{message}</p>
  </section>;
}

function WhatIfResult({ result }: { result: NonNullable<ConversationView['semantic']['decision_query']> }) {
  const readback = result.readback;
  const frame = result.semantic_ir?.frame;
  const localNames: Record<string, string> = { time: '时间', money: '费用' };
  if (!readback) return null;
  const labels: Record<string, string> = { PASS: '符合底线', FAIL: '违反底线', UNKNOWN: '待核实', TIE: '相同' };
  return <section className="conversation-confirm" aria-label="试算结果">
    <h3>{readback.query}</h3>
    {result.explanations && <List items={result.explanations}/>}
    {result.totals?.map((amount, i) => {
      const limit = result.limits?.[i] ?? 0;
      const scale = i ? 1 : (frame?.money_scale ?? 1);
      const unit = i ? "分钟" : frame?.currency === "UNKNOWN" ? "同口径金额" : (frame?.currency ?? "元");
      return <p key={i}><label>{unit} <meter min={0} max={Math.max(1, amount, limit)} value={amount} high={limit} /> {amount / scale} / {limit / scale}</label></p>;
    })}
    {result.totals && <details><summary>任务依赖和目标</summary><List items={(result.derivations ?? []).flatMap(({ atom }) => atom && ["needs", "supports"].includes(atom[0]) ? [atom[1] + (atom[0] === "needs" ? " 依赖 " : " 支持 ") + atom[2]] : [])}/></details>}
    {result.scenario && <p>{result.scenario.depth ? `假设第 ${result.scenario.depth} 层 · 可回复「返回上一层」或「返回原条件」` : "已返回原条件"} · 不改变实际账本</p>}
    {result.scenario?.ancestor_joint?.length ? <p>上层合做结论（从原条件起） · {result.scenario.ancestor_joint.map(v => labels[v]).join(' → ')}</p> : null}
    {result.preferences?.map((p, i) => <p key={i}>偏好「{p.option}」只作说明，仍须满足底线。</p>)}
    {result.local && <List items={Object.entries(result.local).map(([key, value]) =>
      (localNames[key] ?? key) + ' · ' + (labels[value] ?? value))}/>}
    <p>{result.period ?? frame?.period ?? '本次试算'} · {readback.candidate_count} 种解释</p>
    {result.outcomes && <List items={Object.entries(result.outcomes).map(([key, value]) =>
      `${key === '@joint' ? '一起做' : key === '@comparison' ? '比较结果' : key} · ${labels[value] ?? value}`)}/>}
    {result.candidates?.map((candidate, index) => <List key={index} items={(candidate.checks['@joint'] ?? []).map(check => {
      const total = check.total ? [...new Set(check.total)].join(' 至 ') : '待核实';
      const gap = check.required_increase && Number(check.required_increase) > 0 ? `，上限需增加 ${check.required_increase}` : '';
      return `解释 ${index + 1} · ${check.metric}合计 ${total}${gap} ${displayUnits[check.unit] ?? check.unit}`;
    })}/>)}
    {result.schedule?.minimum_budget_minor != null && <p>最低预算 {(result.schedule.minimum_budget_minor / 100).toFixed(2)} 人民币</p>}
    {result.schedule?.reason === 'TIME_OR_DEPENDENCY' && <p>给出的时间窗、已占用时段和前置任务无法同时满足。</p>}
    <List items={result.schedule?.witness?.map(slot => `${slot.task} · 第 ${slot.first_day} 至 ${slot.last_day} 天`) ?? []}/>
    <details open={result.status === 'NEEDS_CONFIRMATION'}>
      <summary>核对本次条件</summary>
      <List items={readback.limits}/>
      <List items={readback.conditions ?? []}/>
      {readback.candidates.map((candidate, index) => <div key={index}>
        {candidate.lineage.length > 0 && <p>修改顺序 · {candidate.lineage.join('、')}</p>}
        <List items={candidate.inputs.map(({ option, metric, source, value }) => value
          ? `${option} · ${metric} · ${value.lower === value.upper ? value.lower : `${value.lower} 至 ${value.upper}`} ${displayUnits[value.unit] ?? value.unit} · ${source}`
          : source)}/>
      </div>)}
    </details>
  </section>;
}

type Confirmation = { claim_ids: string[]; option_ids: string[]; accept_context: boolean; dismiss_claim_ids: string[]; corrections: { claim_id: string; supersedes: string }[] };
function heldClaimIds(view: ConversationView) {
  const held = new Set(view.claims.flatMap(claim => {
    const scope = claim.metadata?.scope_narrowing;
    return isPending(claim) && scope?.origin_status ? [claim.id, scope.prior_claim_id] : [];
  }));
  for (const proposal of view.semantic.pending_proposal_replacements ?? []) {
    held.add(proposal.replacement_claim_id);
    held.add(proposal.prior_claim_id);
  }
  for (const revision of view.semantic.competing_revisions ?? []) {
    held.add(revision.claim_id);
    revision.possible_claim_ids.forEach(id => held.add(id));
  }
  return held;
}

function ConfirmGroup({ view, busy, onConfirm }: { view: ConversationView; busy: boolean; onConfirm: (choice: Confirmation) => void }) {
  const [checked, setChecked] = useState(false);
  const [context, setContext] = useState(false);
  const [claimChoices, setClaimChoices] = useState<Record<string, string>>({});
  const [optionChoices, setOptionChoices] = useState<Record<string, boolean>>({});
  const [superseded, setSuperseded] = useState<Record<string, string>>({});
  const scoped = heldClaimIds(view);
  const proposals = view.claims.filter(claim => isPending(claim) && !scoped.has(claim.id));
  const options = view.options.filter(option => option.status.toUpperCase() !== 'CONFIRMED');
  const replacement = (claim: Claim) => claim.metadata?.revision_binding?.prior_claim_id ?? superseded[claim.id];
  const incompleteCorrection = proposals.some(claim =>
    claim.kind === 'revision' && claim.prior_ids.length > 0
    && (claimChoices[claim.id] ?? 'confirm') === 'confirm' && !replacement(claim));
  const needsContext = !view.state.confirmed || !view.state.constraints_confirmed;
  if (!proposals.length && !options.length && !needsContext) return null;
  function send(event: FormEvent) {
    event.preventDefault();
    if (!checked || busy || incompleteCorrection) return;
    const confirmed = proposals.filter(claim => !claimChoices[claim.id] || claimChoices[claim.id] === 'confirm');
    onConfirm({
      claim_ids: confirmed.map(claim => claim.id),
      option_ids: options.filter(option => optionChoices[option.id] !== false).map(option => option.id),
      accept_context: context,
      dismiss_claim_ids: proposals.filter(claim => claimChoices[claim.id] === 'dismiss').map(claim => claim.id),
      corrections: confirmed.flatMap(claim => {
        const prior = replacement(claim);
        return prior ? [{ claim_id: claim.id, supersedes: prior }] : [];
      }),
    });
  }
  return <form onSubmit={send} className="conversation-confirm" aria-label="核对与确认">
    <h3>核对与确认</h3>
    {proposals.length > 0 && <ul className="conversation-claim-list">{proposals.map(claim => {
      const previous = claim.prior_ids;
      const value = readback(claim);
      const binding = claim.metadata?.revision_binding;
      const original = binding && view.claims.find(item => item.id === binding.prior_claim_id);
      return <li key={claim.id} data-claim-id={claim.id} data-claim-status={claim.status}>
        <div><strong>{value}</strong>
          {claim.operator && <span className="muted"> · {operators[claim.operator]} {claim.value} {claim.unit}</span>}
        </div>
        <label className="conversation-claim-choice">处理<select aria-label={`处理：${value}`} value={claimChoices[claim.id] ?? 'confirm'} disabled={busy} onChange={event => setClaimChoices({ ...claimChoices, [claim.id]: event.target.value })}>
          <option value="confirm">确认</option><option value="leave">继续核实</option><option value="dismiss">舍弃这项理解</option>
        </select></label>
        {original && <p className="muted">替换「{original.source}」为 {claim.value} {displayUnits[claim.unit] ?? claim.unit}{binding?.income_basis ? `（${binding.income_basis}）` : ''}</p>}
        {previous.length > 0 && !original && <label>用此项替换此前内容<select disabled={busy} value={superseded[claim.id] ?? ''} onChange={event => setSuperseded({ ...superseded, [claim.id]: event.target.value })}>
          <option value="">暂不替换</option>{previous.map(id => {const prior = view.claims.find(item => item.id === id);return <option key={id} value={id}>{prior ? readback(prior) : id}</option>;})}
        </select></label>}
      </li>;
    })}</ul>}
    {options.length > 0 && <fieldset className="conversation-option-confirm"><legend>本次要考虑的方案</legend>{options.map(option => <label key={option.id} className="decision-check"><input type="checkbox" checked={optionChoices[option.id] !== false} disabled={busy} onChange={event => setOptionChoices({ ...optionChoices, [option.id]: event.target.checked })}/>{option.label}</label>)}</fieldset>}
    <p className="muted">舍弃一项理解只表示那项提取有误。如果原来的底线仍然适用，请补充正确条件，或选择继续核实。只有全部底线已说明时才确认下方范围。</p>
    <label className="decision-check"><input type="checkbox" checked={context} disabled={busy} onChange={event => setContext(event.target.checked)}/>我已说明本次目的和硬约束</label>
    <label className="decision-check"><input type="checkbox" checked={checked} disabled={busy} onChange={event => setChecked(event.target.checked)}/>我已核对本组理解</label>
    <button type="submit" disabled={!checked || busy || incompleteCorrection}>确认本组理解</button>
  </form>;
}

function AnalysisPurpose({ status }: { status?: ConversationStatus | null }) {
  const purposes = status?.purpose_consent;
  return <details className="conversation-purpose"><summary>理解方式与用途</summary>
    <p>本地规则识别部分数量、条件和方案。理解有缺口时会保留未知。保存记录需要单独授权。</p>
    {purposes && <dl className="conversation-purposes">
      {Object.entries({ save: '保存记录', personalization: '自动个性化', research: '科研复用', training: '训练' }).map(([purpose, label]) => purposes[purpose] && <div key={purpose}>
        <dt>{label}</dt><dd>{purpose === 'save' ? '在记录区另行授权' : purposes[purpose].available ? (purposes[purpose].authorized ? '已授权' : '待授权') : '不可用'}</dd>
      </div>)}
    </dl>}
  </details>;
}

const historicalStatus: Record<string, string> = {
  PROVISIONAL: '待核对', CARRY_FORWARD_REQUIRED: '待确认是否继续使用',
  UNKNOWN_MISSING_EVIDENCE: '缺少同一期间的可比较证据', INACTIVE: '触发条件不成立', UNKNOWN_GRANT: '原授权已变更', UNKNOWN_ENTITY: '原方案待核对',
  PASS: '已核对数值满足当期条件', FAIL: '已核对数值违反当期条件', WITHDRAWN: '已停止使用',
};

function EvidenceAudit({ view, disabled, onChange }: {
  view: ConversationView; disabled: boolean;
  onChange?: (operation: 'carry_forward' | 'withdraw_evidence', claim: Claim) => void;
}) {
  const [pending, setPending] = useState<string | null>(null);
  if (!view.claims.length) return null;
  return <section className="card" aria-label="对话证据核对">
    <h2>对话证据核对</h2>
    <div className="table-wrap"><table className="decision-table"><thead><tr><th scope="col">原文依据</th><th scope="col">核对状态</th>{onChange && <th scope="col">复用与更正</th>}</tr></thead><tbody>
      {view.claims.map(claim => {
        const rule = view.historical_rules?.find(item => item.claim_id === claim.id);
        const withdrawable = !!claim.confirmed_at && !['WITHDRAWN', 'SUPERSEDED', 'DISMISSED'].includes(claim.status);
        return <tr key={claim.id}>
          <th scope="row">{readback(claim)}</th>
          <td>{evidenceLabels[claim.status] ?? claim.status}
            {rule && <>
              <p>{historicalStatus[rule.status] ?? rule.status}{rule.applicability === 'HISTORICAL_ONLY' && ' · 历史记录'}</p>
              <ul>{rule.keys.map((key, index) => <li key={index}>
                {view.options.find(option => option.id === key.option_id)?.label ?? '原方案'} · {key.period}预算
                {' '}{index === 0 ? '超过' : '至多'} {rule.thresholds[index]} 元
              </li>)}</ul>
            </>}
          </td>
          {onChange && <td>
            {rule?.status === 'CARRY_FORWARD_REQUIRED'
              && <button type="button" className="text-button" disabled={disabled}
                onClick={() => onChange('carry_forward', claim)}>确认保留此历史条件</button>}
            {withdrawable && (pending === claim.id ? <div className="decision-actions">
              <button type="button" className="quiet" disabled={disabled}
                onClick={() => { setPending(null); onChange('withdraw_evidence', claim); }}>确认停止使用</button>
              <button type="button" className="quiet" onClick={() => setPending(null)}>取消</button>
            </div> : <button type="button" className="text-button" disabled={disabled}
              onClick={() => setPending(claim.id)}>停止使用此依据</button>)}
          </td>}
        </tr>;
      })}
    </tbody></table></div>
  </section>;
}

function ConstraintComparison({ view }: { view: ConversationView }) {
  const { analysis, state } = view;
  if (!analysis) return null;
  // Plot only intervals that the native gate compared in this revision.
  for (const constraint of state.constraints) {
    const rows = state.options.flatMap(option => {
      const verdict = analysis.feasibility.find(item => item.option_id === option.id)
        ?.checks.find(check => check.constraint_id === constraint.id)?.status;
      const value = option.measurements[constraint.id];
      return verdict && verdict !== 'UNKNOWN' && value?.lower != null && value.upper != null
        ? [{ label: option.label, lower: value.lower, upper: value.upper }]
        : [];
    });
    if (rows.length < 2) continue;
    rows.push({ label: '底线阈值', lower: constraint.threshold, upper: constraint.threshold });
    return <IntervalChart key={constraint.id} compact names={{}} chart={{
      title: constraint.label + (constraint.horizon ? `（${constraint.horizon}）` : ''), unit: constraint.unit, rows,
    }}/>;
  }
  return null;
}

export function DecisionConversation({ version, api: appApi, startConversation, registerConversation, closeConversation }: {
  version: ConversationApiVersion; api: Api;
  startConversation: (nonce: string, body: Record<string, unknown>) => Promise<ConversationView>;
  registerConversation: (handle: ConversationHandle | null) => void; closeConversation: (obsolete?: ConversationHandle, discard?: boolean) => void;
}) {
  const controller = useRef<AbortController | null>(null);
  useLayoutEffect(() => {
    const active = new AbortController();
    controller.current = active;
    return () => active.abort();
  }, []);
  const api: Api = useCallback(<T,>(path: string, body?: unknown, target: PersonalApiVersion = version) => appApi<T>(path, body, target, controller.current?.signal), [appApi, version]);
  const [status, setStatus] = useState<ConversationStatus | null>(null);
  const [view, setView] = useState<ConversationView | null>(null);
  const liveView = useRef<ConversationView | null>(null);
  const operation = useRef<string | null>(null);
  const reuseOrigin = useRef<string | null>(null);
  const sequence = useRef(0);
  const [draft, setDraft] = useState<DecisionState | null>(null);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [invalidating, setInvalidating] = useState(false);
  const [verificationRequired, setVerificationRequired] = useState(false);
  const [error, setError] = useState('');
  const [advanced, setAdvanced] = useState(false);
  const [scope, setScope] = useState<ResultScope>(noFilter);
  const [choosing, setChoosing] = useState<string | null>(null);
  const [trigger, setTrigger] = useState('');
  const [savedRevision, setSavedRevision] = useState(0);
  const entry = useRef<HTMLTextAreaElement>(null);
  const reply = useRef<HTMLTextAreaElement>(null);
  const newDecision = useRef<HTMLButtonElement>(null);
  const evidenceFocus = useRef<'route' | 'tardiness' | 'outlet' | 'measurement' | 'reply' | null>(null);
  const firstRouteButton = useRef<HTMLButtonElement>(null);
  const firstTardinessButton = useRef<HTMLButtonElement>(null);
  const firstOutletButton = useRef<HTMLButtonElement>(null);
  const nextRecordButton = useRef<HTMLButtonElement>(null);
  const state = view?.state ?? null;
  const dirty = !!draft && draft !== state;
  const current = !invalidating && !verificationRequired;
  const analysis = current && !dirty ? view?.analysis ?? null : null;
  const partial = current && !dirty && view ? partialObservations(view) : [];
  const routes = version === 'v9' && current ? view?.semantic.pending_route_confirmations ?? [] : [];
  const measurements = version === 'v9' && current ? view?.semantic.route_measurement_targets ?? [] : [];
  const latestTurn = version === 'v9' && current ? view?.semantic.turns?.at(-1) : undefined;
  const replacement = latestTurn?.option_replacement || latestTurn?.option_replacement_review_expired
    ? undefined : latestTurn?.option_replacement_review;
  const softening = latestTurn?.softened_obligation ? undefined : latestTurn?.obligation_softening_review;
  const cancellation = latestTurn?.conditional_cancellation_review;
  const countedWindows = latestTurn?.counted_window_candidates ?? [];
  const weeklyLimit = latestTurn?.weekly_limit_disposition;
  const jointCurrency = latestTurn?.joint_currency_review;
  const scopeWithdrawal = latestTurn?.scope_deactivation_review;
  const weeklyWithdrawal = version === 'v9' && current && [...(view?.semantic.turns ?? [])].reverse()
    .map(turn => turn.weekly_limit_withdrawal_review)
    .find(item => item?.authority === 'NONE' && view?.claims.some(claim => claim.id === item.prior.claim_id
      && claim.confirmed_at && claim.status !== 'WITHDRAWN' && claim.status !== 'SUPERSEDED'));
  const tardiness = version === 'v9' && current ? view?.semantic.pending_tardiness_confirmations ?? [] : [];
  const outlets = version === 'v9' && current ? view?.semantic.pending_outlet_confirmations ?? [] : [];
  const currentSelection = current && !dirty ? view?.selected_option_id : null;
  const summary = current && (!dirty || !view?.analysis) ? view?.summary : null;
  const trial = current ? view?.semantic.decision_query : undefined;
  const trialSave = trial?.status === 'INVARIANT' || trial?.status === 'PARTIAL';
  const confirmed = !!state?.confirmed && !!state.constraints_confirmed;
  const hasView = !!view;

  useEffect(() => {
    let active = true;
    api<ConversationStatus>(endpoint('status')).then(next => { if (active) setStatus(next); }).catch(() => {});
    return () => { active = false; };
  }, [api]);

  useEffect(() => {
    if (hasView) reply.current?.focus();
    else entry.current?.focus();
  }, [hasView]);

  useLayoutEffect(() => {
    if (!busy && current && view && evidenceFocus.current) {
      const buttons = { route: firstRouteButton, tardiness: firstTardinessButton, outlet: firstOutletButton,
        measurement: nextRecordButton, reply };
      const button = buttons[evidenceFocus.current].current;
      evidenceFocus.current = null;
      (button ?? reply.current)?.focus();
    }
  }, [busy, current, view]);

  useLayoutEffect(() => {
    if (view?.temporary_analysis_withdrawn) newDecision.current?.focus();
  }, [view]);

  function reset(onlyDecisionId?: string) {
    if (onlyDecisionId && liveView.current?.state.decision_id !== onlyDecisionId
        && reuseOrigin.current !== onlyDecisionId) return;
    sequence.current += 1;
    liveView.current = null;
    evidenceFocus.current = null;
    reuseOrigin.current = null;
    closeConversation(undefined, invalidating || verificationRequired);
    setView(null);
    setDraft(null);
    setInput('');
    setBusy(null);
    operation.current = null;
    setInvalidating(false);
    setVerificationRequired(false);
    setError('');
    setAdvanced(false);
    setChoosing(null);
    setTrigger('');
    setScope(noFilter);
    setSavedRevision(0);
  }

  async function perform(name: string, body: Record<string, unknown>, whose = liveView.current, invalidates = false,
                         focusAfter?: 'route' | 'tardiness' | 'outlet' | 'measurement' | 'reply') {
    if (operation.current || (whose && (liveView.current !== whose || verificationRequired))) return false;
    const request = ++sequence.current;
    const viewLifetime = controller.current?.signal;
    const nonce = name === 'start' ? crypto.randomUUID().replaceAll('-', '') : null;
    if (nonce) registerConversation({ cancel_nonce: nonce });
    operation.current = name;
    setBusy(name);
    setError('');
    if (invalidates) setInvalidating(true);
    try {
      const next = nonce ? await startConversation(nonce, body)
        : await api<ConversationView>(endpoint(name), { ...body, ...(whose ? mutationIdentity(whose, version) : {}) });
      const matches = acceptConversationView(next, whose, nonce, version);
      if (request !== sequence.current || viewLifetime?.aborted) {
        if (nonce && matches) closeConversation(mutationIdentity(next, version));
        return false;
      }
      if (!matches) throw new Error('返回内容与当前对话不一致。');
      if (focusAfter) evidenceFocus.current = focusAfter;
      liveView.current = next;
      if (!next.resources?.reused) reuseOrigin.current = null;
      registerConversation(mutationIdentity(next, version));
      setView(next);
      setDraft(next.state);
      setInvalidating(false);
      setChoosing(null);
      if (name === 'start' || name === 'turn') {
        setInput('');
        setTrigger('');
      }
      return true;
    } catch (failure) {
      if (viewLifetime?.aborted) return false;
      if (nonce && request === sequence.current && !(failure instanceof DOMException && failure.name === 'AbortError')) closeConversation();
      if (request === sequence.current && !(failure instanceof DOMException && failure.name === 'AbortError')) {
        if (whose) setVerificationRequired(true);
        setError(failure instanceof Error ? failure.message : '操作未完成，请重试。');
      }
      return false;
    } finally {
      if (request === sequence.current && !controller.current?.signal.aborted) {
        operation.current = null;
        setBusy(null);
      }
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!input.trim() || verificationRequired) return;
    if (view) void perform('turn', { text: input }, view, true);
    else void perform('start', { question: input }, null);
  }

  function applyAdvanced() {
    if (!view || !draft || !dirty) return;
    const issue = structuredIssue(draft);
    if (issue) {
      setError(issue);
      return;
    }
    void perform('analyze', { state: draft, confirmed: true }, view, true);
  }

  async function save(epoch: string) {
    const current = liveView.current;
    if (!current || (!analysis && !trialSave) || dirty || operation.current) throw new Error('请先等待当前对话更新。');
    const request = ++sequence.current;
    operation.current = 'save';
    setBusy('save');
    try {
      await api(endpoint('save'), { ...mutationIdentity(current, version), epoch, save_confirmed: true });
    } catch (failure) {
      if (request === sequence.current && !controller.current?.signal.aborted) setVerificationRequired(true);
      throw failure;
    } finally {
      if (request === sequence.current && !controller.current?.signal.aborted) {
        operation.current = null;
        setBusy(null);
      }
    }
  }

  async function reuseResource(epoch: string, decisionId: string) {
    const active = liveView.current;
    if (!active || operation.current || !current || dirty || active.resources?.reused) {
      throw new Error('请先结束正在处理的操作，或移除本次已借用的资源。');
    }
    const grant = await api<{ reuse_epoch: string }>(endpoint('resource-grant'), {
      epoch, decision_id: decisionId, confirmed: true,
    });
    if (!await perform('reuse_resources', {
      epoch, decision_id: decisionId, reuse_epoch: grant.reuse_epoch,
    }, active, true)) throw new Error('当前会话已变更，共享资源未用于本次计算。');
    reuseOrigin.current = decisionId;
  }

  async function revokeResource(epoch: string, decisionId: string) {
    const used = reuseOrigin.current === decisionId;
    if (used) setInvalidating(true);
    try {
      await api(endpoint('resource-revoke'), { epoch, decision_id: decisionId, confirmed: true });
      if (reuseOrigin.current === decisionId) reset();
    } catch (failure) {
      if (used) setVerificationRequired(true);
      throw failure;
    } finally {
      if (used) setInvalidating(false);
    }
  }

  function applyPreference(version: PreferenceVersion) {
    setDraft(current => current && ({ ...current, preferences: { ...version.preferences, adopted_version_id: version.version_id } }));
    setAdvanced(true);
  }

  if (view?.temporary_analysis_withdrawn) return <div id="decision-conversation" className="decision-workbench decision-conversation">
    <section className="card conversation-entry" aria-labelledby="analysis-withdrawn">
      <h2 id="analysis-withdrawn">临时分析已停止</h2>
      <p>开始新决策时请重新提供需要使用的资料。</p>
      <button ref={newDecision} type="button" onClick={() => reset()}>开始新决策</button>
    </section>
  </div>;

  return <div id="decision-conversation" className="decision-workbench decision-conversation" data-workflow={version === 'v9' ? 'v09' : version === 'v8' ? 'v08' : 'v07'} data-phase={view?.phase} data-conversation-revision={view?.revision} data-local-model-status={view?.local_model_status ?? status?.local_model?.status}>
    {!view && <section className="card conversation-entry" aria-labelledby="conversation-entry-title">
      <h2 id="conversation-entry-title">你正在考虑什么？</h2>
      <p>说说你面临的选择，以及现在最难判断的地方。</p>
      <form onSubmit={submit}>
        <label>你的决策问题<textarea ref={entry} value={input} onChange={event => setInput(event.target.value)} placeholder="例如，我该继续住在现在的地方，还是搬到通勤更短的地方？" required maxLength={6000} autoComplete="off" disabled={!!busy}/></label>
        <button type="submit" disabled={!!busy || !input.trim()}>开始对话</button>
        {version === 'v9' && <p className="muted">以「试算：」开头可比较假设情景。请写明时间范围、底线、各方案的数值和想比较的问题。</p>}
        <AnalysisPurpose status={status}/>
      </form>
    </section>}
    {view && <>
      <section className="card conversation-main" aria-label="决策对话">
        <div className="conversation-thread-top"><h2>决策对话</h2><button type="button" className="text-button" disabled={!!busy} onClick={() => reset()}>开始新决策</button></div>
        {verificationRequired && <p role="status" className="decision-notice">当前结果已失效。开始新决策后可重新核对条件。</p>}
        <p className="conversation-user"><span>你</span>{view.dialogue.filter(message => message.role === 'user').at(-1)?.text ?? state?.question}</p>
        {summary && <div className="conversation-answer" aria-live="polite">
          {summary.warning && <p className="conversation-warning">{summary.warning}</p>}
          {summary.conclusion && <p className="conversation-conclusion">{summary.conclusion}</p>}
          {!!view.changes?.length && <section className="conversation-changes" aria-label="这次改动"><h3>这次改动</h3><List items={view.changes}/></section>}
          {summary.differences?.length > 0 && <div><h3>哪些地方有差别</h3><List items={summary.differences}/></div>}
          {summary.unknowns?.length > 0 && <div><h3>仍待核实</h3><List items={summary.unknowns}/></div>}
          {summary.question && <section className="conversation-followup" aria-label="待回答的问题" data-focus={summary.focus}><strong>{summary.question}</strong></section>}
        </div>}
        {current && view.semantic.decision_query && <WhatIfResult result={view.semantic.decision_query}/>}
        {version === 'v9' && current && !busy && !dirty && view.tracked_schedule?.status === 'TRACKING' &&
          <TrackedTrial api={api} view={view} key={view.session_instance + '/' + view.revision}/>}
        {partial.length > 0 && <section className="conversation-answer" aria-label="已核对的局部分析">
          <h3>已核对的局部分析</h3>
          <p>以下结果仅适用于已核对的条件。仍需补充信息才能比较完整方案。</p>
          <List items={partial}/>
        </section>}
        {replacement?.authority === 'NONE' && <section className="conversation-confirm" aria-label="核对方案替换">
          <button type="button" className="quiet" disabled={!!busy || dirty}
            onClick={() => void perform('confirm_option_replacement', {
              candidate_id: replacement.candidate_id ?? replacement.new.id, source_revision: replacement.source_revision,
              prior_option_id: replacement.prior_id, confirmed: true,
            }, view, true, 'reply')}>
            {replacement.prior_status === 'PROVISIONAL' ? '将待核对的' : '确认将'}「{replacement.old.source}」替换为「{replacement.new.source}」
          </button>
        </section>}
        {version === 'v9' && current && view.semantic.pending_proposal_replacements?.map(review => {
          const old = view.claims.find(item => item.id === review.prior_claim_id);
          const draft = view.claims.find(item => item.id === review.replacement_claim_id);
          if (!old || !draft) return null;
          const value = [draft.operator && operators[draft.operator], draft.value, displayUnits[draft.unit] ?? draft.unit]
            .filter(Boolean).join(' ');
          return <section key={draft.id} className="conversation-confirm" aria-label="核对待确认数值的更正">
            <p>原草案「{old.source}」</p>
            <p>更正「{draft.source}」</p>
            <div className="decision-actions">
              <button type="button" disabled={!!busy || dirty || !review.available}
                onClick={() => void perform('confirm', { corrections: [
                  { claim_id: draft.id, supersedes: old.id, replace_provisional: true },
                ] }, view, true, 'reply')}>确认更正为 {value}</button>
              <button type="button" className="quiet" disabled={!!busy || dirty}
                onClick={() => void perform('confirm', { dismiss_claim_ids: [draft.id] }, view, true, 'reply')}>
                保留原草案
              </button>
            </div>
          </section>;
        })}
        {version === 'v9' && current && view.semantic.competing_revisions?.map(revision => {
          const claim = view.claims.find(item => item.id === revision.claim_id);
          return claim && <section key={claim.id} className="conversation-confirm" aria-label="核对更正对象">
            <p>「{claim.source}」需要指明要替换的原数值。</p>
            <button type="button" className="quiet" disabled={!!busy || dirty}
              onClick={() => void perform('confirm', { dismiss_claim_ids: [claim.id] }, view, true, 'reply')}>
              略过这条更正
            </button>
          </section>;
        })}
        {version === 'v9' && current && view.claims.map(claim => {
          const scope = claim.metadata?.scope_narrowing;
          if (!scope?.origin_status || !['PROVISIONAL', 'USER_CONFIRMED'].includes(claim.status)) return null;
          const original = view.claims.find(item => item.id === scope.prior_claim_id);
          const newThreshold = claim.scope_rebind_claim_id
            ? view.claims.find(item => item.id === claim.scope_rebind_claim_id)
            : undefined;
          if (!original || (claim.status === 'USER_CONFIRMED' && original.status !== 'USER_CONFIRMED' && !newThreshold)) return null;
          return <section key={claim.id} className="conversation-confirm" aria-label="核对适用阶段">
            <p>{claim.source}</p>
            {claim.status === 'PROVISIONAL' ? <div className="decision-actions">
              <button type="button" disabled={!!busy || dirty || !claim.scope_confirmation_available}
                onClick={() => void perform('confirm_scope_narrowing', {
                  candidate_id: scope.candidate_id, prior_claim_id: original.id,
                  confirmed: true, confirm_prior_value: scope.origin_status === 'PROVISIONAL',
                }, view, true, 'reply')}>
                {scope.origin_status === 'PROVISIONAL' ? `确认原要求「${original.source}」及适用阶段` : '确认适用阶段'}
              </button>
              <button type="button" className="quiet" disabled={!!busy || dirty}
                onClick={() => void perform('confirm', { dismiss_claim_ids: [claim.id] }, view, true, 'reply')}>
                略过阶段更正
              </button>
            </div> : newThreshold ? <button type="button" disabled={!!busy || dirty}
              onClick={() => void perform('rebind_scope_narrowing', {
                scope_claim_id: claim.id, replacement_claim_id: newThreshold.id, confirmed: true,
              }, view, true)}>
              确认原阶段仍适用于「{newThreshold.source}」
            </button> : <div className="decision-actions">
              {[claim.value, scope.excluded].map(phase => <button key={phase} type="button"
                disabled={!!busy || dirty || !claim.scope_confirmation_available}
                onClick={() => void perform('confirm_scope_phase', {
                  scope_claim_id: claim.id, phase, confirmed: true,
                }, view, true)}>按「{phase}」计算</button>)}
            </div>}
          </section>;
        })}
        {softening?.authority === 'NONE' && <section className="conversation-confirm" aria-label="核对条件变更">
          <button type="button" className="quiet" disabled={!!busy || dirty}
            onClick={() => void perform('confirm_obligation_softening', {
              candidate_id: softening.target.id, source_revision: softening.source_revision,
              prior_obligation_id: softening.prior.id, prior_source_revision: softening.prior.revision,
              confirmed: true,
            }, view, true, 'reply')}>
            确认将「{softening.prior.source}」作为目标
          </button>
        </section>}
        {routes.length > 0 && <section className="conversation-confirm" aria-labelledby="route-confirmations">
          <h3 id="route-confirmations">核对步行上限</h3>
          <ul className="conversation-claim-list">{routes.map((item, index) => {
            const action = item.prior_source ? '替换草案，确认' : item.prior ? '确认更正' : '确认';
            const label = `${action}${item.time_scope}${item.destination}步行上限为 ${item.value} 分钟`;
            return <li key={`${item.operation}:${item.candidate_id}`}>
              <div>
                <strong>{[item.destination, item.time_scope, item.scope, `至多 ${item.value} 分钟`].filter(Boolean).join(' · ')}</strong>
                {item.prior && <small>原上限 {item.prior.value} 分钟 · {item.prior.source}</small>}
                {item.prior_source && <small>原上限草案 {item.prior_source.value} 分钟（未确认） · {item.prior_source.source}</small>}
                <small>原文 · {item.source}</small>
              </div>
              <button ref={index === 0 ? firstRouteButton : undefined} type="button" className="quiet" disabled={!!busy || dirty}
                aria-label={item.scope ? `${label}（${item.scope}）` : label}
                onClick={() => void perform(item.operation, {
                  candidate_id: item.candidate_id, confirmed: true,
                  ...(item.operation === 'confirm_route_scope_revision' ? { source_revision: item.source_revision } : {}),
                  ...(item.prior ? { prior_claim_id: item.prior.id } : {}),
                  ...(item.prior_source ? { prior_source: {
                    candidate_id: item.prior_source.candidate_id, source_revision: item.prior_source.source_revision,
                  } } : {}),
                }, view, true, 'route')}>
                {label}
              </button>
            </li>;
          })}</ul>
        </section>}
        {tardiness.length > 0 && <section className="conversation-confirm" aria-labelledby="tardiness-confirmations">
          <h3 id="tardiness-confirmations">核对通勤迟到天数</h3>
          <ul className="conversation-claim-list">{tardiness.map((item, index) => <li key={`${item.candidate_id}:${item.source_revision}`}>
            <div>
              <strong>{item.month} · {commuteModes[item.mode]} · {item.value} 天</strong>
              {item.prior && <small>原记录 {item.prior.value} 天 · {item.prior.source}</small>}
              {item.prior_source && <small>原草案 {item.prior_source.value} 天（未确认） · {item.prior_source.source}</small>}
              <small>原文 · {item.source}</small>
            </div>
            <button ref={index === 0 ? firstTardinessButton : undefined} type="button" className="quiet" disabled={!!busy || dirty}
              onClick={() => void perform('confirm_tardiness_observation', {
                candidate_id: item.candidate_id, source_revision: item.source_revision, confirmed: true,
                ...(item.prior ? { prior_claim_id: item.prior.id } : {}),
                ...(item.prior_source ? { prior_source: {
                  candidate_id: item.prior_source.candidate_id, source_revision: item.prior_source.source_revision,
                } } : {}),
              }, view, true, 'tardiness')}>
              {item.prior ? '确认更正为' : item.prior_source ? '替换草案，只确认' : '确认记录'} {item.value} 天
            </button>
          </li>)}</ul>
        </section>}
        {outlets.length > 0 && <section className="conversation-confirm" aria-labelledby="outlet-confirmations">
          <h3 id="outlet-confirmations">核对插座数量</h3>
          <ul className="conversation-claim-list">{outlets.map((item, index) => <li key={`${item.source.candidate_id}:${item.source.source_revision}`}>
            <div>
              <strong>{item.location} · {item.availability === 'FREE' ? '空插座' : '插座总数'} · {item.source.value} 个</strong>
              <small>原草案 {item.prior_source.value} 个（未确认） · {item.prior_source.source}</small>
              <small>更正原文 · {item.source.source}</small>
            </div>
            <button ref={index === 0 ? firstOutletButton : undefined} type="button" className="quiet" disabled={!!busy || dirty}
              onClick={() => void perform('confirm_outlet_revision', {
                location: item.location, availability: item.availability, confirmed: true,
                source: { candidate_id: item.source.candidate_id, source_revision: item.source.source_revision },
                prior_source: { candidate_id: item.prior_source.candidate_id, source_revision: item.prior_source.source_revision },
              }, view, true, 'outlet')}>
              替换草案，只确认 {item.source.value} 个
            </button>
          </li>)}</ul>
        </section>}
        {view.dialogue.length > 1 && <details className="conversation-transcript"><summary>查看对话记录</summary><ol>{view.dialogue.map((message, index) => <li key={index}><strong>{message.role === 'user' ? '你' : '工作台'}</strong><p>{message.text}</p></li>)}</ol></details>}
        <form className="conversation-reply" onSubmit={submit}>
          <label>补充或修正<textarea ref={reply} value={input} onChange={event => setInput(event.target.value)} placeholder="直接说明你知道的情况，或指出需要改正的内容。" required maxLength={6000} autoComplete="off" disabled={!!busy || verificationRequired}/></label>
          {dirty && <p className="muted">若先发送对话，工作台会按新回复重新整理高级输入。</p>}
          <button type="submit" disabled={!!busy || verificationRequired || !input.trim()}>发送</button>
          <AnalysisPurpose status={status}/>
        </form>
      </section>
      {current && view.semantic.trial?.fields.length ? <section className="card" aria-label="只读试算">
        <h3>只读试算 · 未确认</h3>
        <p>{view.semantic.trial.answer === "PASS" ? "足够" : view.semantic.trial.answer === "FAIL" ? "不足" : view.semantic.trial.answer === "UNKNOWN" ? "区间跨越上限，暂无法判断" : `净支出 ${view.semantic.trial.answer} CNY`}</p>
        <ul>{view.semantic.trial.fields.map(([name,,lo,hi,unit,turn]) => <li key={name}>{name} {lo}{lo !== hi ? `–${hi}` : ""} {unit}（第 {Number(turn)+1} 轮）</li>)}</ul>
        {view.semantic.trial.proof?.gap && <p>总需求减上限 {view.semantic.trial.proof.gap.join(" 至 ")} {view.semantic.trial.proof.unit}</p>}
      </section> : null}
      {state && !view.semantic.decision_query && <section className="card conversation-context" aria-label="方案与硬约束">
        <h2>方案与硬约束</h2>
        {state.constraints.length > 0 ? <ul className="conversation-constraints">{state.constraints.map(item => <li key={item.id}><strong>{item.label}</strong><span>{operators[item.operator]} {item.threshold} {item.unit}</span></li>)}</ul> : <p className="muted">{state.constraints_confirmed ? '已确认没有硬约束。' : '硬约束清单待确认。'}</p>}
        {view.claims.filter(claim => isConstraint(claim) && isPending(claim)).map(claim => <p className="conversation-constraint-pending" key={claim.id}>待核对的底线 · {readback(claim)}</p>)}
        <div className="conversation-options">{view.options.map(option => {
          const chosen = currentSelection === option.id;
          const verdict = analysis?.feasibility.find(item => item.option_id === option.id)?.status;
          const selectable = verdict === 'ACCEPT' && (analysis?.temporal_scope?.[option.id] ?? 'FEASIBLE') === 'FEASIBLE';
          return <article key={option.id} data-option-id={option.id} data-option-status={option.status} data-feasibility={verdict} className="conversation-option">
            <h3>{option.label}</h3>
            <span className="pill">{verdict ? feasibilityLabels[verdict] ?? verdict : option.status.toUpperCase() === 'CONFIRMED' ? '已核对' : '候选待核对'}</span>
            {option.status.toUpperCase() === 'CONFIRMED' && (chosen ? <span className="conversation-chosen">你已选择</span> : <button type="button" className="quiet" disabled={!!busy || dirty || invalidating || !selectable} onClick={() => setChoosing(option.id)}>选择此方案</button>)}
            {option.status !== 'CONFIRMED' && <button type="button" className="text-button" disabled={!!busy} onClick={() => { setInput(current => current.trim() ? current : `${option.label}：`); reply.current?.focus(); }}>补充此方案</button>}
            {choosing === option.id && <div className="conversation-choice-prompt"><p>确认你的选择：{option.label}</p><div className="decision-actions">
              <button type="button" disabled={!!busy} onClick={() => void perform('select', { option_id: option.id, confirmed: true })}>确认选择</button>
              <button type="button" className="quiet" disabled={!!busy} onClick={() => setChoosing(null)}>取消选择</button>
            </div></div>}
          </article>;
        })}</div>
        {measurements.length > 0 && <DecisionRouteMeasurements key={view.revision} targets={measurements} disabled={!!busy || dirty}
          nextRecordButton={nextRecordButton} onRecord={body => void perform('record_destination_observation', body, view, true, 'measurement')}/>}
        {version === 'v9' && analysis && <ConstraintComparison view={view}/>}
        {current && !!view.semantic.pending_budget_scope_candidates?.length && <section aria-label="待核对的预算阶段">
          <h3>待核对的预算阶段</h3>
          {view.semantic.pending_budget_scope_candidates.map(candidate => <details key={candidate.id}>
            <summary><span>{candidate.source}</span> <small>原文修订 {candidate.source_revision}</small></summary>
            <button type="button" className="quiet" disabled={!!busy || dirty}
              onClick={() => void perform('dismiss_scope_narrowing', { candidate_id: candidate.id, confirmed: true }, view, true)}>
              确认略过这条阶段表述
            </button>
          </details>)}
        </section>}
        <ConfirmGroup key={`${view.session_instance ?? view.session_id}:${view.revision}`} view={view} busy={!!busy || verificationRequired} onConfirm={choice => void perform('confirm', choice, view, true)}/>
        <div className="decision-actions conversation-compute">
          {confirmed && <button type="button" disabled={!!busy || dirty || verificationRequired} onClick={() => void perform('analyze', {}, view, true)}>计算并比较</button>}
          {dirty && <button type="button" className="quiet" disabled={!!busy} onClick={() => { setDraft(state); setInvalidating(false); setError(''); }}>撤销未应用的高级编辑</button>}
        </div>
        {currentSelection && <form className="conversation-plan" onSubmit={event => { event.preventDefault(); if (trigger.trim()) void perform('plan', { option_id: currentSelection, trigger, confirmed: true }); }}>
          <h3>为这个选择写一个条件计划</h3>
          <label>触发条件<input value={trigger} onChange={event => setTrigger(event.target.value)} maxLength={400} placeholder="如果……再采取这个行动" disabled={!!busy}/></label>
          <button type="submit" disabled={!!busy || dirty || invalidating || !trigger.trim()}>确认条件计划</button>
          {view.selected_plan && <p>已确认条件计划：{view.selected_plan.trigger}</p>}
          <p className="muted">实际发生的行动可在本地记录中单独登记。</p>
        </form>}
      </section>}
      {version === 'v9' && <LearnedQuantityCandidates view={view}/>}
      {view.session_instance && cancellation?.authority === 'NONE' && !dirty && <DecisionConditionalCancellation
        key={`${view.session_instance}:${view.revision}`} review={cancellation} sessionId={view.session_id}
        sessionInstance={view.session_instance} revision={view.revision} authorityGeneration={view.result.authority_generation}
        disabled={!!busy} check={body => api<DatedCancellationResult>(endpoint('evaluate_conditional_cancellation'), {
          ...mutationIdentity(view, version), ...body,
        })}/>}
      {countedWindows.length > 0 && <section className="conversation-details" aria-label="语句中的时间范围">
        <h3>语句中的时间范围</h3>
        <ul>{countedWindows.map(item => <li key={item.anchor.id}>
          <strong>{item.anchor.source}</strong>
          <p>{item.reading === 'REJECTED_BOUND' ? '这项上限已被否定。' : '起止日期待核对。'}</p>
        </li>)}</ul>
      </section>}
      {weeklyLimit?.authority === 'NONE' && <section className="conversation-details" aria-label="每周工时草案">
        <p>{weeklyLimit.kind === 'EXAMPLE'
          ? `已把前一轮的「${weeklyLimit.prior.source}」作为例子。`
          : `已略过你否定的「${weeklyLimit.prior.source}」。`}</p>
      </section>}
      {weeklyWithdrawal && <section className="conversation-details" aria-label="核对已确认的每周工时">
        <p>请核对是否停止使用先前确认的每周工时限制。</p>
        <button type="button" className="quiet" disabled={!!busy || dirty}
          onClick={() => void perform('withdraw_evidence', { claim_ids: [weeklyWithdrawal.prior.claim_id], confirmed: true }, view, true, 'reply')}>
          确认停止使用「{weeklyWithdrawal.prior.source}」
        </button>
      </section>}
      {scopeWithdrawal && view.claims.some(claim => claim.id === scopeWithdrawal.prior.id
        && claim.confirmed_at && !['WITHDRAWN', 'SUPERSEDED'].includes(claim.status)) &&
        <section className="conversation-details" aria-label="核对阶段范围撤回">
          <button type="button" className="quiet" disabled={!!busy || dirty}
            onClick={() => void perform('withdraw_evidence', { claim_ids: [scopeWithdrawal.prior.id], confirmed: true }, view, true, 'reply')}>
            停止使用阶段范围「{scopeWithdrawal.prior.source}」
          </button>
        </section>}
      {jointCurrency?.authority === 'NONE' && !latestTurn?.joint_currency_confirmation
        && <section className="conversation-details" aria-label="合计上限的币种补充">
        <p>「{jointCurrency.currency_anchor.source}」对应原上限「{jointCurrency.prior.anchor.source}」。币种仍待核对。</p>
        <button type="button" className="quiet" disabled={!!busy || dirty}
          onClick={() => void perform('confirm_joint_currency', {
            candidate_id: jointCurrency.currency_anchor.id, source_revision: jointCurrency.source_revision,
            prior_obligation_id: jointCurrency.prior.id, prior_source_revision: jointCurrency.prior.revision,
            confirmed: true,
          }, view, true, 'reply')}>
          确认合计上限以人民币计
        </button>
      </section>}
      {current && !!view.semantic.condition_evaluations?.length && <details className="conversation-details">
        <summary>条件求值</summary>
        <ul>{view.semantic.condition_evaluations.map(item => <li key={`${item.source_revision}:${item.guard_id}:${item.target_id}`}>
          <strong>{item.guard_source} → {item.target_source}</strong>
          <p>{conditionLabels[item.status] ?? item.status}</p>
        </li>)}</ul>
      </details>}
      {current && !!view.semantic.shared_time?.results.length && <section className="conversation-details">
        <h3>共同时间</h3>
        <ul>{view.semantic.shared_time.results.map(item => <li key={JSON.stringify([item.window, item.plans])}>
          <strong>{item.plans.join('、')} · {item.window === 'week' ? '每周' : item.window ?? '周期待核对'}</strong>
          <p>{sharedTimeLabels[item.status] ?? item.status}
            {item.margin_minutes && ` · 余量 ${item.margin_minutes[0] === item.margin_minutes[1] ? item.margin_minutes[0] : item.margin_minutes.join(' 至 ')} 分钟`}
          </p>
        </li>)}</ul>
      </section>}
      {!view.semantic.decision_query && <details className="conversation-details">
        <summary>共同资源与进度</summary>
        <DecisionResources key={view.result.receipt_sha256} view={view} busy={!!busy || !current} releaseApi={version === 'v9' ? api : undefined} showResults={current}
          onApply={resources => { void perform('update_resources', { resources, confirmed: true }, view, true); }}/>
      </details>}
      {view.knowledge && (view.knowledge.search.hits.length > 0 || view.knowledge.methods.length > 0) && <details className="conversation-details">
        <summary>本地知识与待补资料</summary>
        <p>这些是本地研究参考。决定是否适用前仍需核对来源、适用条件和个人事实。</p>
        {view.knowledge.methods.map(method => <div key={method.method}>
          <h3>{method.title ?? method.method}</h3>
          {method.discovery && <p><q>{method.discovery.goal.source}</q></p>}
          {method.source_status === 'REVIEW_REQUIRED' && <p>需要复审研究来源。</p>}
          <List items={method.requirements?.map(item => item.description) ?? []}/>
          {!!method.reference_cards?.length && <details>
            <summary>相关研究资料</summary>
            <ul>{method.reference_cards.map(card => <li key={card.path}>
              <strong>{card.title}</strong><div><code>{card.path} · {card.version.slice(0, 12)}</code></div>
              {card.applicability_boundary && <p>{card.applicability_boundary}</p>}
            </li>)}</ul>
          </details>}
        </div>)}
        <ul>{view.knowledge.search.hits.map(({ card, snippet }) => <li key={card.path}>
          <strong>{card.title}</strong><p>{snippet}</p><code>{card.path} · {card.version.slice(0, 12)}</code>
          {card.applicability_boundary && <p>{card.applicability_boundary}</p>}
        </li>)}</ul>
      </details>}
      {draft && !view.semantic.decision_query && <details className="conversation-details" open={advanced} onToggle={event => setAdvanced(event.currentTarget.open)}>
        <summary>高级输入与审计</summary>
        <p className="conversation-advanced-note">请在对话中修正已核对的方案与数值。选择「应用高级输入并比较」将确认此处填写的数据、来源、情景和比较条件。</p>
        <EvidenceAudit key={view.revision} view={view} disabled={!!busy || verificationRequired}
          onChange={version === 'v9' ? (operation, claim) =>
            void perform(operation, { claim_ids: [claim.id], confirmed: true }, view, true) : undefined}/>
        <DecisionEditor key={view.session_id} state={draft} understanding={null} questions={analysis?.questions ?? []} plan={analysis?.plan} guided update={patch => setDraft(current => current && ({ ...current, ...patch }))} confirm={applyAdvanced} advancedApply={{ label: '应用高级输入并比较', disabled: !!busy || !dirty || verificationRequired }}/>
        {analysis && <DecisionResults analysis={analysis} state={state ?? draft} guided preview={false} scope={scope} onScope={setScope}/>}
        {dirty && <p className="decision-notice">应用高级输入后会显示新的比较。</p>}
      </details>}
    </>}
    {busy && <p role="status" className="decision-notice">{busy === 'analyze' ? '正在计算当前输入…' : busy === 'save' ? '正在保存已确认的修订…' : '正在更新对话…'}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {version === 'v9' && <DecisionPublicFacts api={api}/>}
    <details className="conversation-details conversation-records">
      <summary>本地记录与隐私</summary>
      <DecisionHistory api={api} version="v5" state={state} analysis={busy || view?.resources?.reused ? null : analysis}
        savedRevision={savedRevision} onSave={saved => setSavedRevision(trialSave ? view?.revision ?? 0 : saved.revision)} onClear={reset}
        onApplyPreference={applyPreference} saveConfirmed={{ revision: view?.revision ?? 0, save,
          audit: trialSave && !busy ? trial?.binding_sha256 : undefined }}
        sharedResource={version === 'v9' ? {
          canUse: !!view && !trial && !dirty && !busy && current && !view.resources?.reused,
          use: reuseResource, revoke: revokeResource,
        } : undefined}/>
    </details>
    <p className="conversation-footer">离开工作台会清除未保存的对话。共享设备请结束本地会话。 <a href="?workflow=v05">v0.5 工作台</a> <a href="?workflow=v04">v0.4 工作台</a></p>
  </div>;
}


const quantityRelationLabels: Record<string, string> = {
  none: '待核对的陈述',
  measurement: '数值陈述',
  upper_inclusive: '上限，含边界',
  upper_strict: '上限，不含边界',
  lower_inclusive: '下限，含边界',
  lower_strict: '下限，不含边界',
  preference: '偏好',
  revision: '数值修订',
};

function LearnedQuantityCandidates({ view }: { view: ConversationView }) {
  const latest = view.semantic.turns?.at(-1)?.alternative_parses?.find(
    parser => ['sequence_zh@0.15.0', 'structured_zh@0.14.0', 'learned_quantity_zh@0.13.0'].includes(parser.key),
  );
  if (!latest?.candidates.length) return null;
  const scopeLabels: Record<string, string> = {
    conditional: '有条件', reported: '转述', estimated: '估计', hypothetical: '假设',
    question: '疑问', unknown: '未知', guard: '条件', speaker: '转述人', time: '时间',
    uncertainty: '不确定', hypothesis: '假设',
  };
  return <details className="conversation-details">
    <summary>实验性数量解读</summary>
    <ul>{latest.candidates.map(candidate => <li key={candidate.span.start}>
      <strong>{quantityRelationLabels[candidate.kind] ?? candidate.kind}</strong> · {candidate.source}
      {candidate.reading && scopeLabels[candidate.reading] && <> · {scopeLabels[candidate.reading]}</>}
      {candidate.scopes?.length
        ? candidate.scopes.map(scope => <span key={scope.kind}> · {scopeLabels[scope.kind]}「{scope.source}」</span>)
        : candidate.parts?.guard && <> · {candidate.parts.guard.source}</>}
    </li>)}</ul>
  </details>;
}
