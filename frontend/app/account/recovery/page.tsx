'use client';

import {useState} from 'react';
import Link from 'next/link';
import AuthFrame, {AccountError, NewPasswordFields, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import {Alert, Button, Field} from '@/components/design-system/Primitives';
import {recoverPassword} from '@/lib/account';

export default function RecoveryPage() {
  const {t} = useAccountCopy();
  const action = useAccountAction();
  const [done, setDone] = useState(false);
  return <AuthFrame title="Account recovery">
    <div className="v4-card account-stack">
      {done ? <Alert>{t('Password updated. Sign in with the new password.')}</Alert> : <>
        <p>{t('Enter a recovery code saved from your account. Staff also need authorization from their provisioning administrator.')}</p>
        <form method="post" className="account-form" onSubmit={event => {
          event.preventDefault();
          const fields = new FormData(event.currentTarget);
          const password = String(fields.get('new_password'));
          if (password !== fields.get('confirmation')) return action.setError('Passwords must match.');
          void action.run(async () => {
            await recoverPassword(String(fields.get('recovery_code')).trim(), password);
            setDone(true);
          });
        }}>
          <Field label={t('Recovery code')}><input name="recovery_code" autoComplete="off" required minLength={16} maxLength={128}/></Field>
          <NewPasswordFields/>
          <AccountError message={action.error}/>
          <Button type="submit" variant="primary" disabled={action.busy}>{t(action.busy ? 'Processing…' : 'Reset password')}</Button>
        </form>
        <p>{t('Email and SMS recovery are unavailable. Contact your provisioning administrator for staff recovery assistance.')}</p>
      </>}
      <Link href="/login">{t('Sign in')}</Link>
    </div>
  </AuthFrame>;
}
