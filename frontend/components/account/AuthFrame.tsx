'use client';

import Link from 'next/link';
import {Eye, EyeOff, ShieldCheck} from 'lucide-react';
import {useId, useRef, useState, type ComponentProps, type ReactNode} from 'react';
import {Alert, Button, Field} from '@/components/design-system/Primitives';
import LanguageSwitcher from '@/components/citizen/LanguageSwitcher';
import {ApiError} from '@/lib/api';
import {useAccountCopy} from './copy';
import '@/components/design-system/v4.css';
import './account.css';

export default function AuthFrame({title, children, wide = false}: {title: string; children: ReactNode; wide?: boolean}) {
  const {t, locale, setLocale, easyMode, setEasyMode} = useAccountCopy();
  return <div className="v4 account-shell" lang={locale}>
    <a className="skip-content" href="#account-main">{locale === 'en' ? 'Skip to content' : locale === 'hi' ? 'मुख्य सामग्री पर जाएं' : 'मुख्य मजकुराकडे जा'}</a>
    <header>
      <div className="account-utility">
        <Button onClick={() => setEasyMode(!easyMode)} aria-pressed={easyMode}>{t('Accessibility')}</Button>
        <LanguageSwitcher value={locale} onChange={setLocale}/>
      </div>
      <nav className="account-nav" aria-label="NIVARAN AI">
        <Link href="/" className="account-brand"><ShieldCheck size={21} aria-hidden="true"/> NIVARAN AI</Link>
        <Link href="/help">{t('Help')}</Link>
      </nav>
    </header>
    <main id="account-main" className={`account-main${wide ? ' account-wide' : ''}`} tabIndex={-1}>
      <div className="account-heading">
        <small>{t('Hackathon prototype · VOX4RA')}</small>
        <h1>{t(title)}</h1>
      </div>
      {children}
    </main>
  </div>;
}

export function PasswordField({label, ...props}: Omit<ComponentProps<'input'>, 'type'> & {label: string}) {
  const {t} = useAccountCopy();
  const [visible, setVisible] = useState(false);
  return <div className="account-password">
    <Field label={t(label)}><input {...props} type={visible ? 'text' : 'password'}/></Field>
    <Button aria-label={t(visible ? 'Hide password' : 'Show password')} aria-pressed={visible} onClick={() => setVisible(!visible)}>
      {visible ? <EyeOff size={17} aria-hidden="true"/> : <Eye size={17} aria-hidden="true"/>}
    </Button>
  </div>;
}

export function accountError(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 401 || error.status === 403) return 'Invalid credentials or recovery code.';
    if (error.status === 409) return 'This username or email is already registered.';
    if (error.status === 422) return 'Check the entered fields and try again.';
    if (error.status === 429) return 'Too many attempts. Please try again later.';
  }
  return 'The service could not complete the request. Try again.';
}

export function useAccountAction() {
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function run(action: () => Promise<void>, onFailed?: (error: unknown) => string | void) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError('');
    try {await action();}
    catch (error) {setError(onFailed?.(error) || accountError(error));}
    finally {pending.current = false; setBusy(false);}
  }
  return {busy, error, setError, run};
}

export function AccountError({message}: {message: string}) {
  const {t} = useAccountCopy();
  return message ? <Alert error>{t(message)}</Alert> : null;
}


export function NewPasswordFields() {
  const {t} = useAccountCopy();
  const hint = useId();
  return <div className="account-stack">
    <div className="account-grid">
      <PasswordField label="New password" name="new_password" required minLength={12} maxLength={128} autoComplete="new-password" aria-describedby={hint}/>
      <PasswordField label="Confirm password" name="confirmation" required minLength={12} maxLength={128} autoComplete="new-password"/>
    </div>
    <small id={hint}>{t('Use 12–128 characters for the new password.')}</small>
  </div>;
}
