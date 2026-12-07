'use client';

import {useCallback, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState} from '@/components/design-system/Primitives';
import type {AuditEvent, OfficerCase} from '@/lib/api';
import AuditTimeline from './AuditTimeline';
import {caseDate, protectedCase} from './CommandQueue';
import {officerRequest, type Workbench} from './command-api';
import {IntelligenceState} from './IntelligenceState';
import type {AccountabilityFeed} from './intelligence-api';
import {useOfficerCopy} from './officer-copy';
import {operationalCode, safeOperationalNote} from './PolicyDecisionCertificate';
import {useCommandData} from './use-command-data';

const stageByAction: Record<string, string> = {
  DRAFT_CREATED: 'Complaint creation',
  CASE_CONFIRMED: 'Citizen confirmation',
  ASSIGN_OR_ESCALATE: 'Confirmation routing',
  AI_DECISION: 'AI advisory only',
  POLICY_GATE: 'Policy authorization',
  POLICY_SNAPSHOT: 'Policy authorization',
  REVIEW_APPROVED: 'Human review',
  REVIEW_REJECTED: 'Human review',
  REVIEW_ESCALATED: 'Human review',
  HUMAN_APPROVED_CLOSURE: 'Human decision',
  WORK_ORDER_CLAIMED: 'Work order assignment',
  WORK_ORDER_REASSIGNED: 'Work order assignment',
  WORK_COMPLETED: 'Completion assertion recorded',
  DISPUTE: 'Citizen response',
  PARTIAL_RESOLUTION: 'Citizen response',
  CORRECTIVE_ACTION_CREATED: 'Corrective action',
  CORRECTIVE_WORK_ORDER: 'Corrective action',
  AUTO_CLOSE: 'Policy decision',
};

/** Read-only renderer. Supply only an authorized ledger and any authorized case context. */
export function AccountabilityTimeline({feed, locale, workbench, protectedDetails = true}: {
  feed: AccountabilityFeed; locale: ReturnType<typeof useOfficerCopy>['locale']; workbench?: Workbench; protectedDetails?: boolean;
}) {
  const {t} = useOfficerCopy();
  const restricted = protectedDetails || Boolean(workbench?.protected);
  const reasons = new Map<string, string>();
  if (!restricted) for (const item of workbench?.trust_trail ?? []) {
    const key = JSON.stringify([item.action, item.rule_code, item.created_at]);
    reasons.set(key, reasons.has(key) ? '' : safeOperationalNote(item.reason ?? ''));
  }
  const latest = workbench?.work_orders.at(-1);
  return <Card title={t('Recorded accountability events')} id="accountability-events">
    <Badge tone={feed.chain_valid ? 'green' : 'red'}>{t(feed.chain_valid ? 'Local chain verified' : 'Local chain verification failed')}</Badge>
    {!feed.events.length ? <EmptyState>{t('No status events recorded.')}</EmptyState> :
      <ol className="operation-records">{feed.events.map(event => {
        const reason = reasons.get(JSON.stringify([event.action, event.rule, event.at]));
        const verified = feed.chain_valid && workbench?.status === 'CLOSED' && latest && event.work_order_id === latest.work_order_id &&
          ((event.actor_role === 'POLICY_ENGINE' && event.action === 'AUTO_CLOSE' && event.rule === 'PROOFLOCK_PASSED') ||
           (event.human_review && event.action === 'HUMAN_APPROVED_CLOSURE' && event.rule === 'VERIFIED_PROTECTED_RESOLUTION'));
        return <li key={event.event_id}>
          <div className="operation-flags"><strong>{t(operationalCode(event.action))}</strong>
            <Badge tone={verified ? 'green' : 'neutral'}>{t(verified ? 'Citizen-verified resolution' : stageByAction[event.action] ?? 'Recorded event')}</Badge></div>
          <dl className="command-facts operation-facts">
            <dt>{t('Decision identifier')}</dt><dd>{event.event_id}</dd>
            <dt>{t('Decision time')}</dt><dd>{caseDate(event.at, locale, true)}</dd>
            <dt>{t('Actor role')}</dt><dd>{t(operationalCode(event.actor_role))}</dd>
            {event.rule && <><dt>{t('Policy code')}</dt><dd>{event.rule}</dd></>}
            {event.policy_version && <><dt>{t('Policy version')}</dt><dd>{event.policy_version}</dd></>}
            {!restricted && event.work_order_id && <><dt>{t('Related work order')}</dt><dd>{event.work_order_id}</dd></>}
            {reason && <><dt>{t('Reason')}</dt><dd>{reason}</dd></>}
          </dl>
          {event.advisory_decision && <p>{t('AI advisory only')} · {event.advisory_decision.model} · {event.advisory_decision.outcome} · {event.advisory_decision.authorization}</p>}
        </li>;
      })}</ol>}
    {Boolean(workbench?.completion_evidence.length) && <section>
      <h3>{t('Completion evidence')}</h3>
      <ul className="operation-records">{workbench?.completion_evidence.map(item => <li key={item.evidence_id}>
        {item.evidence_id} · {t(item.evidence_type)} · {caseDate(item.created_at, locale, true)}
        {!restricted && <p>{item.caption}</p>}
      </li>)}</ul>
    </section>}
    <p>{t('Only recorded events are shown. A missing stage has no recorded event in this view.')}</p>
  </Card>;
}

export default function TrustTrail({token, selected, workbench, onExpired, openCertificate}: {
  token: string; selected?: OfficerCase; workbench?: Workbench; onExpired: () => void; openCertificate: () => void;
}) {
  const {t, locale} = useOfficerCopy();
  const [revision, setRevision] = useState(0);
  const [filter, setFilter] = useState('');
  const gid = selected?.grievance_id;
  const load = useCallback((signal: AbortSignal) => officerRequest<AccountabilityFeed>(
    `/api/trust/cases/${encodeURIComponent(gid!)}`, token, signal), [token, gid, revision]);
  const audit = useCallback((signal: AbortSignal) => officerRequest<AuditEvent[]>('/api/officer/audit', token, signal), [token, revision]);
  const result = useCommandData(gid ? load : null, onExpired);
  const overview = useCommandData(gid ? null : audit, onExpired);
  const retry = () => setRevision(value => value + 1);
  return <div id="trust-trail" className="operational-workspace">
    {!selected ? <>
      <Alert>{t('Select a grievance to open its recorded decision ledger.')}</Alert>
      {overview?.data ? <div className="officer-page command-tools"><AuditTimeline events={overview.data.map(event => ({...event, reason: ''}))}
        loading={false} error={null} unauthorized={false} canRefresh onRetry={retry} filter={filter} onFilterChange={setFilter}/></div>
        : <IntelligenceState result={overview} retry={retry}/>}
    </> : result?.data ? <>
      <div className="operation-links"><Button onClick={openCertificate}>{t('Policy Decision Certificate')}</Button><Button onClick={retry}>{t('Refresh results')}</Button></div>
      <AccountabilityTimeline feed={result.data} locale={locale} workbench={workbench} protectedDetails={protectedCase(selected) || !workbench}/>
    </> : <IntelligenceState result={result} retry={retry}/>}
  </div>;
}
