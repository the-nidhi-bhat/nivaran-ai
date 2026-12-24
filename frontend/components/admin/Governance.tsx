'use client';

import Link from 'next/link';
import {useState} from 'react';
import GeographicSelector from '@/components/geography/GeographicSelector';
import {Alert, Badge, Button, Card, Field} from '@/components/design-system/Primitives';
import type {GeographicSelection} from '@/lib/geography';
import {scopeText, selectedScope, withinScope, type Catalogue, type Directory, type ServiceArea, type Staff} from './api';
import {Data, Feedback, Reason, Records, useAdmin, useAdminData, useAdminWrite, useFormat} from './shared';
import {useAdminCopy} from './copy';
import {useRegionalOrders} from './Overview';

const roles = ['officer', 'regional_admin', 'auditor'];
const priorities = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'];

function StaffActions({staff}: {staff: Staff}) {
  const {t} = useAdminCopy();
  const {refresh} = useAdmin();
  const {busy, feedback, write} = useAdminWrite();
  const path = '/api/admin/staff/' + staff.user_id;
  return <details>
    <summary>{t('Manage staff')} · {staff.username}</summary>
    <form method="post" className="admin-forms" onSubmit={event => {
      event.preventDefault();
      const fields = new FormData(event.currentTarget);
      const reason = String(fields.get('reason')).trim();
      if (reason.length < 10) return;
      const is_active = fields.get('status') === 'active';
      const delegation = staff.role === 'regional_admin' ? {
        delegated_roles: fields.getAll('delegated_roles'), max_direct_staff: Number(fields.get('limit')),
      } : {};
      void write(path, 'PATCH', {is_active, reason, ...delegation}, refresh);
    }}>
      <Field label={t('Account status')}><select name="status" defaultValue={staff.is_active ? 'active' : 'inactive'}>
        <option value="active">{t('Active')}</option><option value="inactive">{t('Inactive')}</option>
      </select></Field>
      {staff.role === 'regional_admin' && <>
        <fieldset><legend>{t('Delegated roles')}</legend>
          {roles.map(role => <label className="account-check" key={role}><input type="checkbox" name="delegated_roles" value={role} defaultChecked={staff.delegated_roles.includes(role)}/>{t(role)}</label>)}
        </fieldset>
        <Field label={t('Direct staff limit')}><input name="limit" type="number" min={0} max={100} required defaultValue={staff.max_direct_staff}/></Field>
      </>}
      <Reason/>
      <Button type="submit" variant="primary" disabled={busy}>{t('Save staff changes')}</Button>
    </form>
    {staff.is_active && <Button disabled={busy} onClick={() => void write('/api/auth/staff/' + staff.user_id + '/authorize-recovery', 'POST', undefined, () => {})}>{t('Authorize staff recovery')}</Button>}
    <Feedback value={feedback}/>
  </details>;
}

export function StaffManagement() {
  const {t} = useAdminCopy();
  const {date} = useFormat();
  const source = useAdminData<{staff: Staff[]}>('/api/admin/staff');
  const orders = useRegionalOrders();
  return <Card title={t('Directly managed staff')} id="admin-staff">
    <Link className="v4-button v4-button--primary" href="/account/staff">{t('Staff Provisioning')}</Link>
    <p>{t('Staff department and jurisdiction are read-only here. Workload counts visible active assignments. Deactivation revokes sessions and may deactivate descendants.')}</p>
    <Data source={source}>{data => <Records title="Directly managed staff" headers={['Staff account', 'Role', 'Department', 'Jurisdiction', 'Account status', 'Visible assigned orders', 'Provisioned', 'Action']}
      rows={data.staff.map(item => ({
        id: item.user_id, cells: [<><strong>{item.username}</strong> · {item.user_id}</>, t(item.role), item.department_assignment ?? '—',
          scopeText(item.jurisdiction), <Badge tone={item.is_active ? 'green' : 'neutral'}>{t(item.is_active ? 'Active' : 'Inactive')}</Badge>,
          orders.result?.data?.filter(order => order.assigned_to_user_id === item.user_id && order.state !== 'COMPLETED').length ?? t('Unavailable'),
          date(item.provisioned_at), <StaffActions key={item.user_id} staff={item}/>],
      }))}/>}</Data>
  </Card>;
}

function ServiceAreaForm({directory}: {directory: Directory}) {
  const {summary, refresh} = useAdmin();
  const {t} = useAdminCopy();
  const [value, setValue] = useState<GeographicSelection>({});
  const {busy, feedback, write} = useAdminWrite();
  const scope = selectedScope(value);
  const valid = Boolean(summary.jurisdiction && withinScope(summary.jurisdiction, scope));
  return <Card title={t('Configure a department service area')} id="new-service-area">
    <form method="post" className="admin-forms" onSubmit={event => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);
      const reason = String(data.get('reason')).trim();
      if (!valid || reason.length < 10) return;
      void write('/api/admin/departments/' + encodeURIComponent(String(data.get('department'))) + '/service-areas',
        'POST', {...scope, reason}, () => {form.reset(); setValue({}); refresh();});
    }}>
      <Field label={t('Department')}><select name="department" required defaultValue="">
        <option value="">{t('Select a department')}</option>
        {directory.departments.map(dept => <option key={dept.department_id} value={dept.department_id}>{t(dept.department_name)}</option>)}
      </select></Field>
      <GeographicSelector value={value} onChange={setValue} legend={t('Authorized jurisdiction')} disabled={busy}/>
      {value.region && !valid && <Alert error>{t('Choose a location within your assigned jurisdiction.')}</Alert>}
      <Reason/>
      <Button variant="primary" type="submit" disabled={busy || !valid}>{t('Add service area')}</Button>
    </form>
    <Feedback value={feedback}/>
  </Card>;
}

