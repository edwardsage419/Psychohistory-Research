import { useLayoutEffect, useRef, useState } from 'react';
import type { FormEvent, RefObject } from 'react';
import type { RouteMeasurementTarget } from './decisionConversationTypes';

function minutes(text: string) {
  const match = /^(?:([0-9]+)(?:\.([0-9]*))?|\.([0-9]+))$/.exec(text.trim());
  if (!match) return null;
  const whole = (match[1] ?? '0').replace(/^0+(?=\d)/, '');
  const fraction = (match[2] ?? match[3] ?? '').replace(/0+$/, '');
  const digits = (whole === '0' ? 0 : whole.length) + fraction.length;
  if (fraction.length > 12 || digits > 18) return null;
  const exact = BigInt(whole + fraction.padEnd(12, '0'));
  if (exact > 10n ** 24n) return null;
  return { exact, text: fraction ? `${whole}.${fraction}` : whole };
}

export function DecisionRouteMeasurements({ targets, disabled, onRecord, nextRecordButton }: {
  targets: RouteMeasurementTarget[];
  disabled: boolean;
  onRecord: (body: Record<string, unknown>) => void;
  nextRecordButton: RefObject<HTMLButtonElement | null>;
}) {
  const [editing, setEditing] = useState('');
  const [error, setError] = useState('');
  const firstInput = useRef<HTMLInputElement>(null);
  const openButton = useRef<HTMLButtonElement>(null);
  const nextRoute = targets.find(target => target.options.some(option => !option.record));
  const nextOption = nextRoute?.options.find(option => !option.record);

  useLayoutEffect(() => {
    if (editing) firstInput.current?.focus();
  }, [editing]);

  function close() {
    setEditing('');
    setError('');
    openButton.current?.focus();
  }

  function save(event: FormEvent<HTMLFormElement>, route: RouteMeasurementTarget, option: RouteMeasurementTarget['options'][number]) {
    event.preventDefault();
    if (disabled) return;
    const fields = new FormData(event.currentTarget);
    const lower = minutes(String(fields.get('lower') ?? ''));
    const upperInput = String(fields.get('upper') ?? '').trim();
    const upper = upperInput ? minutes(upperInput) : lower;
    const source = String(fields.get('source') ?? '').trim();
    if (!lower || !upper || lower.exact > upper.exact) {
      setError('请填写有效的非负分钟数，区间上界须大于或等于下界。');
      return;
    }
    if (!source) {
      setError('请填写此次实测的来源。');
      return;
    }
    setError('');
    onRecord({
      option_id: option.id, confirmed: true,
      observation: {
        destination: route.destination, time_scope: route.time_scope, all_options: true,
        interval: { lower: lower.text, upper: upper.text, unit: 'minute', kind: 'fact', source },
      },
      ...(option.record ? { prior_claim_id: option.record.id } : {}),
    });
  }

  return <section className="conversation-confirm" aria-labelledby="route-measurements">
    <h3 id="route-measurements">核对步行实测</h3>
    {targets.map(route => <div key={route.bound_claim_id}>
      <h4>{route.time_scope}{route.destination} · 上限 {route.value} 分钟 · 适用于本次全部方案</h4>
      <ul className="conversation-claim-list">{route.options.map(option => {
        const key = `${route.bound_claim_id}:${option.id}`;
        const record = option.record;
        const label = `${option.label} · ${route.time_scope}${route.destination}`;
        return <li key={key}>
          <div><strong>{option.label}</strong>
            {record && <small>{record.lower === record.upper ? record.lower : `${record.lower} 至 ${record.upper}`} 分钟 · {record.source}</small>}
          </div>
          <button type="button" className="quiet" disabled={disabled} aria-expanded={editing === key}
            ref={nextRoute === route && nextOption === option ? nextRecordButton : undefined}
            aria-label={`${record ? '更正' : '记录'}${label}步行实测`}
            onClick={event => {
              if (editing === key) close();
              else { openButton.current = event.currentTarget; setEditing(key); setError(''); }
            }}>
            {record ? '更正实测' : '记录实测'}
          </button>
          {editing === key && <form className="conversation-reply" aria-label={label} onSubmit={event => save(event, route, option)}>
              <label>实测分钟数或区间下界<input ref={firstInput} name="lower" inputMode="decimal" maxLength={40} required disabled={disabled}/></label>
              <label>区间上界（单次测量可留空）<input name="upper" inputMode="decimal" maxLength={40} disabled={disabled}/></label>
              <label>实测来源<input name="source" maxLength={400} required disabled={disabled}/></label>
              {error && <p role="alert">{error}</p>}
              <div className="decision-actions">
                <button type="submit" disabled={disabled}>{record ? '确认更正实测' : '确认记录实测'}</button>
                <button type="button" className="quiet" onClick={close}>取消</button>
              </div>
            </form>}
        </li>;
      })}</ul>
    </div>)}
  </section>;
}
