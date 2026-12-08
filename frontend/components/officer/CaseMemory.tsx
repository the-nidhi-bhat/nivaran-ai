'use client';

import {useCallback, useState} from 'react';
import {Badge, Button, Card, EmptyState} from '@/components/design-system/Primitives';
import type {OfficerCase} from '@/lib/api';
import {caseCategory, CaseStatus, protectedCase} from './CommandQueue';
import {officerRequest} from './command-api';
import {IntelligenceState} from './IntelligenceState';
import type {MemoryResult} from './intelligence-api';
import {useOfficerCopy} from './officer-copy';
import {useCommandData} from './use-command-data';

export default function CaseMemory({token, record, onExpired}: {token: string; record?: OfficerCase; onExpired: () => void}) {
  const {locale, t} = useOfficerCopy();
  const [reload, setReload] = useState(0);
  const id = record?.grievance_id;
  const restricted = Boolean(record && protectedCase(record));
  const load = useCallback((signal: AbortSignal) =>
    officerRequest<MemoryResult>(`/api/officer/case-memory/${encodeURIComponent(id!)}`, token, signal), [id, token, reload]);
  const result = useCommandData(id && !restricted ? load : null, onExpired);
  const memory = result?.data;
  const semantic = memory?.is_semantic_rag === true;
  const number = new Intl.NumberFormat(locale, {maximumFractionDigits: 6});

  return <div id="memory"><Card title={t('Supporting historical cases')} id="memory-heading">
    {record && <div className="operation-flags"><CaseStatus status={record.status}/></div>}
    {record && <dl className="command-facts operation-facts">
      <dt>{t('Grievance ID')}</dt><dd>{id}</dd>
      <dt>{t('Category')}</dt><dd>{caseCategory(record, locale)}</dd>
      <dt>{t('Incident locality')}</dt><dd>{restricted ? t('Withheld') : record.broad_location || '—'}</dd>
    </dl>}
    {record && !restricted && record.description_redacted && <details><summary>{t('Complaint summary')}</summary>
      <p>{record.description_redacted}</p></details>}
    {!record ? <EmptyState>{t('Select a grievance to view its details.')}</EmptyState> : restricted ?
      <EmptyState>{t('Supporting evidence is restricted for protected cases.')}</EmptyState> :
      !memory ? <IntelligenceState result={result} retry={() => setReload(value => value + 1)}/> : <>
        <div className="operation-flags"><Badge tone={semantic ? 'blue' : 'amber'}>{t(semantic ? 'Semantic retrieval' : 'Lexical fallback (BM25)')}</Badge>
          {memory.ranking_method && <span>{memory.ranking_method}</span>}</div>
        {memory.fallback_reason && <p>{t('Fallback reason')} · {memory.fallback_reason}</p>}
        <p>{t('Historical matches support human review. They do not authorize actions.')}</p>
        {!memory.supporting_cases.length ? <EmptyState>{t('No non-protected historic cases matched this grievance.')}</EmptyState> :
          <ul className="operation-records">{memory.supporting_cases.map(item => <li key={item.historical_grievance_id}>
            <div className="operation-flags"><strong>{item.historical_grievance_id}</strong><Badge>{item.category_id}</Badge>
              {item.past_status && <Badge>{item.past_status}</Badge>}</div>
            <dl className="command-facts operation-facts">
              {semantic && item.dense_score != null && <><dt>{t('Semantic cosine')}</dt><dd>{number.format(item.dense_score)}</dd></>}
              {item.bm25_score != null && <><dt>{t('Lexical relevance (BM25)')}</dt><dd>{number.format(item.bm25_score)}</dd></>}
              {item.score != null && <><dt>{t('Ranking score')}</dt><dd>{number.format(item.score)}</dd></>}
            </dl>
            <p>{item.basis}</p>
            {item.retrieval_explanation && <p>{item.retrieval_explanation}</p>}
          </li>)}</ul>}
        <Button onClick={() => setReload(value => value + 1)}>{t('Refresh results')}</Button>
      </>}
  </Card></div>;
}