function AreaActions({area}: {area: ServiceArea}) {
  const {t} = useAdminCopy();
  const {refresh} = useAdmin();
  const {busy, feedback, write} = useAdminWrite();
  return <details><summary>{t('Revoke service area')}</summary>
    <p>{t('Only the creating administrator can revoke this area.')}</p>
    <Button disabled={busy} onClick={() => void write(
      `/api/admin/departments/${encodeURIComponent(area.department_id)}/service-areas/${encodeURIComponent(area.area_id)}`,
      'DELETE', undefined, refresh)}>{t('Confirm revocation')}</Button>
    <Feedback value={feedback}/>
  </details>;
}

export function Departments() {
  const {t} = useAdminCopy();
  const {date} = useFormat();
  const source = useAdminData<Directory>('/api/admin/departments');
  const staff = useAdminData<{staff: Staff[]}>('/api/admin/staff');
  const assignments = staff.result?.data?.staff;
  return <Data source={source}>{data => <>
    <Card title={t('Department directory')} id="admin-departments">
      <p>{t('Synthetic department directory. Department records are read-only. Active grievance counts are available in Analytics.')}</p>
      <Records title="Department directory" headers={['Department ID', 'Department', 'Responsibility', 'Jurisdiction type', 'Active direct staff']}
        rows={data.departments.map(item => ({id: item.department_id, cells: [
          item.department_id, t(item.department_name), t(item.service_scope), t(item.jurisdiction_type),
          assignments ? assignments.filter(staff => staff.is_active && staff.department_assignment === item.department_id).length : t('Unavailable'),
        ]}))}/>
    </Card>
    <Card title={t('Active service areas')} id="admin-areas">
      <Records title="Active service areas" headers={['Department', 'Jurisdiction', 'Created', 'Action']} rows={data.service_areas.map(area => ({
        id: area.area_id, cells: [area.department_id, scopeText(area), date(area.created_at), <AreaActions key={area.area_id} area={area}/>],
      }))}/>
    </Card>
    <ServiceAreaForm directory={data}/>
  </>}</Data>;
}

export function Jurisdictions() {
  const {t} = useAdminCopy();
  const {summary} = useAdmin();
  const [location, setLocation] = useState<GeographicSelection>({});
  const geography = useAdminData<unknown>('/geography/regions?limit=1');
  const staff = useAdminData<{staff: Staff[]}>('/api/admin/staff');
  return <Card title={t('Assigned regional coverage')} id="admin-coverage">
    <p>{scopeText(summary.jurisdiction) || t('Unavailable')}</p>
    <p>{t('Coverage comes from the server. The isolated development fixture contains limited records. Nationwide browsing requires the approved V2 snapshot.')}</p>
    {Boolean(geography.result?.error) && <Alert error>{t('Geographic reference data is unavailable.')} <Button onClick={geography.retry}>{t('Retry')}</Button></Alert>}
    <GeographicSelector legend={t('Browse geographic references')} value={location} onChange={setLocation}/>
    {location.region && summary.jurisdiction && !withinScope(summary.jurisdiction, selectedScope(location)) &&
      <Alert>{t('Outside your assigned jurisdiction')}</Alert>}
    {location.region && <Records title="Selected geographic identifiers" headers={['Code', 'Geographic ID', 'Name']} rows={
      Object.values(location).map(item => ({id: item.geoId, cells: [item.code, item.geoId, item.name]}))
    }/>}
    <h3>{t('Direct staff jurisdictions')}</h3>
    <Data source={staff}>{data => <Records title="Direct staff jurisdictions" headers={['Staff account', 'Jurisdiction']}
      rows={data.staff.map(item => ({id: item.user_id, cells: [item.username, scopeText(item.jurisdiction)]}))}/>}</Data>
    <Link href="/account/staff">{t('Staff Provisioning')}</Link>
  </Card>;
}

export function Categories() {
  const {t} = useAdminCopy();
  const source = useAdminData<Catalogue>('/api/admin/categories');
  return <Card title={t('Category Master')} id="admin-categories">
    <p>{t('The Category Master determines routing and immutable safety rules. Regional overrides are managed in Policy Management.')}</p>
    <Data source={source}>{data => <Records title="Category Master"
      headers={['Category ID', 'Category', 'Subcategory', 'Department', 'Baseline SLA days', 'Safety rules', 'Automatic closure']}
      rows={data.category_master.map(item => ({
        id: item.category_id,
        cells: [item.category_id, t(item.category), t(item.subcategory), item.responsible_department_id, item.baseline_sla_days,
          <>{item.sensitive && <Badge tone="amber">{t('Sensitive')}</Badge>} {item.identity_hiding && <Badge>{t('Identity protected')}</Badge>}
            {(item.sensitive || item.identity_hiding) && <span> {t('Human review required')}</span>}</>,
          t(item.auto_resolution_allowed && !item.sensitive && !item.identity_hiding ? 'Conditional on ProofLock' : 'Restricted')],
      }))}/>}</Data>
  </Card>;
}

