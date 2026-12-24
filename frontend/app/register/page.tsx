'use client';

import {useDemo,citizenReturn} from '@/lib/use-demo';
import {useState} from 'react';
import Link from 'next/link';
import AuthFrame, {AccountError, NewPasswordFields, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import GeographicSelector from '@/components/geography/GeographicSelector';
import {Button, Field} from '@/components/design-system/Primitives';
import {registerCitizen, startSession} from '@/lib/account';
import {locationFields, type GeographicSelection} from '@/lib/geography';

export default function RegisterPage() {
  const {t, locale} = useAccountCopy();
  const demo=useDemo();
  const action = useAccountAction();
  const [residence, setResidence] = useState<GeographicSelection>({});
  return <AuthFrame title="Create citizen account" wide>
    <div className="v4-card account-stack">

      <p>{t('Citizen accounts are self-service. Staff accounts are provisioned by authorized administrators.')}</p>
      <form method="post" className="account-form" onSubmit={event => {
        event.preventDefault();
        const fields = new FormData(event.currentTarget);
        const password = String(fields.get('new_password'));
        if (password !== fields.get('confirmation')) return action.setError('Passwords must match.');
        if (residence.region && !residence.district) return action.setError('Choose a district or clear the residential location.');
        void action.run(async () => {
          const result = await registerCitizen({
            username: String(fields.get('username')).trim(), email: String(fields.get('email')).trim(), password,
            display_name: String(fields.get('display_name')).trim() || undefined,
            preferred_language: locale, ...locationFields(residence),
          });
          window.location.replace(citizenReturn(startSession(result, 'citizen')));
        });
      }}>
        {demo && <aside className="demo-box">
          <Button type="button" disabled={action.busy} onClick={event=>{
            const form=event.currentTarget.form;
            if(!form)return;
            const id='visitor-'+crypto.randomUUID().slice(0,10);
            for(const [name,value] of Object.entries({username:id,email:id+'@example.test',display_name:'Demo Citizen'})){
              const input=form.elements.namedItem(name);
              if(input instanceof HTMLInputElement && !input.value)input.value=value;
            }
            form.querySelector<HTMLInputElement>('input[name=new_password]')?.focus();
          }}>{{en:'Fill sample details',hi:'नमूना जानकारी भरें',mr:'नमुना माहिती भरा'}[locale]}</Button>
          <p>{{en:'Choose a new password. Create account saves a real demo account on this device’s local server.',hi:'नया पासवर्ड चुनें। खाता बनाने पर स्थानीय सर्वर पर डेमो खाता सहेजा जाएगा।',mr:'नवीन पासवर्ड निवडा. खाते तयार केल्यावर स्थानिक सर्व्हरवर प्रात्यक्षिक खाते जतन होईल.'}[locale]}</p>
        </aside>}
        <div className="account-grid">
          <Field label={t('Username')}><input name="username" required pattern="[A-Za-z0-9][A-Za-z0-9._\-]{2,63}" autoComplete="username" minLength={3} maxLength={64}/></Field>
          <Field label={t('Email')}><input name="email" required type="email" autoComplete="email" minLength={5} maxLength={128}/></Field>
        </div>
        <Field label={t('Full name (optional)')}><input name="display_name" autoComplete="name" maxLength={100}/></Field>
        <NewPasswordFields/>
        <GeographicSelector value={residence} onChange={setResidence} legend={t('Residential location (optional)')} disabled={action.busy} showReferences={false}/>
        <AccountError message={action.error}/>
        <Button type="submit" variant="primary" disabled={action.busy}>{t(action.busy ? 'Processing…' : 'Create account')}</Button>
      </form>
      <Link href="/login?portal=citizen">{t('Sign in')}</Link>
    </div>
  </AuthFrame>;
}
