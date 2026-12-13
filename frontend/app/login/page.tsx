'use client';

import {useEffect, useState} from 'react';
import {localized, portals} from '../home-copy';
import Link from 'next/link';
import AuthFrame, {AccountError, PasswordField, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import {Button, Field} from '@/components/design-system/Primitives';
import {signIn, startSession} from '@/lib/account';

export default function LoginPage() {
  const {t, locale} = useAccountCopy();
  const [key,setKey] = useState<string|null>(null);
  useEffect(() => setKey(new URLSearchParams(window.location.search).get('portal')), []);
  const portal = portals.find(([id]) => id === key);
  const action = useAccountAction();
  return <AuthFrame title="Sign in">
    <div className="v4-card account-stack">
      {portal && <div><strong>{localized(locale,portal[1])}</strong><p>{localized(locale,portal[2])}</p>
        <Link href="/">{localized(locale,['Change portal','पोर्टल बदलें','पोर्टल बदला'])}</Link></div>}
      {portal && key !== 'citizen' ? <p>{t('Citizen accounts are self-service. Staff accounts are provisioned by authorized administrators.')}</p> :
      <p>{t('Use your citizen account or credentials issued by your organization.')}</p>}
      <form method="post" className="account-form" onSubmit={event => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        void action.run(async () => {
          const destination = startSession(await signIn(String(fields.get('identifier')).trim(), String(fields.get('password'))));
          window.location.replace(destination);
        });
      }}>
        <Field label={t('Username or email')}><input name="identifier" autoComplete="username" required minLength={3} maxLength={128}/></Field>
        <PasswordField label="Password" name="password" autoComplete="current-password" required maxLength={128}/>
        <AccountError message={action.error}/>
        <Button type="submit" variant="primary" disabled={action.busy}>{t(action.busy ? 'Processing…' : 'Sign in')}</Button>
      </form>
      <div className="account-links">{(!portal || key === 'citizen') && <Link href="/register">{t('Create citizen account')}</Link>}<Link href="/account/recovery">{t('Forgot password?')}</Link><Link href="/account/security">{t('Account security')}</Link></div>
    </div>
  </AuthFrame>;
}
