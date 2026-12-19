'use client';

import {serviceLabel} from '../shared/service-labels';
import {portalFetch} from '@/lib/api';
import {useCallback, useRef, useState, type ReactNode} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field, Skeleton} from '@/components/design-system/Primitives';
import {API, ApiError, type Department, type OfficerCase} from '@/lib/api';
import {caseCategory, caseDate, CaseStatus, protectedCase} from './CommandQueue';
import {officerRequest, type DecisionTrail, type OfficerUser, type QueuePage, type Workbench, type WorkbenchOrder} from './command-api';
import IncidentEvidenceCard from './IncidentEvidenceCard';
import PolicyDecisionCertificate, {operationalCode, safeOperationalNote} from './PolicyDecisionCertificate';
import {useOfficerCopy} from './officer-copy';
import {useCommandData} from './use-command-data';

export const operationalSections = ['case-detail', 'policy-certificate', 'human-review', 'work-orders', 'prooflock'];
type Result<T> = {data?: T; error?: unknown};
type Queue = Pick<QueuePage, 'cases' | 'work_orders'>;
type Action = {label: string; path: string; field?: string; min?: number; max?: number; body?: Record<string, string | object>; idempotent?: boolean};
const reviewStates = ['HUMAN_REVIEW', 'REOPENED', 'PARTIALLY_RESOLVED'];
const completable = ['ASSIGNED', 'REOPENED', 'HUMAN_REVIEW', 'AWAITING_CITIZEN'];
const evidenceTypes = ['text', 'photo', 'document', 'audio', 'other'];

const pendingCases = new Set<string>();

function Evidence({items, restricted}: {items: Workbench['completion_evidence']; restricted: boolean}) {
  const {t, locale} = useOfficerCopy();
  return items.length ? <ul className="operation-records">{items.map(item => <li key={item.evidence_id}>
    <strong>{t(item.evidence_type)}</strong> · {caseDate(item.created_at, locale, true)}
    <p>{restricted ? t('Withheld') : item.caption}</p>
  </li>)}</ul> : <EmptyState>{t('No completion evidence recorded.')}</EmptyState>;
}

function OperationalForm({action, busy, run}: {action: Action; busy: boolean; run: (action: Action, body: Record<string, string | object>) => Promise<boolean>}) {
  const {t} = useOfficerCopy();
  const [value, setValue] = useState('');
  const [evidenceType, setEvidenceType] = useState('text');
  const attempt = useRef<{payload: string; key: string} | undefined>(undefined);
  const text = value.trim();
  return <form method="post" className="operation-form" onSubmit={async event => {
    event.preventDefault();
    const body = {...action.body};
    if (action.field) {
      if (text.length < (action.min ?? 1)) return;
      body[action.field] = text;
    }
    if (action.field === 'caption') body.evidence_type = evidenceType;
    if (action.idempotent) {
      const payload = JSON.stringify(body);
      if (attempt.current?.payload !== payload) attempt.current = {payload, key: crypto.randomUUID()};
      body.idempotency_key = attempt.current.key;
    }
    if (await run(action, body)) {
      setValue('');
      attempt.current = undefined;
    }
  }}>
    {action.field === 'caption' && <Field label={t('Evidence type')}><select value={evidenceType} disabled={busy} onChange={event => setEvidenceType(event.target.value)}>
      {evidenceTypes.map(type => <option key={type} value={type}>{t(type)}</option>)}
    </select></Field>}
    {action.field && <Field label={t(action.field === 'caption' ? 'Evidence caption' : action.field === 'completion_note' ? 'Completion note' : action.field === 'action' ? 'Corrective instructions' : 'Reason')}>
      <textarea value={value} onChange={event => setValue(event.target.value)} required minLength={action.min} maxLength={action.max} disabled={busy} rows={2}/>
    </Field>}
    <Button variant={action.field === 'completion_note' ? 'primary' : 'secondary'} type="submit"
      disabled={busy || Boolean(action.field && text.length < (action.min ?? 1))}>{t(action.label)}</Button>
  </form>;
}

