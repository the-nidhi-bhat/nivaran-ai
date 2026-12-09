'use client';

import {useCallback, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field} from '@/components/design-system/Primitives';
import {CaseStatus} from '@/components/officer/CommandQueue';
import PolicyDecisionCertificate, {safeOperationalNote} from '@/components/officer/PolicyDecisionCertificate';
import {AccountabilityTimeline} from '@/components/officer/TrustTrail';
import {scopeText} from '@/components/admin/api';
import type {DecisionEvent, Scope} from '@/components/officer/command-api';
import type {Notification, OfficerCase} from '@/lib/api';
import {checkProof, encoded, locked, pathForCase, readCase, type CaseLedger, type Notifications, type Order} from './api';
import {useAuditCopy} from './copy';
import {Data, Records, useAuditData, useAuditLoad, useAuditor} from './shared';
import {describe, EventTable, useAllEvents} from './Explorer';

export type CaseView = 'oversight' | 'trust' | 'certificate' | 'proof' | 'evidence';
const views: Record<CaseView, string> = {
  oversight: 'Grievance Oversight', trust: 'Trust Trail', certificate: 'Policy Decision Certificates',
  proof: 'ProofLock Verification', evidence: 'Evidence Integrity',
};

export function CaseWorkspace({id, view, jurisdiction, choose, onView}: {
  id: string; view: CaseView; jurisdiction: Scope | null; choose: (id: string) => void; onView: (view: CaseView) => void;
}) {
  const {t} = useAuditCopy();
  const {token} = useAuditor();
  const load = useCallback((signal: AbortSignal) => readCase(token, id, signal), [token, id]);
  const source = useAuditLoad(id ? load : null);
  return <>
    <form method="post" className="admin-filters" onSubmit={event => {
      event.preventDefault();
      choose(String(new FormData(event.currentTarget).get('case')).trim().toUpperCase());
    }}>
      <Field label={t('Grievance ID')}><input key={id} defaultValue={id} name="case" pattern="[Nn][Ii][Vv]-[0-9A-Fa-f]{10}" maxLength={14} required/></Field>
      <Button variant="primary" type="submit">{t('Inspect grievance')}</Button>
    </form>
    {!id ? <Alert>{t('Select a grievance in the register or enter an authorized grievance ID.')}</Alert> :
      <Data source={source}>{data => data ? <>
        <nav className="admin-actions" aria-label={t('Case audit views')}>
          {Object.entries(views).map(([key, label]) => <Button key={key} aria-current={view === key ? 'page' : undefined}
            variant={view === key ? 'primary' : 'secondary'} onClick={() => onView(key as CaseView)}>{t(label)}</Button>)}
        </nav>
        <CaseDetails key={id} view={view} row={data.row} orders={data.orders} jurisdiction={jurisdiction}/>
      </> : <Alert>{t('The record is unavailable.')}</Alert>}</Data>}
  </>;
}

