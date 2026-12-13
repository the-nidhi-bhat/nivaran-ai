'use client';

import {Badge, Card, EmptyState} from '@/components/design-system/Primitives';
import {caseDate} from './CommandQueue';
import type {DecisionEvent, Workbench} from './command-api';
import {useOfficerCopy} from './officer-copy';

export function safeOperationalNote(note: string) {
  return note.replace(/[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/g, '[…]').replace(/(?:\+91[ -]?)?\b[6-9]\d{4}[ -]?\d{5}\b/g, '[…]');
}

export function operationalCode(code: string) {
  return code.replaceAll('_', ' ');
}

const knownRules: Record<string, string> = {
  PROOFLOCK_PASSED: 'Policy and completion checks satisfied.',
  VERIFIED_PROTECTED_RESOLUTION: 'An authorized human reviewer approved closure after citizen verification.',
  LOW_CONFIDENCE: 'Classification confidence requires human review.',
  SENSITIVE_HUMAN_ONLY: 'Sensitive cases require human review.',
  IDENTITY_PROTECTED_HUMAN: 'Identity-protected cases require human review.',
  OPEN_DISPUTE: 'An open dispute blocks closure.',
};

export default function PolicyDecisionCertificate({event, workbench, department, jurisdiction, chainValid, availableActions, audit}: {
  event: DecisionEvent; department?: string; jurisdiction?: string; chainValid: boolean; availableActions: string[];
} & ({workbench: Workbench; audit?: never} | {workbench?: never; audit: {protected: boolean; reason?: string; unavailable: string}})) {
  const {t, locale} = useOfficerCopy();
  const advisory = event.actor_role === 'AI_ADVISOR' || Boolean(event.advisory_decision);
  const human = event.human_review || event.actor_role === 'officer' || event.actor_role === 'regional_admin';
  const matches = workbench?.trust_trail.filter(item => item.action === event.action && item.rule_code === event.rule && item.created_at === event.at);
  const reason = audit ? (audit.protected ? '' : safeOperationalNote(audit.reason ?? '')) :
    !workbench?.protected && matches?.length === 1 ? safeOperationalNote(matches[0].reason) : '';
  const evidence = workbench?.completion_evidence.filter(item => item.work_order_id === event.work_order_id);
  return <Card title={t('Policy Decision Certificate')} id="policy-certificate-record">
    <div className="operation-flags">
      <Badge tone={advisory ? 'amber' : 'blue'}>{t(event.actor_role === 'AI_SYSTEM' ? 'Automated dispatch' : advisory ? 'AI advisory only' : human ? 'Human decision' : event.actor_role === 'POLICY_ENGINE' ? 'Policy decision' : 'Recorded event')}</Badge>
      <Badge tone={chainValid ? 'green' : 'red'}>{t(chainValid ? 'Local chain verified' : 'Local chain verification failed')}</Badge>
    </div>
    <dl className="command-facts operation-facts">
      <dt>{t('Decision identifier')}</dt><dd>{event.event_id}</dd>
      <dt>{t('Grievance ID')}</dt><dd>{event.grievance_id}</dd>
      <dt>{t('Decision outcome')}</dt><dd>{t(operationalCode(event.action))}</dd>
      <dt>{t('Policy code')}</dt><dd>{event.rule ?? '—'}</dd>
      <dt>{t('Policy version')}</dt><dd>{event.policy_version}</dd>
      <dt>{t('Decision time')}</dt><dd>{caseDate(event.at, locale, true)}</dd>
      <dt>{t('Reason')}</dt><dd>{reason || (!audit && event.rule && knownRules[event.rule] ? t(knownRules[event.rule]) : '—')}</dd>
      <dt>{t('Authorized jurisdiction')}</dt><dd>{jurisdiction || '—'}</dd>
      <dt>{t('Current department')}</dt><dd>{department || '—'}</dd>
      <dt>{t('Related work order')}</dt><dd>{event.work_order_id ?? '—'}</dd>
    </dl>
    {event.advisory_decision && <p>{event.advisory_decision.model} · {t('Advisory score')} {event.advisory_decision.confidence} · {event.advisory_decision.authorization} · {event.advisory_decision.outcome}</p>}
    <h3>{t('Current policy restrictions')}</h3>
    <p>{workbench ? t(workbench.policy.auto_resolution_allowed && !workbench.protected ? 'Automatic closure is conditional on ProofLock validation.' : 'Automatic closure is restricted.') :
      audit?.protected ? t('Automatic closure is restricted.') : audit?.unavailable}</p>
    {workbench?.policy.human_review_required && <p>{t('Human review is required.')}</p>}
    {advisory && <p>{t('AI advisory has no workflow authority.')}</p>}
    {availableActions.length > 0 && <ul className="operation-records" aria-label={t('Available actions')}>{availableActions.map(action => <li key={action}>{t(action)}</li>)}</ul>}
    <h3>{t('Evidence for the linked work order')}</h3>
    {evidence?.length ? <ul className="operation-records">{evidence.map(item => <li key={item.evidence_id}>
      <strong>{t(item.evidence_type)}</strong> · {caseDate(item.created_at, locale, true)}
      <p>{workbench?.protected ? t('Withheld') : item.caption}</p>
    </li>)}</ul> : <EmptyState>{t('No linked evidence is available.')}</EmptyState>}
  </Card>;
}