export default function OperationalWorkspace({section, token, user, list, selected, detail, departments, jurisdiction, revision, onSelect, onSection, onExpired, onChanged, onRetry, onListRetry}: {
  section: string; token: string; user: OfficerUser; list?: Result<Queue>; selected?: OfficerCase; detail?: Result<Workbench>;
  departments?: Department[]; jurisdiction?: string; revision: number; onSelect: (record: OfficerCase) => void;
  onSection: (section: string) => void; onExpired: () => void; onChanged: () => void; onRetry: () => void; onListRetry: () => void;
}) {
  const {t, locale} = useOfficerCopy();
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const [message, setMessage] = useState<{caseId?: string; error: boolean; label: string; types?: string[]}>();
  const [eventId, setEventId] = useState('');
  const [orderChoice, setOrderChoice] = useState<{gid: string; id: string}>();
  const [trustRetry, setTrustRetry] = useState(0);
  const gid = selected?.grievance_id;
  const loadTrust = useCallback((signal: AbortSignal) => officerRequest<DecisionTrail>(`/api/trust/cases/${encodeURIComponent(gid!)}`, token, signal),
    [gid, token, revision, trustRetry]);
  const trust = useCommandData(gid && ['policy-certificate', 'prooflock', 'work-orders'].includes(section) ? loadTrust : null, onExpired);
  const workbench = detail?.data;
  const restricted = Boolean(workbench?.protected || (selected && protectedCase(selected)));
  const currentOrders = workbench?.work_orders ?? [];
  const latest = currentOrders.at(-1);
  const order = section === 'work-orders' && orderChoice?.gid === gid
    ? currentOrders.find(item => item.work_order_id === orderChoice?.id) ?? latest : latest;
  const department = (id?: string | null) => serviceLabel(departments?.find(item => item.department_id === id)?.department_name ?? id ?? '—',locale);
  const assignee = (value?: number | null) => value === user.user_id ? user.profile.display_name || user.username
    : value == null ? t('Unassigned') : `${t('Officer ID')} ${value}`;
  const casePath = `/api/officer/grievances/${encodeURIComponent(gid ?? '')}`;
  const orderPath = `/api/officer/work-orders/${encodeURIComponent(order?.work_order_id ?? '')}`;
  const audit = workbench?.trust_trail ?? [];
  const proof = trust?.data?.chain_valid && latest && trust?.data.events.find(event =>
    event.work_order_id === latest.work_order_id && (
      (event.actor_role === 'POLICY_ENGINE' && event.action === 'AUTO_CLOSE' && event.rule === 'PROOFLOCK_PASSED') ||
      (event.human_review && event.action === 'HUMAN_APPROVED_CLOSURE' && event.rule === 'VERIFIED_PROTECTED_RESOLUTION')
    ));
  const needsProtectedDecision = Boolean(restricted && workbench?.status === 'HUMAN_REVIEW' && latest?.state === 'COMPLETED' &&
    latest.officer_verified && !workbench.review_status.open_dispute && trust?.data?.chain_valid && trust?.data.events.some(event =>
      event.work_order_id === latest.work_order_id && event.actor_role === 'POLICY_ENGINE' &&
      event.action === 'AUTO_CLOSE_DENIED' && ['SENSITIVE_HUMAN_ONLY', 'IDENTITY_PROTECTED_HUMAN'].includes(event.rule ?? '') &&
      Date.parse(event.at) >= Date.parse(latest.completed_at ?? '')));
  const canReview = Boolean(workbench && (reviewStates.includes(workbench.status) || (workbench.status === 'ASSIGNED' && workbench.policy.human_review_required)));
  const canUseOrder = Boolean(order && workbench && order.work_order_id === latest?.work_order_id &&
    order.state !== 'COMPLETED' && completable.includes(workbench.status) &&
    (user.role === 'regional_admin' || order.assigned_to_user_id == null || order.assigned_to_user_id === user.user_id));
  const canComplete = canUseOrder && !workbench?.review_status.open_dispute;

  async function run(action: Action, body: Record<string, string | object> | FormData) {
    if (lock.current || !gid) return false;
    const key = `${user.user_id}:${gid}`;
    if (pendingCases.has(key)) {
      setMessage({caseId: gid, error: true, label: 'An action for this grievance is already pending.'});
      return false;
    }
    pendingCases.add(key);
    lock.current = true;
    setBusy(true);
    setMessage(undefined);
    try {
      const response = await portalFetch(API + action.path, {method: 'POST', cache: 'no-store', headers: {
        Authorization: `Bearer ${token}`, ...(body instanceof FormData ? {} : {'Content-Type': 'application/json'}),
      }, body: body instanceof FormData ? body : JSON.stringify(body), signal: AbortSignal.timeout(30000)});
      if (!response.ok) {
        const data = (await response.json().catch(() => null))?.detail;
        const types = data?.reason === 'missing_current_order_evidence' && Array.isArray(data.types)
          ? data.types.filter((item: unknown) => typeof item === 'string' && (evidenceTypes.includes(item) || item === 'private_audio')) as string[] : undefined;
        if (response.status === 401) onExpired();
        setMessage({caseId: gid, error: true, types, label: types?.length ? 'Required evidence is missing' :
          response.status === 403 ? 'This action is outside your authorization.' :
          response.status === 409 ? 'The case changed or a policy requirement blocked the action. Refresh and review its current state.' :
          'The server did not accept the action.'});
        return false;
      }
      setMessage({caseId: gid, error: false, label: 'Action acknowledged by server.'});
      onChanged();
      return true;
    } catch {
      setMessage({caseId: gid, error: true, label: 'Action outcome unavailable. Refresh the case before retrying.'});
      return false;
    } finally {
      pendingCases.delete(key);
      lock.current = false;
      setBusy(false);
    }
  }

  const form = (action: Action) => <OperationalForm key={action.label + action.path} action={action} busy={busy} run={run}/>;
  const error = (value: unknown, retry: () => void) => <Alert error>{t(value instanceof ApiError && value.status === 403
    ? 'This case is outside your authorization.' : 'Case details could not be loaded.')} <Button onClick={retry}>{t('Retry')}</Button></Alert>;
  const activeMessage = message?.caseId === gid ? message : undefined;
  const visibleCases = list?.data?.cases.filter(item => section === 'human-review'
    ? reviewStates.includes(item.status) || item.grievance_id === gid
    : section === 'work-orders' ? list.data!.work_orders.some(itemOrder => itemOrder.grievance_id === item.grievance_id) || item.grievance_id === gid
    : true);
  const casePicker = <div className="operation-picker">
    {list?.error ? error(list.error, onListRetry) : !list ? <Skeleton label={t('Loading grievances…')}/> :
      <Field label={t('Select grievance')}><select value={gid ?? ''} disabled={busy} onChange={event => {
        const record = visibleCases?.find(item => item.grievance_id === event.target.value);
        if (record) onSelect(record);
      }}>
        <option value="" disabled>{t('Select a grievance to view its details.')}</option>
        {visibleCases?.map(item => <option key={item.grievance_id} value={item.grievance_id}>
          {item.grievance_id} · {caseCategory(item, locale)}
        </option>)}
      </select></Field>}
  </div>;

  function renderOrderDetails(item: WorkbenchOrder): ReactNode {
    const saved = restricted ? null : list?.data?.work_orders.find(member => member.work_order_id === item.work_order_id);
    const correction = trust?.data?.chain_valid && trust.data.events.find(event => event.work_order_id === item.work_order_id &&
      ['CORRECTIVE_ACTION_CREATED', 'CORRECTIVE_WORK_ORDER'].includes(event.action));
    const instruction = !restricted && correction && correction.action === 'CORRECTIVE_ACTION_CREATED'
      ? audit.find(event => event.action === correction.action && event.created_at === correction.at)?.reason : undefined;
    return <>
      {correction && <Badge tone="amber">{t('Corrective work order')}</Badge>}
      <dl className="command-facts operation-facts">
        <dt>{t('Work order')}</dt><dd>{item.work_order_id}</dd>
        <dt>{t('Grievance ID')}</dt><dd>{gid}</dd>
        <dt>{t('Department')}</dt><dd>{department(item.department_id)}</dd>
        <dt>{t('Assigned officer')}</dt><dd>{restricted ? t('Withheld') : assignee(item.assigned_to_user_id)}</dd>
        <dt>{t('Status')}</dt><dd><Badge>{t(operationalCode(item.state))}</Badge></dd>
        <dt>{t('SLA deadline')}</dt><dd>{caseDate(selected?.due_at, locale, true)}</dd>
        <dt>{t('Created')}</dt><dd>{caseDate(item.created_at, locale, true)}</dd>
        <dt>{t('Completed')}</dt><dd>{caseDate(item.completed_at, locale, true)}</dd>
        {instruction && <><dt>{t('Corrective instructions')}</dt><dd>{safeOperationalNote(instruction)}</dd></>}
        {saved?.completion_note && <><dt>{t('Completion note')}</dt><dd>{safeOperationalNote(saved.completion_note)}</dd></>}
      </dl>
      <h3>{t('Completion evidence')}</h3>
      <Evidence items={workbench!.completion_evidence.filter(evidence => evidence.work_order_id === item.work_order_id)} restricted={restricted}/>
    </>;
  }

  let content: ReactNode;
  if (!selected) content = <EmptyState>{t('Select a grievance to view its details.')}</EmptyState>;
  else if (!detail) content = <Skeleton label={t('Loading case details…')}/>;
  else if (detail.error || !workbench || workbench.grievance_id !== gid) content = error(detail.error, onRetry);
  else if (section === 'case-detail' || section === 'human-review') {
    const reviewing = section === 'human-review';
    content = <>
      <Card title={t('Grievance details')} id="operational-grievance">
        <div className="operation-flags"><strong>{gid}</strong><CaseStatus status={workbench.status}/>{restricted && <Badge tone="amber">{t('Protected')}</Badge>}</div>
        <dl className="command-facts operation-facts">
          <dt>{t('Category')}</dt><dd>{caseCategory(selected, locale)}</dd>
          <dt>{t('Department')}</dt><dd>{department(workbench.department_id)}</dd>
          <dt>{t('Authorized jurisdiction')}</dt><dd>{jurisdiction || '—'}</dd>
          <dt>{t('Incident locality')}</dt><dd>{restricted ? t('Withheld') : workbench.broad_location || '—'}</dd>
          <dt>{t('Assigned officer')}</dt><dd>{restricted ? t('Withheld') : assignee(latest?.assigned_to_user_id)}</dd>
          <dt>{t('Submitted')}</dt><dd>{caseDate(selected.created_at, locale, true)}</dd>
          <dt>{t('SLA deadline')}</dt><dd>{caseDate(selected.due_at, locale, true)}</dd>
        </dl>
        <h3>{t(workbench.status === 'DRAFT' ? 'Complaint summary' : 'Citizen-confirmed complaint summary')}</h3>
        <p>{restricted ? t('Protected details are withheld.') : workbench.description_redacted || '—'}</p>
        <div className="operation-links">
          {(['policy-certificate', 'human-review', 'work-orders', 'prooflock'] as const).filter(id => id !== section).map(id =>
            <Button key={id} disabled={busy} onClick={() => onSection(id)}>{t({
              'policy-certificate': 'Policy Decision Certificate', 'human-review': 'Human review', 'work-orders': 'Work Orders', prooflock: 'ProofLock 2.0',
            }[id])}</Button>)}
        </div>
      </Card>
      <Card title={t('Policy and human review')} id="operational-policy">
        {workbench.policy.human_review_required && <p>{t('Human review is required.')}</p>}
        {(workbench.review_status.open_dispute || workbench.status === 'REOPENED') && <Badge tone="red">{t('Disputed')}</Badge>}
        {workbench.status === 'PARTIALLY_RESOLVED' && <Badge tone="amber">{t('Partially resolved')}</Badge>}
        <p>{t(workbench.policy.auto_resolution_allowed && !restricted ? 'Automatic closure is conditional on ProofLock validation.' : 'Automatic closure is restricted.')}</p>
        {workbench.policy.reasons.length > 0 && <ul className="operation-records">{workbench.policy.reasons.map(reason => <li key={reason}>{t(operationalCode(reason))}</li>)}</ul>}
        {!restricted && workbench.policy.policy_note && <p>{workbench.policy.policy_note}</p>}
        {workbench.review_status.latest_decision && <p>{t('Latest human decision')} · {t(operationalCode(workbench.review_status.latest_decision))}</p>}
      </Card>
      <Card title={t('AI advisory only')} id="operational-advisory">
        <p>{t('AI advisory has no workflow authority.')}</p>
        {workbench.ai_advisory.candidate_category_id && <p>{t('Suggested category')} · {workbench.ai_advisory.candidate_category_id}</p>}
        {workbench.ai_advisory.candidate_category_id && workbench.ai_advisory.candidate_confidence != null &&
          <p>{t('Advisory score')} · {new Intl.NumberFormat(locale, {maximumFractionDigits: 4}).format(workbench.ai_advisory.candidate_confidence)}</p>}
        {workbench.ai_advisory.source_mode && <p>{t(operationalCode(workbench.ai_advisory.source_mode))}</p>}
        {workbench.ai_advisory.abstention_reason && <p>{t(operationalCode(workbench.ai_advisory.abstention_reason))}</p>}
        {!restricted && Boolean(workbench.case_memory.supporting_cases?.length) && <>
          <h3>{t('Case memory')}</h3>
          <ul className="operation-records">{workbench.case_memory.supporting_cases?.map(item =>
            <li key={item.historical_grievance_id}>{item.historical_grievance_id} · {item.category_id}{item.basis && <p>{safeOperationalNote(item.basis)}</p>}</li>)}</ul>
        </>}
      </Card>
      {reviewing && <Card title={t('Human decisions')} id="operational-review-actions">
        {canReview ? <ReviewForm key={gid} path={casePath + '/review'} reviewer={user.username} busy={busy} run={run}/> :
          <EmptyState>{t('No human review decision is available for the current state.')}</EmptyState>}
        {workbench.review_status.open_dispute && (user.role === 'regional_admin' || restricted) && form({
          label: 'Clear recorded dispute', path: '/api/agent/run', body: {action: 'clear_dispute', payload: {grievance_id: gid}},
        })}
      </Card>}
      <Card title={t('Completion evidence')} id="operational-evidence"><Evidence items={workbench.completion_evidence} restricted={restricted}/></Card>
      {!reviewing && <div className="officer-page command-tools">
        <IncidentEvidenceCard adminKey={token} grievanceId={gid} cases={list?.data?.cases.filter(record => !protectedCase(record)) ?? []}
          onExpired={onExpired} onChanged={onChanged} departmentName={department} onSelectCase={id => {
            const record = list?.data?.cases.find(item => item.grievance_id === id);
            if (record) onSelect(record);
          }}/>
      </div>}
    </>;
  } else if (section === 'policy-certificate') {
    const events = trust?.data?.events ?? [];
    const event = events.find(item => item.event_id === eventId) ?? [...events].reverse().find(item => item.rule != null) ?? events.at(-1);
    content = !trust ? <Skeleton label={t('Loading case details…')}/> : trust.error
      ? error(trust?.error, () => setTrustRetry(value => value + 1))
      : event ? <>
        <Field label={t('Recorded decision')}><select value={event.event_id} onChange={change => setEventId(change.target.value)}>
          {[...events].reverse().map(item => <option key={item.event_id} value={item.event_id}>
            {t(operationalCode(item.action))} · {caseDate(item.at, locale, true)}
          </option>)}
        </select></Field>
        <PolicyDecisionCertificate event={event} workbench={workbench} department={department(workbench.department_id)}
          jurisdiction={jurisdiction} chainValid={Boolean(trust?.data?.chain_valid)} availableActions={[
            ...(canReview ? ['Record human decision'] : []),
            ...(canUseOrder ? ['Record evidence metadata'] : []),
            ...(canComplete ? ['Record completion assertion'] : []),
            ...(needsProtectedDecision ? ['Approve protected closure'] : []),
          ]}/>
      </> : <EmptyState>{t('No decision certificate is available.')}</EmptyState>;
  } else {
    const prooflock = section === 'prooflock';
    const stage = workbench.status === 'CLOSED' ? (proof ? 'Citizen-verified resolution' : 'Closed · verification record unavailable')
      : workbench.review_status.open_dispute || workbench.status === 'REOPENED' ? 'Disputed resolution'
      : workbench.status === 'PARTIALLY_RESOLVED' ? 'Partially resolved'
      : needsProtectedDecision ? 'Protected resolution pending human approval'
      : workbench.status === 'AWAITING_CITIZEN' ? 'Awaiting citizen verification'
      : latest?.state === 'COMPLETED' && latest.officer_verified ? 'Completion assertion recorded'
      : latest?.assigned_to_user_id != null ? 'In progress' : latest ? 'Work assigned' : 'No work order';
    const corrective = reviewStates.slice(1).includes(workbench.status) && !workbench.review_status.open_dispute;
    content = <>
      {prooflock && <Card title={t('Citizen verification')} id="prooflock-status">
        <div className="operation-flags"><strong>{gid}</strong><CaseStatus status={workbench.status}/><Badge tone={proof ? 'green' : 'amber'}>{t(stage)}</Badge></div>
        {proof && <p>{caseDate(proof.at, locale, true)} · {proof.rule}</p>}
        {Boolean(trust?.error) && error(trust?.error, () => setTrustRetry(value => value + 1))}
        <p>{t('Officer completion is a work assertion. Citizen verification is recorded separately.')}</p>
        {needsProtectedDecision && latest && form({label: 'Approve protected closure', path: casePath + '/approve-verified-resolution',
          field: 'reason', min: 10, max: 500, body: {work_order_id: latest.work_order_id}})}
        {workbench.review_status.open_dispute && <Button onClick={() => onSection('human-review')} disabled={busy}>{t('Human review')}</Button>}
        {corrective && form({label: 'Open corrective action', path: casePath + '/corrective-actions',
          field: 'action', min: 10, max: 1000, idempotent: true})}
      </Card>}
      <Card title={t(prooflock ? 'Current work order' : 'Work order details')} id="operational-work-order">
        {currentOrders.length > 0 && !prooflock && <ul className="operation-records" aria-label={t('Select work order')}>
          {[...currentOrders].reverse().map(item => <li key={item.work_order_id}><Button disabled={busy} aria-pressed={item.work_order_id === order?.work_order_id}
            onClick={() => setOrderChoice({gid: workbench.grievance_id, id: item.work_order_id})}>
            {item.work_order_id} · {t(operationalCode(item.state))} · {caseDate(item.created_at, locale)}
          </Button></li>)}
        </ul>}
        {order ? renderOrderDetails(order) : <EmptyState>{t('No work order')}</EmptyState>}
        {canUseOrder && user.role === 'officer' && order?.assigned_to_user_id == null &&
          form({label: 'Claim work order', path: orderPath + '/claim'})}
        {canUseOrder && form({label: 'Record evidence metadata', path: orderPath + '/evidence',
          field: 'caption', min: 1, max: 1000, idempotent: true})}
        {canUseOrder && order && <form method="post" key={order.work_order_id} onSubmit={async event => {
          event.preventDefault();
          const formElement = event.currentTarget;
          const path = '/api/private-evidence/cases/' + encodeURIComponent(workbench.grievance_id)
            + '?work_order_id=' + encodeURIComponent(order.work_order_id);
          if (await run({label: 'Upload resolution evidence', path}, new FormData(formElement))) formElement.reset();
        }}>
          <Field label={t('Resolution evidence file')}><input type="file" name="file" required disabled={busy}
            accept="image/png,image/jpeg,application/pdf,audio/wav"/></Field>
          <Button type="submit" disabled={busy}>{t('Upload resolution evidence')}</Button>
        </form>}
        {canComplete && form({label: 'Record completion assertion', path: orderPath + '/complete', field: 'completion_note', min: 15, max: 2000})}
        {workbench.review_status.open_dispute && <Alert>{t('An open dispute blocks completion.')}</Alert>}
      </Card>
      {!prooflock && <Card title={t('Assignment history')} id="operational-assignments">
        {workbench.assignment_history.length ? <ul className="operation-records">{workbench.assignment_history.map((event, index) =>
          <li key={event.created_at + index}>{caseDate(event.created_at, locale, true)} · {department(event.department_id)} ·
            {' '}{restricted ? t('Withheld') : assignee(event.assignee_user_id)}
            {!restricted && event.reason && <p>{safeOperationalNote(event.reason)}</p>}
          </li>)}</ul> : <EmptyState>{t('No assignment changes recorded.')}</EmptyState>}
      </Card>}
    </>;
  }

  const viewId = section === 'case-detail' ? 'case-detail' : section === 'human-review' ? 'human-review'
    : section === 'work-orders' ? 'work-orders' : `operational-${section}`;
  return <div id={viewId} className="operational-workspace" aria-busy={busy}>
    {casePicker}
    {activeMessage && <Alert error={activeMessage.error}>{t(activeMessage.label)}
      {activeMessage.types?.length ? ` · ${activeMessage.types.map(type => t(type)).join(', ')}` : ''}
      {activeMessage.error && <Button onClick={onChanged}>{t('Refresh workspace')}</Button>}
    </Alert>}
    {content}
    {workbench && section !== 'policy-certificate' && <Card title={t('Status timeline')} id="operational-timeline">
      {audit.length ? <ol className="operation-records">{audit.map((event, index) =>
        <li key={event.created_at + event.action + index}><strong>{t(operationalCode(event.action))}</strong> · {caseDate(event.created_at, locale, true)}
          {event.rule_code && <div>{event.rule_code}</div>}
          {!restricted && event.reason && <p>{safeOperationalNote(event.reason)}</p>}
        </li>)}</ol> : <EmptyState>{t('No status events recorded.')}</EmptyState>}
    </Card>}
  </div>;
}

function ReviewForm({path, reviewer, busy, run}: {
  path: string; reviewer: string; busy: boolean; run: (action: Action, body: Record<string, string | object>) => Promise<boolean>;
}) {
  const {t} = useOfficerCopy();
  const [decision, setDecision] = useState('approve');
  return <>
    <Field label={t('Human decision')}><select value={decision} disabled={busy} onChange={event => setDecision(event.target.value)}>
      <option value="approve">{t('Approve review')}</option>
      <option value="reject">{t('Reject review')}</option>
      <option value="escalate">{t('Escalate review')}</option>
    </select></Field>
    <OperationalForm action={{label: 'Record human decision', path, field: 'reason', min: 5, max: 1000,
      body: {decision, reviewer}}} busy={busy} run={run}/>
  </>;
}
