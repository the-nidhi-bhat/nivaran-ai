'use client';

import {useCallback, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field, Table} from '@/components/design-system/Primitives';
import {caseDate} from './CommandQueue';
import {officerPost, officerRequest} from './command-api';
import {IntelligenceState, useIntelligenceAction} from './IntelligenceState';
import {notificationType, type NotificationFeed} from './intelligence-api';
import {useOfficerCopy} from './officer-copy';
import {useCommandData} from './use-command-data';

export default function NotificationsPanel({token, grievanceId, canOpen, onSelectCase, onExpired, onChanged}: {
  token: string; grievanceId?: string; canOpen: (id: string) => boolean; onSelectCase: (id: string) => void;
  onExpired: () => void; onChanged: () => void;
}) {
  const {t, locale} = useOfficerCopy();
  const [selectedOnly, setSelectedOnly] = useState(false);
  const [stage, setStage] = useState('');
  const [type, setType] = useState('');
  const [revision, setRevision] = useState(0);
  const {busy, feedback, run} = useIntelligenceAction(onExpired);
  const load = useCallback((signal: AbortSignal) => officerRequest<NotificationFeed>('/api/notifications', token, signal), [token, revision]);
  const result = useCommandData(load, onExpired);
  const items = result?.data?.notifications ?? [];
  const states = [...new Set(items.map(row => row.state).filter(Boolean))].sort();
  const types = [...new Set(items.map(notificationType))].sort();
  const filtered = items.filter(row => (!stage || row.state === stage) && (!type || notificationType(row) === type)
    && (!selectedOnly || !grievanceId || row.grievance_id === grievanceId));
  const retry = () => setRevision(value => value + 1);
  return <div id="notifications"><Card title={t('Officer notification records')} id="officer-notifications-heading">
    <p>{t('The displayed state comes from the local notification record. Acknowledgement is a staff action.')}</p>
    <div className="command-filters">
      <Field label={t('Notification type')}><select value={type} onChange={event => setType(event.target.value)}>
        <option value="">{t('All notification types')}</option>{types.map(value => <option key={value} value={value}>{t(value)}</option>)}
      </select></Field>
      <Field label={t('State')}><select value={stage} onChange={event => setStage(event.target.value)}>
        <option value="">{t('All statuses')}</option>{states.map(value => <option key={value} value={value}>{t(value)}</option>)}
      </select></Field>
      {grievanceId && <label><input type="checkbox" checked={selectedOnly} onChange={event => setSelectedOnly(event.target.checked)}/> {t('Selected grievance only')}</label>}
    </div>
    <Button onClick={retry}>{t('Refresh results')}</Button>
    {feedback && <Alert error={feedback.error}>{t(feedback.label)}</Alert>}
    {!result?.data ? <IntelligenceState result={result} retry={retry}/> : !filtered.length ?
      <EmptyState>{t('No notifications match the filters.')}</EmptyState> :
      <Table label={t('Notifications')}>
        <thead><tr>{['Notification type', 'Grievance ID', 'Created', 'Channel', 'State', 'Action'].map(label => <th scope="col" key={label}>{t(label)}</th>)}</tr></thead>
        <tbody>{filtered.map(row => <tr key={row.notification_id}>
          <td>{t(notificationType(row))}</td><td>{row.grievance_id}</td>
          <td>{caseDate(row.created_at, locale, true)}</td><td>{row.channel}</td>
          <td><Badge tone={row.state.toUpperCase() === 'ACKNOWLEDGED' ? 'green' : 'neutral'}>{t(row.state)}</Badge></td>
          <td><div className="operation-links">
            {canOpen(row.grievance_id) && <Button onClick={() => onSelectCase(row.grievance_id)}>{t('View')}</Button>}
            {row.channel === 'sla_rescue' && row.state.toUpperCase() === 'PENDING' && <Button disabled={busy}
              aria-label={`${t('Acknowledge')} · ${row.notification_id}`}
              onClick={() => void run(() => officerPost<{acknowledged: boolean}>(
                `/api/officer/notifications/${encodeURIComponent(row.notification_id)}/acknowledge`, token, {},
              ), () => {retry(); onChanged();})}>{t('Acknowledge')}</Button>}
          </div></td>
        </tr>)}</tbody>
      </Table>}
  </Card></div>;
}