function PolicyForm({catalogue, deadlines}: {catalogue: Catalogue; deadlines: boolean}) {
  const {t} = useAdminCopy();
  const {summary, refresh} = useAdmin();
  const {busy, feedback, write} = useAdminWrite();
  const [narrow, setNarrow] = useState(false);
  const [location, setLocation] = useState<GeographicSelection>({});
  const scope = narrow ? selectedScope(location) : summary.jurisdiction;
  const valid = Boolean(scope && summary.jurisdiction && withinScope(summary.jurisdiction, scope));
  return <Card title={t('Create a policy version')} id="policy-version-form">
    <p>{t('A saved version applies to future confirmations in its scope. Existing case deadlines and policy snapshots remain as recorded.')}</p>
    <form method="post" className="admin-forms" onSubmit={event => {
      event.preventDefault();
      const form = event.currentTarget;
      const fields = new FormData(form);
      const category = String(fields.get('category'));
      const reason = String(fields.get('reason')).trim();
      const days = String(fields.get('days') ?? '');
      const priority = String(fields.get('priority') ?? '');
      const note = String(fields.get('note') ?? '').trim();
      if (!valid || reason.length < 10 || !(days || priority || note)) return;
      void write('/api/admin/categories/' + encodeURIComponent(category) + '/policy-versions', 'POST', {
        ...scope, sla_days: days ? Number(days) : undefined,
        default_priority: priority || undefined, policy_note: note || undefined, reason,
      }, () => {form.reset(); setLocation({}); setNarrow(false); refresh();});
    }}>
      <Field label={t('Category')}><select name="category" defaultValue="" required>
        <option value="">{t('Select a category')}</option>
        {catalogue.category_master.map(item => <option key={item.category_id} value={item.category_id}>{item.category_id} · {t(item.subcategory)}</option>)}
      </select></Field>
      <Field label={t('SLA days')}><input type="number" name="days" min={1} max={365} required={deadlines}/></Field>
      {!deadlines && <>
        <Field label={t('Default priority')}><select name="priority" defaultValue="">
          <option value="">{t('Keep current')}</option>{priorities.map(priority => <option value={priority} key={priority}>{t(priority)}</option>)}
        </select></Field>
        <Field label={t('Policy note')}><textarea name="note" maxLength={500}/></Field>
      </>}
      <label><input type="checkbox" checked={narrow} onChange={event => setNarrow(event.target.checked)}/> {t('Choose a narrower jurisdiction')}</label>
      {narrow ? <GeographicSelector value={location} onChange={setLocation} legend={t('Authorized jurisdiction')} showReferences={false} disabled={busy}/> :
        <span>{t('Jurisdiction')} · {scopeText(summary.jurisdiction) || t('Unavailable')}</span>}
      {narrow && location.region && !valid && <Alert error>{t('Choose a location within your assigned jurisdiction.')}</Alert>}
      <Reason/>
      <Button type="submit" variant="primary" disabled={!valid || busy}>{t('Save policy version')}</Button>
    </form>
    <Feedback value={feedback}/>
  </Card>;
}

export function PolicyManagement({deadlines = false}: {deadlines?: boolean}) {
  const {t} = useAdminCopy();
  const source = useAdminData<Catalogue>('/api/admin/categories');
  return <Data source={source}>{data => <>
    {deadlines && <Card title={t('Category SLA baselines')} id="admin-sla-baselines">
      <Records title="Category SLA baselines" headers={['Category ID', 'Subcategory', 'Department', 'Baseline SLA days']}
        rows={data.category_master.map(item => ({id: item.category_id, cells: [item.category_id, t(item.subcategory), item.responsible_department_id, item.baseline_sla_days]}))}/>
      <p>{t('SLA Rescue uses deterministic risk rules. Escalations shows current records and explicitly labeled simulation.')}</p>
    </Card>}
    <Card title={t('Current regional policy versions')} id="current-policy-versions">
      <Records title="Current regional policy versions" headers={['Policy ID', 'Version', 'Category ID', 'Jurisdiction', 'SLA days', 'Default priority', 'Policy note']}
        rows={data.jurisdiction_overrides.map(item => ({id: item.policy_version_id, cells: [item.policy_version_id, item.version, item.category_id,
          scopeText(item.jurisdiction), item.sla_days, t(item.default_priority), item.policy_note]}))}/>
      <p>{t('The API exposes current overrides. Historical versions, effective dates and governance audit history are unavailable in this view.')}</p>
    </Card>
    <PolicyForm catalogue={data} deadlines={deadlines}/>
  </>}</Data>;
}
