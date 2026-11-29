import { useState } from 'react';
import type { Api } from './decisionTypes';

const path = 'decisions/public-facts';
const source = 'ecb-eur-usd-reference-rate';
const labels: Record<string, string> = {
  QUARANTINED: '公开参考', OFFLINE_UNAVAILABLE: '本地暂无参考汇率',
  NETWORK_UNAVAILABLE: '无法连接欧洲中央银行',
  WITHDRAWN: '已撤回本地参考', SOURCE_CHANGED: '来源状态已变更，请重新读取',
  CACHE_UNVERIFIED: '本地缓存无法核验', REJECTED_PAYLOAD: '公开数据格式核验失败',
  OLDER_OBSERVATION: '来源返回更早的观测，保留现有记录',
};

type Reference = {
  status: string;
  freshness?: string;
  availability?: string;
  source: { publisher: string; reference_url: string; licence: string; licence_url: string; version: string };
  observation?: { value: string; unit: string; observed_on: string };
  audit?: { retrieved_at: string | null; document_sha256: string | null; last_refresh: string | null };
};

export function DecisionPublicFacts({ api }: { api: Api }) {
  const [reference, setReference] = useState<Reference | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function request(operation: 'cached' | 'refresh' | 'withdraw') {
    setBusy(true);
    setError('');
    try {
      setReference(await api<Reference>(`${path}/${operation}`, {
        source_id: source,
        ...(operation === 'refresh' && { allow_network: true }),
        ...(operation === 'withdraw' && { confirmed: true }),
      }, 'v9'));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : '未能读取公开参考。');
    } finally {
      setBusy(false);
    }
  }

  return <details className="conversation-details">
    <summary>公开参考汇率</summary>
    <p>欧洲中央银行 EUR/USD。仅供查阅。更新时只向来源请求公开汇率，决策内容留在本机。</p>
    <div className="decision-actions">
      <button type="button" className="quiet" disabled={busy} onClick={() => void request('cached')}>读取本地缓存</button>
      <button type="button" className="quiet" disabled={busy} onClick={() => void request('refresh')}>联网更新公开汇率</button>
      {reference?.observation && <button type="button" className="quiet" disabled={busy} onClick={() => void request('withdraw')}>撤回本地参考</button>}
    </div>
    {busy && <p role="status">正在读取公开来源…</p>}
    {error && <p role="alert">{error}</p>}
    {reference && <div aria-live="polite">
      <p>{labels[reference.status] ?? reference.status}{reference.availability === 'CACHED_OFFLINE' && ' · 本地缓存'}
        {reference.freshness === 'STALE' && ' · 已超过参考时效'}</p>
      {reference.audit?.last_refresh && reference.audit.last_refresh !== reference.status
        && labels[reference.audit.last_refresh] && <p>{labels[reference.audit.last_refresh]}</p>}
      {reference.observation && <p><strong>{reference.observation.value} {reference.observation.unit}</strong> · 观测于 {reference.observation.observed_on}</p>}
      <details>
        <summary>来源与检索记录</summary>
        <p>{reference.source.publisher} · {reference.source.version}</p>
        <p>{reference.audit?.retrieved_at && `获取时间 ${reference.audit.retrieved_at}`}</p>
        {reference.audit?.document_sha256 && <code className="hash">{reference.audit.document_sha256}</code>}
        <p><a href={reference.source.reference_url} target="_blank" rel="noreferrer">来源</a> · <a href={reference.source.licence_url} target="_blank" rel="noreferrer">使用条款</a></p>
      </details>
    </div>}
  </details>;
}
