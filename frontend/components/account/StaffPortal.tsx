'use client';

import Link from 'next/link';
import {useCallback, useEffect, useState} from 'react';
import AccountGate from './AccountGate';
import AuthFrame, {AccountError, useAccountAction} from './AuthFrame';
import {useAccountCopy} from './copy';
import {useResource} from './use-resource';
import {Alert, Button, Skeleton} from '@/components/design-system/Primitives';
import {ApiError, request} from '@/lib/api';
import {signOut} from '@/lib/account';

const portals = {
  regional_admin: {title: 'Regional administrator governance', route: '/api/admin/dashboard'},
  auditor: {title: 'Auditor workspace', route: '/api/auditor/dashboard'},
} as const;

function Dashboard({role, token, expire}: {role: keyof typeof portals; token: string; expire: () => void}) {
  const {t} = useAccountCopy();
  const logout = useAccountAction();
  const [revision, setRevision] = useState(0);
  const load = useCallback((signal: AbortSignal) => request<Record<string, unknown>>(portals[role].route, {
    signal, headers: {Authorization: `Bearer ${token}`},
  }), [role, token, revision]);
  const result = useResource(load);
  const unauthorized = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (unauthorized) expire();}, [unauthorized, expire]);
  return <div className="v4-card account-stack">
    <div className="account-links">
      <Link href="/account/security">{t('Account security')}</Link>
      {role === 'regional_admin' && <Link href="/account/staff">{t('Staff provisioning')}</Link>}
      <Button disabled={logout.busy} onClick={() => void logout.run(async () => {
        await signOut(token);
        window.location.replace('/login');
      })}>{t('Sign out')}</Button>
    </div>
    <AccountError message={logout.error}/>
    <Button onClick={() => setRevision(n => n + 1)}>{t('Refresh dashboard')}</Button>
    {!result ? <Skeleton label={t('Loading dashboard…')}/> : result.error ?
      <Alert error>{t(result.error instanceof ApiError && result.error.status === 403 ?
        'You do not have access to this portal.' : 'The service could not complete the request. Try again.')}</Alert> :
      <pre className="account-dashboard-data">{JSON.stringify(result.data, null, 2)}</pre>}
  </div>;
}

export default function StaffPortal({role}: {role: keyof typeof portals}) {
  return <AuthFrame title={portals[role].title} wide>
    <AccountGate role={role}>{(token, user, expire) => <Dashboard key={user.user_id} role={role} token={token} expire={expire}/>}</AccountGate>
  </AuthFrame>;
}
