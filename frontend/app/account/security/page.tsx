'use client';

import Link from 'next/link';
import {useCallback, useEffect, useState} from 'react';
import AccountGate from '@/components/account/AccountGate';
import AuthFrame, {AccountError, NewPasswordFields, PasswordField, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import {useResource} from '@/components/account/use-resource';
import {Alert, Button, Card, Skeleton} from '@/components/design-system/Primitives';
import {ApiError} from '@/lib/api';
import {changePassword, forgetSession, getSessions, issueRecovery, portalFor, readAccount, revokeSession, signOut, type Account} from '@/lib/account';

function Security({token, user, expire}: {token: string; user: Account; expire: () => void}) {
  const {t, locale} = useAccountCopy();
  const sessions = useAccountAction();
  const password = useAccountAction();
  const recovery = useAccountAction();
  const logout = useAccountAction();
  const [refresh, setRefresh] = useState(0);
  const [revoked, setRevoked] = useState(false);
  const [code, setCode] = useState<Awaited<ReturnType<typeof issueRecovery>>>();
  const load = useCallback((signal: AbortSignal) => getSessions(token, signal), [token, refresh]);
  const result = useResource(load);
  const unauthorized = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {if (unauthorized) expire();}, [expire, unauthorized]);
  function date(seconds: number) {
    return new Intl.DateTimeFormat(locale, {dateStyle: 'medium', timeStyle: 'short'}).format(seconds * 1000);
  }
  function signedOut() {
    forgetSession(token);
    window.location.replace('/login');
  }

  return <div className="account-stack">
    <div className="v4-card account-stack">
      <strong>{user.profile.display_name || user.username}</strong>
      <div className="account-links">
        <Link href={portalFor(user)}>{t('Go to my portal')}</Link>
        {user.role === 'regional_admin' && <Link href="/account/staff">{t('Staff provisioning')}</Link>}
        <Button disabled={logout.busy} onClick={() => void logout.run(async () => {await signOut(token); signedOut();})}>{t('Sign out')}</Button>
      </div>
      <AccountError message={logout.error}/>
    </div>
    <Card id="active-sessions" title={t('Active sessions')}>
      {!result ? <Skeleton label={t('Verifying session…')}/> : result.error ?
        <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={() => setRefresh(n => n + 1)}>{t('Retry')}</Button></Alert> :
        result.data?.sessions.length ? <ul className="account-sessions">{result.data.sessions.map((session, index) =>
          <li key={session.session_id}>
            <span>{t('Started')} {date(session.created_at)} · {t('Expires')} {date(session.expires_at)}</span>
            <Button disabled={sessions.busy} aria-label={t('Revoke session') + ' ' + new Intl.NumberFormat(locale).format(index + 1)}
              onClick={() => void sessions.run(async () => {
                setRevoked(false);
                await revokeSession(token, session.session_id);
                await readAccount(token);
                setRevoked(true);
                setRefresh(n => n + 1);
              }, error => {
                if (error instanceof ApiError && error.status === 401) expire();
                if (error instanceof ApiError && error.status === 404) setRefresh(n => n + 1);
              })}>{t('Revoke session')}</Button>
          </li>)}</ul> : <p>{t('No active sessions.')}</p>}
      {revoked && <Alert>{t('Session revoked.')}</Alert>}
      <AccountError message={sessions.error}/>
    </Card>
    <Card id="change-password" title={t('Change password')}>
      <form method="post" className="account-form" onSubmit={event => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        const next = String(fields.get('new_password'));
        if (next !== fields.get('confirmation')) return password.setError('Passwords must match.');
        void password.run(async () => {
          await changePassword(token, String(fields.get('password')), next);
          signedOut();
        });
      }}>
        <PasswordField label="Current password" name="password" autoComplete="current-password" required maxLength={128}/>
        <NewPasswordFields/>
        <AccountError message={password.error}/>
        <Button type="submit" variant="primary" disabled={password.busy}>{t('Change password')}</Button>
      </form>
    </Card>
    <Card id="create-recovery" title={t('Create recovery code')}>
      <form method="post" className="account-form" onSubmit={event => {
        event.preventDefault();
        const form = event.currentTarget;
        const fields = new FormData(form);
        void recovery.run(async () => {
          setCode(await issueRecovery(token, String(fields.get('password'))));
          form.reset();
        });
      }}>
        <PasswordField label="Current password" name="password" autoComplete="current-password" required maxLength={128}/>
        <AccountError message={recovery.error}/>
        <Button type="submit" disabled={recovery.busy}>{t('Create recovery code')}</Button>
      </form>
      {code && <div className="account-recovery-secret">
        <Alert>{t('Save this code somewhere private. Creating another code replaces it.')}</Alert>
        <code>{code.recovery_code}</code>
        <span>{t('Valid until')} {date(code.expires_at)}</span>
        <Button onClick={() => setCode(undefined)}>{t('Hide recovery code')}</Button>
      </div>}
    </Card>
  </div>;
}

export default function SecurityPage() {
  return <AuthFrame title="Account security" wide>
    <AccountGate>{(token, user, expire) => <Security key={user.user_id} token={token} user={user} expire={expire}/>}</AccountGate>
  </AuthFrame>;
}
