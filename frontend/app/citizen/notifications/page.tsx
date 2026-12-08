'use client';

import Link from 'next/link';
import {useCallback, useEffect, useMemo, useState} from 'react';
import CitizenShell from '@/components/citizen/CitizenShell';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import {useResource} from '@/components/account/use-resource';
import {Alert, Badge, Button, Card, EmptyState, Skeleton} from '@/components/design-system/Primitives';
import {ApiError} from '@/lib/api';
import {acknowledgeCitizenNotification, citizenRead, type CitizenNotification} from '@/lib/citizen-portal';

const PAGE_SIZE = 10;

function eventLabel(eventKey: string | undefined) {
  const key = eventKey?.split(':')[0] ?? '';
  switch (key) {
    case 'work-order-completed': return 'Officer recorded completion. Citizen verification requested.';
    case 'case-confirmed': return 'Grievance confirmed.';
    case 'evidence-submitted': return 'Supporting evidence recorded.';
    case 'dispute': return 'Citizen dispute recorded.';
    case 'partial_resolution': return 'Partial resolution reported.';
    case 'jurisdiction-resolved-by-citizen': return 'Incident location was resolved.';
    case 'resolution-citizen-confirmed': return 'Resolution confirmed by the citizen.';
    case 'resolution-human-review-required': return 'Human review is required.';
    case 'human-approved-resolution': return 'Resolution approved after review.';
    case 'corrective': return 'Corrective work opened.';
    default: return eventKey ? eventKey.replace(/[-_]/g, ' ') : 'Case update';
  }
}

function Notifications({token, expire}: {token: string; expire: () => void}) {
  const {t, date, number} = useCitizenPortalCopy();
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [actionFailed, setActionFailed] = useState(false);
  const [acknowledging, setAcknowledging] = useState('');
  const load = useCallback((signal: AbortSignal) => citizenRead<{notifications: CitizenNotification[]}>(
    token, '/api/notifications?channel=citizen_portal', signal,
  ), [token, retry]);
  const result = useResource(load);
  const unauthorized = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (unauthorized) expire();}, [unauthorized, expire]);

  const rows = useMemo(() => {
    const list = result?.data?.notifications ?? [];
    return [...list].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  }, [result?.data]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const visible = rows.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  return <>
    <header className="citizen-heading">
      <h1>{t('Notification center')}</h1>
      <p>{t('Authorized case updates recorded for this account. Delivery is local; no email or message is sent.')}</p>
    </header>

    <Card title={t('Notifications')} id="citizen-notifications">
      {actionFailed && <Alert error>{t('The service could not complete the request. Try again.')}</Alert>}
      {!result ? <Skeleton label={t('Loading results.')}/> : result.error ?
        <Alert error>{t(result.error instanceof ApiError && result.error.status === 403 ? 'You do not have access to this portal.' : 'The service could not complete the request. Try again.')}
          <Button onClick={() => setRetry(value => value + 1)}>{t('Retry')}</Button></Alert> :
        !visible.length ? <EmptyState>{t('No records found.')}</EmptyState> :
        <ul className="citizen-list">
          {visible.map(item => (
            <li key={item.notification_id}>
              <Badge tone={item.channel === 'citizen_portal' && item.state === 'PENDING' ? 'amber' : 'neutral'}>{t('Delivery')}: {item.state}</Badge>
              <span>{t(eventLabel(item.event_key))}</span>
              <Link href={`/track?case=${encodeURIComponent(item.grievance_id)}`}>{item.grievance_id}</Link>
              <span>{date(item.created_at)}</span>
              {item.channel === 'citizen_portal' && item.state === 'PENDING' && <Button disabled={Boolean(acknowledging)} onClick={() => {
                setActionFailed(false);
                setAcknowledging(item.notification_id);
                void acknowledgeCitizenNotification(token, item.notification_id)
                  .then(() => setRetry(value => value + 1))
                  .catch(error => {
                    if (error instanceof ApiError && error.status === 401) expire();
                    else setActionFailed(true);
                  })
                  .finally(() => setAcknowledging(''));
              }}>{t('Mark as read')}</Button>}
            </li>
          ))}
        </ul>}
      {pages > 1 && <div className="citizen-actions">
        <Button disabled={current <= 1} onClick={() => setPage(current - 1)}>{t('Previous')}</Button>
        <span role="status">{t('Page')} {number.format(current)} / {number.format(pages)}</span>
        <Button disabled={current >= pages} onClick={() => setPage(current + 1)}>{t('Next')}</Button>
      </div>}
      {rows.length > 0 && <p>{t('Acknowledgement is persisted to this account and does not approve or close a case.')}</p>}
    </Card>
  </>;
}

export default function CitizenNotificationsPage() {
  return <CitizenShell>{member => <Notifications token={member.token} expire={member.expire}/>}</CitizenShell>;
}
