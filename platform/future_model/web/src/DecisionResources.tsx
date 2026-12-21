import { useState } from 'react';
import type { FormEvent } from 'react';
import { mutationIdentity, type SessionRevision } from './conversationProtocol';
import type { Api } from './decisionTypes';
import type { ConversationView } from './decisionConversationTypes';

const feasibility: Record<string, string> = {
  FEASIBLE: '符合已核对的资源条件',
  INFEASIBLE: '资源不足',
  UNKNOWN: '资源条件待核实',
};

const balanceSource = '使用者核对当日可用余额';
function validAmount(value: string, signed = false) {
  const amount = /^(-?)([0-9]{1,13})(?:\.([0-9]{1,8}))?$/.exec(value.trim());
  if (!amount || (!signed && amount[1])) return false;
  const whole = BigInt(amount[2]);
  return whole < 1_000_000_000_000n || (whole === 1_000_000_000_000n && !/[1-9]/.test(amount[3] ?? ''));
}

type CashInput = { currency: string; opening_balance: string; source?: string; events?: unknown[] };
type ResourceDraft = {
  as_of: string; cash?: CashInput | null; reserve?: string | null;
  options?: { option_id: string; future_cost?: string | null; tasks?: unknown }[];
};

function CashBudget({ state, view, today, busy, onApply }: {
  state: ResourceDraft; view: ConversationView; today: string; busy: boolean;
  onApply: (resources: unknown) => void;
}) {
  const [balance, setBalance] = useState(state.cash?.opening_balance ?? '');
  const [reserve, setReserve] = useState(state.reserve ?? '');
  const [currency, setCurrency] = useState(state.cash?.currency ?? 'CNY');
  const [costs, setCosts] = useState<Record<string, string>>(() =>
    Object.fromEntries((state.options ?? []).map(item => [item.option_id, item.future_cost ?? ''])));
  const [confirmed, setConfirmed] = useState(false);
  const reused = view.resources?.reused === true;
  const valid = (reused || (validAmount(balance, true) && validAmount(reserve)))
    && Object.values(costs).every(cost => !cost.trim() || validAmount(cost));
  const canSubmit = confirmed && valid;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSubmit || busy) return;
    onApply({
      ...state,
      ...(!reused && {
        as_of: today,
        cash: { currency, opening_balance: balance.trim(), balance_includes_through: today, source: balanceSource },
        reserve: reserve.trim(),
      }),
      options: view.options.map(option => ({
        ...state.options?.find(item => item.option_id === option.id),
        option_id: option.id, future_cost: costs[option.id]?.trim() || null,
      })),
    });
  }

  return <form className="conversation-confirm" onSubmit={submit} aria-label="现金预算">
    <h3>现金预算</h3>
    <p>{reused ? `借用余额与预留按原记录的 ${state.as_of} 核对。本次可补充各方案尚需支付的费用。`
      : `余额截至 ${today}（UTC）。已付款项计入当前余额。下方只填未来还需支付的费用。`}</p>
    <fieldset className="decision-event-fields" disabled={busy} onChange={() => setConfirmed(false)}>
      {!reused && <div className="decision-grid">
        <label>币种代码<input value={currency} onChange={event => setCurrency(event.target.value.toUpperCase())} pattern="[A-Z]{3}" required maxLength={3}/></label>
        <label>当前可用余额<input value={balance} onChange={event => setBalance(event.target.value)} inputMode="decimal" maxLength={23} required/></label>
        <label>最低预留余额<input value={reserve} onChange={event => setReserve(event.target.value)} inputMode="decimal" maxLength={23} required/></label>
      </div>}
      <div className="decision-grid">{view.options.map(option => <label key={option.id}>
        {option.label} · 尚需支付
        <input value={costs[option.id] ?? ''} onChange={event => setCosts({ ...costs, [option.id]: event.target.value })}
          inputMode="decimal" maxLength={23} placeholder="未知可留空"/>
      </label>)}</div>
    </fieldset>
    <label className="decision-check"><input type="checkbox" checked={confirmed} disabled={busy}
      onChange={event => setConfirmed(event.target.checked)}/>
      {reused ? '我已核对各方案剩余费用' : '我已核对余额、预留及各方案剩余费用'}</label>
    {confirmed && !valid && <p role="alert">请填写有效金额。预留和剩余费用须为非负数，金额最多 8 位小数。</p>}
    <button type="submit" disabled={busy || !canSubmit}>计算现金余量</button>
  </form>;
}

type JointResult = SessionRevision & {
  authority: string; authority_generation: number; dependency_sha256: string;
  analysis: { status: string; cash?: { margin?: string; future_cost?: string; currency?: string }; time?: { status: string } };
};

