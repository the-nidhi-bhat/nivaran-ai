'use client';

import Link from 'next/link';
import {useCallback, useState} from 'react';
import AccountGate from '@/components/account/AccountGate';
import AuthFrame, {AccountError, NewPasswordFields, useAccountAction} from '@/components/account/AuthFrame';
import {useAccountCopy} from '@/components/account/copy';
import {useResource} from '@/components/account/use-resource';
import GeographicSelector from '@/components/geography/GeographicSelector';
import {Alert, Button, Card, Field, Skeleton} from '@/components/design-system/Primitives';
import {accountRequest, type Account, type AccountRole} from '@/lib/account';
import {ApiError, request, type Department} from '@/lib/api';
import {locationFields, type GeographicSelection} from '@/lib/geography';

const roles = {officer: 'Officer', regional_admin: 'Regional administrator', auditor: 'Auditor'} as const;
type StaffRole = Exclude<AccountRole, 'citizen'>;

function StaffForms({token, expire}: {token: string; expire: () => void}) {
  const {t, locale} = useAccountCopy();
  const provision = useAccountAction();
  const recovery = useAccountAction();
  const [role, setRole] = useState<StaffRole>('officer');
  const [scope, setScope] = useState<GeographicSelection>({});
  const [created, setCreated] = useState(false);
  const [authorized, setAuthorized] = useState(false);
  const [retry, setRetry] = useState(0);
  const load = useCallback((signal: AbortSignal) => request<Department[]>('/api/departments', {signal}), [retry]);
  const departments = useResource(role === 'officer' ? load : null);

  function failure(error: unknown) {
    if (error instanceof ApiError && error.status === 401) expire();
    if (error instanceof ApiError && error.status === 403) return 'This action exceeds your authorization.';
    if (error instanceof ApiError && error.status === 503) return 'Geographic reference data is unavailable.';
  }

  return <div className="account-stack">
    <div className="account-links"><Link href="/admin">{t('Go to my portal')}</Link><Link href="/account/security">{t('Account security')}</Link></div>
    <Card id="provision-staff" title={t('Create staff account')}>
      <p>{t('The server checks your delegated roles, jurisdictions and staff limit.')}</p>
      <form method="post" className="account-form" onSubmit={event => {
        event.preventDefault();
        const form = event.currentTarget;
        const fields = new FormData(form);
        const password = String(fields.get('new_password'));
        setCreated(false);
        if (password !== fields.get('confirmation')) return provision.setError('Passwords must match.');
        if (!scope.region) return provision.setError('Select an authorized jurisdiction.');
        const location = locationFields(scope);
        void provision.run(async () => {
          await accountRequest<{user: Account}>('/staff', {token, body: {
            username: String(fields.get('username')).trim(), email: String(fields.get('email')).trim(), password,
            preferred_language: locale, role,
            department_assignment: role === 'officer' ? String(fields.get('department')) : undefined,
            authorized_region_code: scope.region?.code, authorized_district_code: location.district_code,
            authorized_subdistrict_code: location.subdistrict_code, authorized_locality_code: location.locality_code,
            delegated_roles: role === 'regional_admin' ? fields.getAll('delegated_roles') : undefined,
            max_direct_staff: role === 'regional_admin' ? Number(fields.get('staff_limit')) : undefined,
          }});
          form.reset();
          setRole('officer');
          setScope({});
          setCreated(true);
        }, failure);
      }}>
        <div className="account-grid">
          <Field label={t('Username')}><input name="username" required pattern="[A-Za-z0-9][A-Za-z0-9._\-]{2,63}" minLength={3} maxLength={64}/></Field>
          <Field label={t('Email')}><input name="email" required type="email" minLength={5} maxLength={128}/></Field>
        </div>
        <NewPasswordFields/>
        <Field label={t('Staff role')}><select value={role} onChange={event => setRole(event.target.value as StaffRole)} disabled={provision.busy}>
          {Object.entries(roles).map(([value, label]) => <option value={value} key={value}>{t(label)}</option>)}
        </select></Field>
        {role === 'officer' && (departments?.data ?
          <Field label={t('Department')}><select name="department" required defaultValue="">
            <option value="">{t('Select a department')}</option>
            {departments.data.map(department => <option key={department.department_id} value={department.department_id}>{department.department_name}</option>)}
          </select></Field> : departments?.error ? <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={() => setRetry(n => n + 1)}>{t('Retry')}</Button></Alert> : <Skeleton label={t('Loading departments…')}/>)}
        {role === 'regional_admin' && <fieldset className="geo-selector">
          <legend>{t('Delegated roles')}</legend>
          {Object.entries(roles).map(([value, label]) => <label className="account-check" key={value}><input type="checkbox" name="delegated_roles" value={value}/>{t(label)}</label>)}
          <Field label={t('Direct staff limit')}><input name="staff_limit" type="number" min={0} max={100} defaultValue={0} required/></Field>
        </fieldset>}
        <GeographicSelector value={scope} onChange={setScope} legend={t('Authorized jurisdiction')} showReferences={false} disabled={provision.busy}/>
        <AccountError message={provision.error}/>
        {created && <Alert>{t('Staff account created. The staff member can now sign in.')}</Alert>}
        <Button variant="primary" type="submit" disabled={provision.busy || (role === 'officer' && !departments?.data?.length)}>{t('Create staff account')}</Button>
      </form>
    </Card>
    <Card id="authorize-recovery" title={t('Authorize staff recovery')}>
      <form method="post" className="account-form" onSubmit={event => {
        event.preventDefault();
        const form = event.currentTarget;
        const id = String(new FormData(form).get('user_id'));
        setAuthorized(false);
        void recovery.run(async () => {
          await accountRequest<{authorized: boolean}>(`/staff/${encodeURIComponent(id)}/authorize-recovery`, {token, method: 'POST'});
          form.reset();
          setAuthorized(true);
        }, error => error instanceof ApiError && error.status === 409 ? 'The staff member needs an active recovery code.' : failure(error));
      }}>
        <Field label={t('Staff user ID')}><input name="user_id" required inputMode="numeric" pattern="[1-9][0-9]*" maxLength={16}/></Field>
        <AccountError message={recovery.error}/>
        {authorized && <Alert>{t('Staff recovery authorized for 15 minutes.')}</Alert>}
        <Button type="submit" disabled={recovery.busy}>{t('Authorize staff recovery')}</Button>
      </form>
    </Card>
  </div>;
}

export default function StaffPage() {
  return <AuthFrame title="Staff provisioning" wide>
    <AccountGate role="regional_admin">{(token, user, expire) => <StaffForms key={user.user_id} token={token} expire={expire}/>}</AccountGate>
  </AuthFrame>;
}