function CaseDetails({view, row, orders, jurisdiction}: {view: CaseView; row: OfficerCase; orders: Order[]; jurisdiction: Scope | null}) {
  const {t} = useAuditCopy();
  const id = row.grievance_id;
  const ledger = useAuditData<CaseLedger>(pathForCase(id));
  const activity = useAllEvents(id);
  const notices = useAuditData<Notifications>(
    (view === 'proof' || view === 'evidence') && !locked(row) ? '/api/notifications?channel=citizen_portal' : null);
  const notifications = notices.result?.data?.notifications.filter(item => item.grievance_id === id) ?? [];
  return <>
    <CaseHeader row={row} jurisdiction={jurisdiction}/>
    {view === 'oversight' && <>
      <Orders orders={orders} restricted={locked(row)}/>
      <Data source={ledger}>{data => <Advisory events={data.events}/>}</Data>
      <Card title={t('Recorded case events')} id="auditor-case-events"><Data source={activity}>{events => <EventTable events={events} links={false} name="Recorded case events"/>}</Data></Card>
      <Alert>{t('The officer workbench and private evidence are restricted. This view uses the case register and sanitized decision records.')}</Alert>
    </>}
    {view === 'trust' && <>
      <Data source={ledger}>{data => <Trail ledger={data}/>}</Data>
      <Card title={t('Recorded reasons and outcomes')} id="auditor-case-reasons">
        <Data source={activity}>{events => <EventTable events={events} links={false} name="Recorded reasons and outcomes"/>}</Data>
      </Card>
    </>}
    {view === 'certificate' && <Data source={ledger}>{data => <Certificate ledger={data} events={activity.result?.data ?? []} row={row} jurisdiction={jurisdiction}/>}</Data>}
    {view === 'proof' && <Data source={ledger}>{data => locked(row) ?
      <Proof row={row} orders={orders} ledger={data} notifications={[]}/> : <Data source={notices}>{() =>
        <Proof row={row} orders={orders} ledger={data} notifications={notifications}/>}</Data>}</Data>}
    {view === 'evidence' && <Data source={ledger}>{data => locked(row) ?
      <Evidence row={row} ledger={data} notifications={[]}/> : <Data source={notices}>{() =>
        <Evidence row={row} ledger={data} notifications={notifications}/>}</Data>}</Data>}
  </>;
}

function CaseHeader({row, jurisdiction}: {row: OfficerCase; jurisdiction: Scope | null}) {
  const {t, date} = useAuditCopy();
  const restricted = locked(row);
  return <Card title={row.grievance_id} id="auditor-selected-case">
    <div className="operation-flags"><CaseStatus status={row.status}/>{restricted && <Badge tone="amber">{t('Protected')}</Badge>}</div>
    <dl className="command-facts operation-facts">
      <dt>{t('Category ID')}</dt><dd>{row.category_id}</dd>
      <dt>{t('Authorized jurisdiction')}</dt><dd>{scopeText(jurisdiction) || t('Unavailable')}</dd>
      <dt>{t('Reported locality')}</dt><dd>{restricted ? t('Withheld') : safeOperationalNote(row.broad_location) || '—'}</dd>
      <dt>{t('Department')}</dt><dd>{row.department_id ?? '—'}</dd>
      <dt>{t('Submitted')}</dt><dd>{date(row.created_at)}</dd>
      <dt>{t('SLA deadline')}</dt><dd>{date(row.due_at)}</dd>
    </dl>
    <h3>{t('Recorded complaint summary')}</h3>
    <p>{restricted ? t('Withheld') : safeOperationalNote(row.description_redacted) || '—'}</p>
  </Card>;
}

function Orders({orders, restricted}: {orders: Order[]; restricted: boolean}) {
  const {t, date} = useAuditCopy();
  return <Card title={t('Recorded work orders')} id="auditor-orders">
    {restricted ? <Alert>{t('Work order details are withheld for protected cases.')}</Alert> :
      <Records name="Recorded work orders" headers={['Work order ID', 'Department', 'Assigned officer', 'Status', 'Created', 'Completion assertion']}
        rows={orders.map(order => ({id: order.work_order_id, cells: [
          order.work_order_id, order.department_id, order.assigned_to_user_id ?? '—', t(order.state), date(order.created_at), date(order.completed_at),
        ]}))}/>}
  </Card>;
}

function Advisory({events}: {events: DecisionEvent[]}) {
  const {t, date} = useAuditCopy();
  return <Card title={t('AI advisory only')} id="auditor-advisory">
    <p>{t('AI advisory has no workflow authority.')}</p>
    <Records name="AI advisory only" headers={['Decision identifier', 'Timestamp', 'Model', 'Recorded outcome']}
      rows={events.flatMap(event => event.advisory_decision ? [{id: event.event_id, cells: [
        event.event_id, date(event.at), event.advisory_decision.model, event.advisory_decision.outcome,
      ]}] : [])}/>
  </Card>;
}

