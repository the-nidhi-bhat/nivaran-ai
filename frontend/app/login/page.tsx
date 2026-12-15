'use client';

import {useEffect, useState} from 'react';
import {localized, portals} from '../home-copy';
import Link from 'next/link';
import AuthFrame, {AccountError, PasswordField, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import {Button, Field} from '@/components/design-system/Primitives';
import {useDemo,citizenReturn} from '@/lib/use-demo';
import {API} from '@/lib/api';
import {signIn, startSession, type AccountRole} from '@/lib/account';

export default function LoginPage() {
  const {t, locale} = useAccountCopy();
  const [key,setKey] = useState<string|null>(null);
  const demo=useDemo();
  const [identifier,setIdentifier] = useState('');
  const names: Record<string,string> = {citizen:'demo-citizen',officer:'demo-officer',admin:'demo-regional-admin',auditor:'demo-auditor'};
  const l=(en:string,hi:string,mr:string)=>localized(locale,[en,hi,mr]);
  useEffect(() => {
    setKey(new URLSearchParams(window.location.search).get('portal'));
  }, []);
  const portal = portals.find(([id]) => id === key);
  const action = useAccountAction();
  return <AuthFrame title="Sign in">
    <div className="v4-card account-stack role-login">
      <Link href="/">{l('Back to home','मुखपृष्ठ पर जाएँ','मुख्य पानावर जा')}</Link>
      {!portal && <Link href="/portals">{l('Choose your portal','अपना पोर्टल चुनें','तुमचे पोर्टल निवडा')}</Link>}
      {portal && <div><strong>{localized(locale,portal[1])}</strong><p>{localized(locale,portal[2])}</p>
        <Link href="/portals">{localized(locale,['Change portal','पोर्टल बदलें','पोर्टल बदला'])}</Link></div>}
      {portal && key !== 'citizen' ? <p>{t('Citizen accounts are self-service. Staff accounts are provisioned by authorized administrators.')}</p> :
      <p>{t('Use your citizen account or credentials issued by your organization.')}</p>}
      {demo && portal && <aside className="demo-box">
        <p>{l('On the demo laptop, open Demo-Access.cmd and select this role.','डेमो लैपटॉप पर Demo-Access.cmd खोलें और यह भूमिका चुनें।','डेमो लॅपटॉपवर Demo-Access.cmd उघडा आणि ही भूमिका निवडा.')}</p>
        <strong>{l('Nanded demo','नांदेड डेमो','नांदेड डेमो')} · {names[portal[0]]}</strong>
        <p>{l('Use the password provided by your demo host. Only enter synthetic details.','प्रदर्शक से मिला पासवर्ड डालें। केवल काल्पनिक विवरण भरें।','प्रात्यक्षिक देणाऱ्याकडून मिळालेला पासवर्ड वापरा. फक्त काल्पनिक माहिती भरा.')}</p>
        <Button type="button" disabled={action.busy} onClick={event=>{
          setIdentifier(names[portal[0]]);
          const password=event.currentTarget.closest('.role-login')?.querySelector<HTMLInputElement>('input[name=password]');
          if(password){password.value='';password.focus();}
        }}>{l('Use demo username','डेमो उपयोगकर्ता नाम भरें','डेमो वापरकर्तानाव भरा')}</Button>
      </aside>}
      <form method="post" aria-busy={action.busy} className="account-form" onSubmit={event => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        void action.run(async () => {
          const response = await signIn(String(fields.get('identifier')).trim(), String(fields.get('password')));
          const expected:AccountRole|undefined = portal?.[0]==='admin'?'regional_admin':portal?.[0];
          if(expected && response.user.role!==expected) {
            await fetch(API+'/api/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+response.access_token},cache:'no-store'});
            action.setError('Choose the portal assigned to this account.');
            return;
          }
          const destination = startSession(response,expected);
          window.location.replace(response.user.role==='citizen'?citizenReturn(destination):destination);
        });
      }}>
        <Field label={t('Username or email')}><input name="identifier" value={identifier} onChange={event=>setIdentifier(event.target.value)} autoComplete="username" required minLength={3} maxLength={128}/></Field>
        <PasswordField label="Password" name="password" autoComplete="current-password" required maxLength={128}/>
        <AccountError message={action.error}/>
        <Button type="submit" variant="primary" disabled={action.busy}>{t(action.busy ? 'Processing…' : 'Sign in')}</Button>
      </form>
      <div className="account-links">{(!portal || key === 'citizen') && <Link href={key==='citizen'?'/register?next='+encodeURIComponent(citizenReturn('/citizen/dashboard')):'/register'}>{t('Create citizen account')}</Link>}<Link href="/account/recovery">{t('Forgot password?')}</Link><Link href="/account/security">{t('Account security')}</Link></div>
    </div>
  </AuthFrame>;
}
