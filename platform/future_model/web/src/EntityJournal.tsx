import { useState } from 'react';
import type { Api } from './decisionTypes';

type Snapshot = { revision: number; entities: Record<string, { name: string; links: string[]; error?: number; predict?: number; act?: number; observed?: number }> };

export function EntityJournal({api, epoch}: {api: Api; epoch: string}) {
  const [data, update] = useState<Snapshot>();
  const [text, edit] = useState('');
  const [busy, wait] = useState(false);
  const [failure, report] = useState(false);
  async function submit(operation: string, ref = '', value: string | number | null = null) {
    wait(true);
    report(false);
    try {
      const next = await api<Snapshot>('decisions/entity_event', {
        epoch, revision: data?.revision ?? 0, operation, ref, value, confirmed: true,
      }, 'v9');
      update(next);
      edit('');
    } catch { report(true); }
    finally { wait(false); }
  }
  const entries = Object.entries(data?.entities ?? {});
  return <details>
    <summary>长期任务与复盘</summary>
    <p>同名任务分别保存。每次点击下方操作即确认本地记录。撤回后保留历史，撤销本地保存授权会清空。任务日志需单独备份。</p>
    <button type="button" disabled={busy} onClick={() => void submit('read')}>读取本机任务</button>
    {failure && <p role="alert">操作未确认，请重新读取本机任务。</p>}
    {data && <fieldset disabled={busy}>
      <label>任务名或分钟数<input maxLength={64} value={text} onChange={e => edit(e.target.value)}/></label>
      <button type="button" disabled={!text.trim()} onClick={() => void submit('bind', crypto.randomUUID(), text)}>确认新建任务</button>
      {entries.map(([id, row], i) => <div key={id}>
        <h4>{i+1}. {row.name} · {id.slice(0,8)}</h4>
        <button type="button" disabled={!text.trim()} onClick={() => void submit('correct', id, text)}>确认更名</button>
        <button type="button" onClick={() => void submit('withdraw', id)}>确认撤回</button>
        {row.predict === undefined
          ? <button type="button" disabled={!/^\d{1,8}$/.test(text)} onClick={() => void submit('predict', id, Number(text))}>记录预计分钟数</button>
          : <><p>预计 {row.predict} 分钟{row.error !== undefined && '，实际 '+row.observed+' 分钟，偏差 '+row.error+' 分钟'}</p>
            {row.act === undefined ? <button type="button" onClick={() => void submit('act', id, 0)}>确认已做</button>
              : <button type="button" disabled={!/^\d{1,8}$/.test(text)} onClick={() => void submit('observe', id, Number(text))}>记录或更正实际分钟数</button>}</>}
        {entries.filter(([other]) => other !== id).map(([other,target]) =>
          <button type="button" key={other} onClick={() => void submit(row.links.includes(other) ? 'unlink' : 'link',id,other)}>
            {row.links.includes(other) ? '解除关联' : '确认关联'} {target.name} · {other.slice(0,8)}</button>)}
      </div>)}
    </fieldset>}
  </details>;
}