const stages: Array<[string, string[]]> = [
  ['Complaint creation', ['DRAFT_CREATED']], ['Citizen confirmation', ['CASE_CONFIRMED']], ['AI advisory only', ['AI_DECISION']],
  ['Policy authorization', ['POLICY_GATE', 'POLICY_SNAPSHOT', 'ASSIGN_OR_ESCALATE']],
  ['Human review', ['REVIEW_APPROVED', 'REVIEW_REJECTED', 'REVIEW_ESCALATED']],
  ['Assignment', ['WORK_ORDER_CLAIMED', 'WORK_ORDER_REASSIGNED', 'WORK_ORDER_CREATED', 'ASSIGN_OR_ESCALATE']],
  ['Completion assertion', ['WORK_COMPLETED']], ['Evidence', ['CITIZEN_EVIDENCE_ADDED']],
  ['Citizen dispute or partial response', ['DISPUTE', 'PARTIAL_RESOLUTION']],
  ['Corrective action', ['CORRECTIVE_ACTION_CREATED', 'CORRECTIVE_WORK_ORDER']],
  ['Recorded closure decision', ['AUTO_CLOSE', 'HUMAN_APPROVED_CLOSURE']],
];

function LedgerHead({ledger}: {ledger: CaseLedger}) {
  const {t} = useAuditCopy();
  if (!/^[a-f0-9]{64}$/i.test(ledger.head)) return null;
  return <p>{t('Case ledger head (SHA-256)')} · <code>{ledger.head}</code></p>;
}

function Trail({ledger}: {ledger: CaseLedger}) {
  const {t, locale} = useAuditCopy();
  const actions = new Set(ledger.events.map(event => event.action));
  const missing = stages.filter(([, codes]) => !codes.some(code => actions.has(code)));
  return <div className="operational-workspace">
    <>{ledger.events.length ? <AccountabilityTimeline feed={ledger} locale={locale} protectedDetails/> :
      <EmptyState>{t('No records found.')}</EmptyState>}</>
    {missing.length > 0 && <Card title={t('Stages without a ledger record')} id="auditor-missing-stages">
      <ul className="admin-records">{missing.map(([name]) => <li key={name}>{t(name)}</li>)}</ul>
    </Card>}
    <LedgerHead ledger={ledger}/>
    <p>{t('Local hash-chain verification covers recorded ledger entries. It provides no external notarization.')}</p>
  </div>;
}

function Certificate({ledger, events, row, jurisdiction}: {ledger: CaseLedger; events: import('@/lib/api').AuditEvent[]; row: OfficerCase; jurisdiction: Scope | null}) {
  const {t, date} = useAuditCopy();
  const [selected, setSelected] = useState('');
  const event = ledger.events.find(item => item.event_id === selected) ?? [...ledger.events].reverse().find(item => item.rule) ?? ledger.events.at(-1);
  const reason = events.find(item => item.event_id === event?.event_id)?.reason ?? '';
  if (!event) return <EmptyState>{t('No records found.')}</EmptyState>;
  return <div className="operational-workspace">
    <Field label={t('Select a recorded decision')}><select value={event.event_id} onChange={change => setSelected(change.target.value)}>
      {[...ledger.events].reverse().map(item => <option value={item.event_id} key={item.event_id}>
        {describe(item.action, t)} · {date(item.at)} · {item.rule ?? item.event_id}
      </option>)}
    </select></Field>
    <PolicyDecisionCertificate event={event} department={row.department_id ?? undefined}
      jurisdiction={scopeText(jurisdiction)} chainValid={ledger.chain_valid && ledger.events.length > 0}
      audit={{protected: locked(row), reason, unavailable: t('Full policy snapshot and evidence metadata are unavailable to auditors.')}}
      availableActions={[]}/>
    <LedgerHead ledger={ledger}/>
    <p>{t('Local hash-chain verification covers recorded ledger entries. It provides no external notarization.')}</p>
  </div>;
}