function JointBudget({ view, state, today, busy, api }: {
  view: ConversationView; state: ResourceDraft; today: string; busy: boolean; api: Api;
}) {
  const eligible = view.options.filter(option => option.status === 'CONFIRMED'
    && state.options?.some(input => input.option_id === option.id && input.future_cost != null));
  const [selected, setSelected] = useState<string[]>([]);
  const [confirmed, setConfirmed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [value, setValue] = useState<JointResult['analysis'] | null>(null);
  const [error, setError] = useState('');
  if (eligible.length < 2) return null;

  async function compare(event: FormEvent) {
    event.preventDefault();
    if (busy || loading || !confirmed || selected.length < 2) return;
    setLoading(true);
    setError('');
    setValue(null);
    try {
      const identity = mutationIdentity(view, 'v9');
      const result = await api<JointResult>('decisions/joint_resources', {
        ...identity, request: {
          option_ids: selected, confirmed: true,
          cash_allocations: Object.fromEntries(selected.map((id, index) => [id, [{
            id: `separate-payment-${index + 1}`,
            amount: state.options?.find(item => item.option_id === id)?.future_cost,
            due: today,
          }]])),
        },
      }, 'v9');
      if (result.authority !== 'NONE' || result.session_id !== identity.session_id
          || result.session_instance !== identity.session_instance || result.revision !== identity.revision
          || result.authority_generation !== view.result.authority_generation
          || !/^[a-f0-9]{64}$/.test(result.dependency_sha256)) throw new Error('共同资源结果与会话不一致。');
      setValue(result.analysis);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : '无法计算共同资源。');
    } finally {
      setLoading(false);
    }
  }

  return <details>
    <summary>核算同时进行的计划</summary>
    <form className="conversation-confirm" onSubmit={compare}>
      <fieldset disabled={busy || loading}>
        <legend>选出能同时进行的计划</legend>
        {eligible.map(option => <label className="decision-check" key={option.id}><input type="checkbox"
          checked={selected.includes(option.id)} onChange={event => {
            setSelected(event.target.checked ? [...selected, option.id] : selected.filter(id => id !== option.id));
            setConfirmed(false);
            setValue(null);
          }}/>{option.label}</label>)}
        <label className="decision-check"><input type="checkbox" checked={confirmed}
          onChange={event => { setConfirmed(event.target.checked); setValue(null); }}/>
          这些计划可以同时做，各自剩余费用没有重叠，按当前余额一起核算
        </label>
        <button type="submit" disabled={!confirmed || selected.length < 2}>核算共同余量</button>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {value && !busy && <div role="status">
        <strong>{feasibility[value.status] ?? value.status}</strong>
        {value.cash?.margin != null && <p>合计待付 {value.cash.future_cost} {value.cash.currency} · 预留后余量 {value.cash.margin} {value.cash.currency}</p>}
      </div>}
    </form>
  </details>;
}

export function DecisionResources({ view, busy, onApply, releaseApi, showResults = true }: {
  view: ConversationView;
  busy: boolean;
  onApply: (resources: unknown) => void;
  releaseApi?: Api;
  showResults?: boolean;
}) {
  const snapshot = view.resources;
  const currentDay = new Date().toISOString().slice(0, 10);
  const state = (snapshot?.state ?? { as_of: currentDay,
    options: view.options.map(option => ({ option_id: option.id, future_cost: null, tasks: null })),
  }) as ResourceDraft;
  const simpleCash = releaseApi && (
    snapshot?.reused ? !!state.cash
      : !state.cash?.events?.length && (!snapshot || (state.as_of === currentDay && state.cash?.source === balanceSource))
  );
  const [draft, setDraft] = useState(() => JSON.stringify(state, null, 2));
  const [confirmed, setConfirmed] = useState(false);
  const [problem, setProblem] = useState('');

  function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const payload: unknown = JSON.parse(draft);
      if (typeof payload !== 'object' || payload === null || Array.isArray(payload)) {
        setProblem('请填写一组资源数据。');
        return;
      }
      setProblem('');
      onApply(payload);
    } catch {
      setProblem('资源数据格式有误，请核对括号、引号和分隔符。');
    }
  }

  const advanced = <form onSubmit={submit}>
    <label htmlFor="resource-state">共同资源数据</label>
    <textarea id="resource-state" rows={10} maxLength={60000} disabled={busy} value={draft}
      onChange={event => { setDraft(event.target.value); setConfirmed(false); }} />
    <ul>{view.options.map(option => <li key={option.id}>{option.label} <code>{option.id}</code></li>)}</ul>
    <label className="decision-check"><input type="checkbox" disabled={busy} checked={confirmed}
      onChange={event => setConfirmed(event.target.checked)}/>我已核对资源、日期和来源</label>
    <button type="submit" disabled={busy || !confirmed}>应用资源并重新计算</button>
    {snapshot && <button type="button" className="quiet" disabled={busy || !confirmed}
      onClick={() => onApply(null)}>移除此会话中的资源输入</button>}
    {problem && <p role="alert">{problem}</p>}
  </form>;

  return <div className="card">
    <p>现金按核对日的实际余额计算，预测收入和预计退款另外列出。工时按任务剩余量、日期和期限计算。</p>
    {snapshot?.reused && <p>本次正在借用已授权资源。可以在下方补充各方案的费用和任务。保存本次决策前，请移除借用内容并核对本次资料。</p>}
    {snapshot && showResults && <div>
      {snapshot.result.cash.balance && <p>可用余额 {snapshot.result.cash.balance} {snapshot.result.cash.currency}</p>}
      {snapshot.result.cash.status === 'UNKNOWN' && <p>实际余额待核实。</p>}
      <ul>{view.options.map(option => {
        const item = snapshot.result.options[option.id];
        return <li key={option.id}>
          <strong>{option.label}</strong> · {feasibility[item?.status ?? 'UNKNOWN']}
          {item?.cash.margin && <> · 扣除未来费用和预留后的余额 {item.cash.margin} {snapshot.result.cash.currency}</>}
          {item?.time.reason === 'TASK_DIVISIBILITY_UNSUPPORTED' && <> · 连续工作时段待核实</>}
        </li>;
      })}</ul>
    </div>}
    {simpleCash ? <>
      <CashBudget state={state} view={view} today={currentDay} busy={busy} onApply={onApply}/>
      {snapshot && releaseApi && showResults && <JointBudget view={view} state={state} today={currentDay} api={releaseApi} busy={busy}/>}
      <details><summary>高级资源输入</summary>{advanced}</details>
    </> : advanced}
  </div>;
}
