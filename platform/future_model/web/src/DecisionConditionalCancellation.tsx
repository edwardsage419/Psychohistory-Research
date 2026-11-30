import { useId, useState, type FormEvent } from 'react';
import type { ConditionalCancellationReview, DatedCancellationResult } from './decisionConversationTypes';

type Props = {
  review: ConditionalCancellationReview;
  sessionId: string;
  sessionInstance: string;
  revision: number;
  authorityGeneration: number | undefined;
  disabled: boolean;
  check: (body: Record<string, unknown>) => Promise<DatedCancellationResult>;
};

const uncertainReasons = {
  VERIFY_WEEKDAY: '所选日期与原文星期不一致。',
  OCCURRENCE_EXPIRED: '所选日期已过（按协调世界时）。',
  VERIFY_CURRENT_OVERTIME: '还需核对所选日期是否需要加班。',
  CONFLICTING_OVERTIME: '所选日期的加班依据有冲突。',
  DATED_OVERTIME: '仍需核对加班依据。',
};

function outcomeText(result: DatedCancellationResult) {
  if (result.status === 'APPLIES') return '根据你提供的依据，所选日期满足取消条件。';
  if (result.status === 'DOES_NOT_APPLY') return '根据你提供的依据，所选日期的取消条件不成立。';
  return uncertainReasons[result.reason];
}

export function DecisionConditionalCancellation({ review, sessionId, sessionInstance, revision, authorityGeneration,
                                                 disabled, check }: Props) {
  const overtimeLabel = useId();
  const [date, setDate] = useState('');
  const [overtime, setOvertime] = useState('unknown');
  const [source, setSource] = useState('');
  const [outcome, setOutcome] = useState('');
  const [checking, setChecking] = useState(false);
  const busy = disabled || checking;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !date || (overtime !== 'unknown' && !source.trim())) return;
    setOutcome('');
    setChecking(true);
    const evidence = overtime === 'unknown' ? [] : [{ date, required: overtime === 'required', source: source.trim() }];
    try {
      const result = await check({ source_revision: review.source_revision, prior_source_revision: review.prior.revision,
        action_id: review.prior.anchor.id, guard_id: review.predicate.anchor.id, target_id: review.consequence.anchor.id,
        occurrence_date: date, evidence, confirmed: true });
      if (result.authority !== 'NONE' || result.session_id !== sessionId || result.session_instance !== sessionInstance
          || result.revision !== revision || result.authority_generation !== authorityGeneration || result.calendar_basis !== 'UTC'
          || result.occurrence_date !== date || result.source.source_revision !== review.source_revision
          || result.source.prior.revision !== review.prior.revision || result.source.prior.anchor.id !== review.prior.anchor.id
          || result.source.predicate.anchor.id !== review.predicate.anchor.id || result.source.consequence.anchor.id !== review.consequence.anchor.id) {
        setOutcome('核对结果与本次安排不一致。');
        return;
      }
      setOutcome(`${outcomeText(result)} 核对时点为 ${result.as_of}（UTC）。`);
    } catch (failure) {
      setOutcome(failure instanceof Error ? failure.message : '暂时无法核对这项安排。');
    } finally {
      setChecking(false);
    }
  }

  return <section className="conversation-details" aria-label="有条件的安排变更">
    <h3>有条件的安排变更</h3>
    <p>「{review.predicate.anchor.source}」，「{review.consequence.anchor.source}」。</p>
    <p>原先考虑「{review.prior.anchor.source}」。请核对具体日期及当日是否需要加班。</p>
    <form className="conversation-confirm" aria-label="核对取消条件" onSubmit={submit}>
      <label>场次日期<input type="date" value={date} disabled={busy} required
        onChange={event => {
          setDate(event.target.value);
          setOvertime('unknown');
          setSource('');
          setOutcome('');
        }}/></label>
      <label><span id={overtimeLabel}>当日是否需要加班</span><select aria-labelledby={overtimeLabel} value={overtime} disabled={busy}
        onChange={event => { setOvertime(event.target.value); setOutcome(''); }}>
        <option value="unknown">尚未核对</option>
        <option value="required">已核对，需要加班</option>
        <option value="not_required">已核对，无需加班</option>
      </select></label>
      {overtime !== 'unknown' && <label>加班依据<input value={source} disabled={busy} maxLength={400} required
        onChange={event => { setSource(event.target.value); setOutcome(''); }}/></label>}
      <button type="submit" className="quiet" disabled={busy || !date || (overtime !== 'unknown' && !source.trim())}>
        核对条件是否适用
      </button>
    </form>
    {outcome && <p role="status">{outcome}</p>}
  </section>;
}