const proofs = {
  protected: 'Protected verification linkage withheld',
  unavailable: 'Verification evidence unavailable',
  disputed: 'Citizen reported disputed or partial resolution',
  pending: 'Pending citizen verification',
  unverified: 'Current work is unverified',
  verified: 'Citizen-verified resolution',
} as const;
function Proof({row, orders, ledger, notifications}: {row: OfficerCase; orders: Order[]; ledger: CaseLedger; notifications: Notification[]}) {
  const {t, date} = useAuditCopy();
  const state = checkProof(row, orders, ledger, notifications);
  const relevant = ledger.events.filter(event => [
    'WORK_COMPLETED', 'AUTO_CLOSE', 'AUTO_CLOSE_DENIED', 'HUMAN_APPROVED_CLOSURE',
    'DISPUTE', 'PARTIAL_RESOLUTION', 'CLEAR_DISPUTE', 'CORRECTIVE_ACTION_CREATED', 'CORRECTIVE_WORK_ORDER',
  ].includes(event.action));
  return <>
    <Card title={t('Current ProofLock verification')} id="auditor-proof-status">
      <Badge tone={state === 'verified' ? 'green' : 'amber'}>{t(proofs[state])}</Badge>
      <p>{t('Completion records are staff assertions. Verification requires a valid ledger, current completed work and a recorded positive citizen response.')}</p>
      {state === 'protected' && ledger.events.some(event => event.action === 'HUMAN_APPROVED_CLOSURE' && event.rule === 'VERIFIED_PROTECTED_RESOLUTION') &&
        <p>{t('A separately authorized protected closure decision is recorded. The auditor response withholds its work-order link.')}</p>}
      <Records name="Recorded ProofLock stages" headers={['Recorded event', 'Timestamp', 'Policy code', 'Related work order']} rows={relevant.map(event => ({
        id: event.event_id, cells: [describe(event.action, t), date(event.at), event.rule ?? '—', locked(row) ? t('Withheld') : event.work_order_id ?? '—'],
      }))}/>
    </Card>
    <Orders orders={orders} restricted={locked(row)}/>
  </>;
}

function Evidence({row, ledger, notifications}: {row: OfficerCase; ledger: CaseLedger; notifications: Notification[]}) {
  const {t, date} = useAuditCopy();
  const references = notifications.flatMap(item => {
    const key = item.event_key ?? '';
    return key.startsWith('evidence-submitted:') && /^evidence-submitted:[A-Za-z0-9-]+$/.test(key)
      ? [{id: key.slice('evidence-submitted:'.length), created: item.created_at}] : [];
  });
  const events = ledger.events.filter(event => event.action === 'CITIZEN_EVIDENCE_ADDED');
  return <Card title={t('Recorded evidence references')} id="auditor-evidence">
    <p>{t('Evidence records are metadata only. File versions, individual integrity hashes and private downloads are unavailable to auditors.')}</p>
    <Badge tone={!ledger.events.length ? 'neutral' : ledger.chain_valid ? 'green' : 'red'}>
      {t(!ledger.events.length ? 'Unavailable' : ledger.chain_valid ? 'Local chain verified' : 'Local chain verification failed')}
    </Badge>
    {locked(row) ? <Alert>{t('Evidence references are withheld for protected cases.')}</Alert> :
      <Records name="Recorded evidence references" headers={['Evidence identifier', 'Grievance ID', 'Recorded event', 'Timestamp']}
        rows={references.map(item => ({id: item.id, cells: [item.id, row.grievance_id, t('Citizen evidence metadata recorded'), date(item.created)]}))}/>}
    <LedgerHead ledger={ledger}/>
    <p>{t('Local hash-chain verification covers recorded ledger entries. It provides no external notarization.')}</p>
    <Records name="Evidence audit events" headers={['Decision identifier', 'Actor role', 'Timestamp', 'Policy code']}
      rows={events.map(event => ({id: event.event_id, cells: [event.event_id, t(event.actor_role), date(event.at), event.rule ?? '—']}))}/>
  </Card>;
}
