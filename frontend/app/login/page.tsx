'use client';

import Link from 'next/link';
import AuthFrame, {AccountError, PasswordField, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import {Button, Field} from '@/components/design-system/Primitives';
import {signIn, startSession} from '@/lib/account';

export default function LoginPage() {
  const {t} = useAccountCopy();
  const action = useAccountAction();
  return <AuthFrame title="Sign in">
    <div className="v4-card account-stack">
      <p>{t('Use your citizen account or credentials issued by your organization.')}</p>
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
      <div className="account-links"><Link href="/register">{t('Create citizen account')}</Link><Link href="/account/recovery">{t('Forgot password?')}</Link><Link href="/account/security">{t('Account security')}</Link></div>
    </div>
  </AuthFrame>;
}
