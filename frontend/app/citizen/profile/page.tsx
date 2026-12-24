'use client';

import Link from 'next/link';
import {useEffect, useRef, useState} from 'react';
import CitizenShell from '@/components/citizen/CitizenShell';
import {useCitizenPortalCopy} from '@/components/citizen/portal-copy';
import GeographicSelector from '@/components/geography/GeographicSelector';
import {Alert, Button, Card, Field} from '@/components/design-system/Primitives';
import {ApiError} from '@/lib/api';
import {accountRequest, signOut, type Account} from '@/lib/account';
import {getSessionToken} from '@/lib/auth';
import {locationFields, resolveGeography, searchGeography, type GeographicSelection} from '@/lib/geography';
import type {Locale} from '@/lib/i18n';

type Codes = Pick<Account['profile'], 'district_code' | 'subdistrict_code' | 'locality_code'>;

async function restoreResidence(value: Codes, signal: AbortSignal) {
  const level = value.locality_code ? 'locality' : value.subdistrict_code ? 'subdistrict' : 'district';
  const code = value.locality_code ?? value.subdistrict_code ?? value.district_code;
  if (!code) return {};
  const hits = await searchGeography(code, 1, signal);
  const hit = hits.items.find(item => item.entity_type === level && item.code === code);
  if (!hit) return {};
  const selected = await resolveGeography(hit, signal);
  if (selected.district?.code !== value.district_code ||
      (selected.subdistrict?.code ?? null) !== (value.subdistrict_code ?? null) ||
      (selected.locality?.code ?? null) !== (value.locality_code ?? null)) return {};
  return selected;
}

function Profile({token, user, expire}: {token: string; user: Account; expire: () => void}) {
  const {t} = useCitizenPortalCopy();
  const [account, setAccount] = useState(user);
  const [displayName, setDisplayName] = useState(user.profile.display_name ?? '');
  const [language, setLanguage] = useState<Locale>(user.profile.preferred_language ?? 'en');
  const [location, setLocation] = useState<GeographicSelection>({});
  const [touched, setTouched] = useState(false);
  const touchedRef = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(18000)]);
    void restoreResidence(account.profile, signal).then(value => {
      if (!controller.signal.aborted && !touchedRef.current) setLocation(value);
    }).catch(() => {});
    return () => controller.abort();
  }, [account.profile]);

  async function save() {
    setBusy(true);
    setError('');
    setNotice('');
    const body: Record<string, unknown> = {
      display_name: displayName.trim(),
      preferred_language: language,
    };
    if (touched) {
      const fields = locationFields(location);
      body.district_code = fields.district_code ?? null;
      body.subdistrict_code = fields.subdistrict_code ?? null;
      body.locality_code = fields.locality_code ?? null;
    }
    try {
      const result = await accountRequest<{user: Account}>('/me', {token, method: 'PATCH', body});
      setAccount(result.user);
      setDisplayName(result.user.profile.display_name ?? '');
      setLanguage(result.user.profile.preferred_language ?? 'en');
      setTouched(false);
      touchedRef.current = false;
      setNotice(t('Profile updated.'));
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) expire();
      else setError(caught instanceof ApiError ? caught.message : t('The service could not complete the request. Try again.'));
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    const session = getSessionToken();
    if (!session) return;
    try { await signOut(session); } finally { window.location.replace('/login'); }
  }

  return <>
    <header className="citizen-heading">
      <h1>{t('Profile and Settings')}</h1>
      <p>{t('Account details, registered residence, preferred language and security controls.')}</p>
    </header>

    <Card title={t('Citizen profile')} id="citizen-profile">
      <dl className="citizen-facts">
        <dt>{t('Username')}</dt><dd>{account.username}</dd>
        <dt>{t('Account ID')}</dt><dd>#{account.user_id}</dd>
        <dt>{t('Role')}</dt><dd>{account.role==='citizen'?t('Citizen'):account.role.replace('_', ' ')}</dd>
        <dt>{t('Registered residential location')}</dt><dd>
          {[location.district?.name, location.subdistrict?.name, location.locality?.name].filter(Boolean).join(' / ')
            || t('No residential location saved.')}
        </dd>
      </dl>
      <form method="post" className="citizen-form" noValidate onSubmit={event => {event.preventDefault(); void save();}}>
        <Field label={t('Display name')}>
          <input value={displayName} maxLength={100} onChange={event => setDisplayName(event.target.value)}/>
        </Field>
        <Field label={t('Preferred language')}>
          <select value={language} onChange={event => setLanguage(event.target.value as Locale)}>
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
            <option value="mr">मराठी</option>
          </select>
        </Field>
        <fieldset>
          <legend>{t('Registered residential location')}</legend>
          <GeographicSelector value={location} onChange={value => {setLocation(value); setTouched(true); touchedRef.current = true;}} legend={t('Registered residential location')} showReferences={false}/>
          <p>{t('Leave the residence unchanged by not selecting a new location. Clearing it removes the saved residence.')}</p>
        </fieldset>
        {error && <Alert error>{error}</Alert>}
        {notice && <Alert>{notice}</Alert>}
        <div className="citizen-actions">
          <Button type="submit" variant="primary" disabled={busy}>{busy ? t('Saving') : t('Save profile')}</Button>
          <Button disabled={busy} onClick={() => {setDisplayName(account.profile.display_name ?? ''); setLanguage(account.profile.preferred_language ?? 'en'); setTouched(false); touchedRef.current = false; setError(''); setNotice('');}}>{t('Reset')}</Button>
        </div>
      </form>
    </Card>

    <Card title={t('Account security')} id="citizen-security">
      <p>{t('Password management, active sessions and recovery codes are handled by the shared account-security controls.')}</p>
      <div className="citizen-actions">
        <Link className="v4-button v4-button--secondary" href="/account/security">{t('Password, sessions and recovery')}</Link>
        <Button disabled={busy} onClick={() => void logout()}>{t('Sign out')}</Button>
      </div>
    </Card>
  </>;
}

export default function CitizenProfilePage() {
  return <CitizenShell>{member => <Profile {...member}/>}</CitizenShell>;
}
