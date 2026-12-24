'use client';

import {useState} from 'react';
import {Alert, Badge, Button, Card, Field} from '@/components/design-system/Primitives';
import CaseMemory from '@/components/officer/CaseMemory';
import {CaseStatus} from '@/components/officer/CommandQueue';
import OperationalWorkspace from '@/components/officer/OperationalWorkspace';
import TrustTrail from '@/components/officer/TrustTrail';
import {safeOperationalNote} from '@/components/officer/PolicyDecisionCertificate';
import type {Workbench} from '@/components/officer/command-api';
import {forOfficer, scopeText, type Catalogue, type Directory, type Grievance, type Page, type Staff} from './api';
import {Data, Feedback, Reason, Records, useAdmin, useAdminData, useAdminWrite, useFormat} from './shared';
import {useAdminCopy} from './copy';
import {useCaseSet, useRegionalOrders} from './Overview';

const pageSize = 15;
const initial = {search: '', status: '', category_id: '', department: '', from: '', to: '', area: '', sort: 'newest'};
type Filters = typeof initial;

export function Grievances() {
  const {summary, openCase} = useAdmin();
  const {t} = useAdminCopy();
  const {count, date} = useFormat();
  const [filters, setFilters] = useState(initial);
  const [page, setPage] = useState(1);
  function change(key: keyof Filters, value: string) {
    setFilters(current => ({...current, [key]: value}));
    setPage(1);
  }
  const params = new URLSearchParams();
  for (const key of ['search', 'status', 'category_id'] as const) if (filters[key].trim()) params.set(key, filters[key].trim());
  const source = useCaseSet(params.toString());
  const categories = useAdminData<Catalogue>('/api/admin/categories');
  const departments = useAdminData<Directory>('/api/admin/departments');
  const staff = useAdminData<{staff: Staff[]}>('/api/admin/staff');
  const orders = useRegionalOrders();
  const latest = new Map<string, NonNullable<NonNullable<typeof orders.result>['data']>[number]>();
  for (const order of orders.result?.data ?? []) {
    if ((latest.get(order.grievance_id)?.created_at ?? '') <= order.created_at) latest.set(order.grievance_id, order);
  }
  const staffNames = new Map(staff.result?.data?.staff.map(item => [item.user_id, item.username]));
  function assignee(row: Grievance) {
    if (row.sensitive || row.identity_hiding) return t('Withheld');
    if (!orders.result?.data) return t('Unavailable');
    const order = latest.get(row.grievance_id);
    if (!order) return '—';
    const id = order.assigned_to_user_id;
    return id == null ? t('Unassigned') : staffNames.get(id) ?? String(id);
  }
  const categoryList = categories.result?.data?.category_master ?? [];
  const departmentList = departments.result?.data?.departments ?? [];
  const category = new Map(categoryList.map(item => [item.category_id, t(item.category)]));
  const department = new Map(departmentList.map(item => [item.department_id, t(item.department_name)]));

  return <Card title={t('Regional grievance register')} id="admin-register">
    <div className="admin-filters">
      <Field label={t('Search')}><input type="search" maxLength={120} value={filters.search} onChange={event => change('search', event.target.value)}/></Field>
      <Field label={t('Status')}><select value={filters.status} onChange={event => change('status', event.target.value)}>
        <option value="">{t('All')}</option>{Object.keys(summary.status_counts).map(status => <option key={status} value={status}>{t(status)}</option>)}
      </select></Field>
      <Field label={t('Category')}><select value={filters.category_id} onChange={event => change('category_id', event.target.value)}>
        <option value="">{t('All')}</option>{categoryList.map(row => <option key={row.category_id} value={row.category_id}>{row.category_id} · {t(row.category)}</option>)}
      </select></Field>
      <Field label={t('Department')}><select value={filters.department} onChange={event => change('department', event.target.value)}>
        <option value="">{t('All')}</option>{departmentList.map(row => <option key={row.department_id} value={row.department_id}>{t(row.department_name)}</option>)}
      </select></Field>
      <Field label={t('Reported locality')}><input value={filters.area} maxLength={120} onChange={event => change('area', event.target.value)}/></Field>
      <Field label={t('Submitted from (UTC)')}><input type="date" value={filters.from} onChange={event => change('from', event.target.value)}/></Field>
      <Field label={t('Submitted through (UTC)')}><input type="date" value={filters.to} onChange={event => change('to', event.target.value)}/></Field>
      <Field label={t('Sort')}><select value={filters.sort} onChange={event => change('sort', event.target.value)}>
        <option value="newest">{t('Newest first')}</option><option value="oldest">{t('Oldest first')}</option><option value="deadline">{t('Earliest deadline')}</option>
      </select></Field>
      <Button onClick={() => {setFilters(initial); setPage(1);}}>{t('Clear filters')}</Button>
    </div>
    <p className="admin-meta">{t('Reported locality is a case label. The server checks the authorized jurisdiction.')}</p>
    <Data source={source}>{rows => {
      const matching = rows.filter(row => {
        const submitted = row.created_at.slice(0, 10);
        return (!filters.department || row.department_id === filters.department) &&
          (!filters.area.trim() || (!(row.sensitive || row.identity_hiding) && row.broad_location.toLowerCase().includes(filters.area.trim().toLowerCase()))) &&
          (!filters.from || submitted >= filters.from) && (!filters.to || submitted <= filters.to);
      });
      matching.sort((a, b) => filters.sort === 'deadline'
        ? (a.due_at ?? '9999').localeCompare(b.due_at ?? '9999')
        : filters.sort === 'oldest' ? a.created_at.localeCompare(b.created_at) : b.created_at.localeCompare(a.created_at));
      const pages = Math.max(1, Math.ceil(matching.length / pageSize));
      const current = Math.min(page, pages);
      return <>
        <p role="status">{count(matching.length)} {t('Matching grievances')}</p>
        <Records title="Regional grievance register" headers={['Grievance ID', 'Category', 'Reported locality', 'Department', 'Assigned officer', 'Submitted', 'Status', 'SLA deadline', 'Review', 'Action']}
          rows={matching.slice((current - 1) * pageSize, current * pageSize).map(row => ({
            id: row.grievance_id, cells: [row.grievance_id, category.get(row.category_id) ?? row.category_id,
              row.sensitive || row.identity_hiding ? t('Withheld') : safeOperationalNote(row.broad_location),
              department.get(row.department_id ?? '') ?? row.department_id ?? '—',
              assignee(row), date(row.created_at), <CaseStatus status={row.status}/>, date(row.due_at),
              <>{(row.sensitive || row.identity_hiding) && <Badge tone="amber">{t('Protected')}</Badge>} {row.status === 'HUMAN_REVIEW' && <Badge>{t('Human review')}</Badge>}</>,
              <Button aria-label={t('View grievance') + ' ' + row.grievance_id} onClick={() => openCase(row.grievance_id)}>{t('View')}</Button>],
          }))}/>
        {pages > 1 && <div className="admin-actions">
          <Button disabled={current < 2} onClick={() => setPage(current - 1)}>{t('Previous')}</Button>
          <span>{t('Page')} {count(current)} / {count(pages)}</span>
          <Button disabled={current >= pages} onClick={() => setPage(current + 1)}>{t('Next')}</Button>
        </div>}
      </>;
    }}</Data>
  </Card>;
}

function Assignment({id, detail}: {id: string; detail: Workbench}) {
  const {t} = useAdminCopy();
  const {refresh} = useAdmin();
  const {busy, feedback, write} = useAdminWrite();
  const staff = useAdminData<{staff: Staff[]}>('/api/admin/staff');
  if (detail.protected || ['DRAFT', 'CLOSED'].includes(detail.status) ||
      !detail.work_orders.length || detail.work_orders.at(-1)?.state === 'COMPLETED') return null;
  return <Card id="admin-assignment" title={t('Assign or transfer work order')}>
    <p>{t('The server verifies officer scope and department authority before saving.')}</p>
    <Data source={staff}>{data => <form method="post" className="admin-forms" onSubmit={event => {
      event.preventDefault();
      const form = event.currentTarget;
      const fields = new FormData(form);
      const officer = data.staff.find(item => String(item.user_id) === fields.get('officer'));
      const reason = String(fields.get('reason')).trim();
      if (!officer?.department_assignment || reason.length < 10) return;
      void write('/api/admin/grievances/' + encodeURIComponent(id) + '/assignment', 'POST', {
        assignee_user_id: officer.user_id, department_id: officer.department_assignment, reason,
        approve_return: fields.has('approve_return'),
      }, () => {form.reset(); refresh();});
    }}>
      <Field label={t('Assigned officer')}><select name="officer" required defaultValue="">
        <option value="">{t('Select an officer')}</option>
        {data.staff.filter(item => item.is_active && item.role === 'officer' && item.department_assignment).map(item =>
          <option key={item.user_id} value={item.user_id}>{item.username} · {item.department_assignment} · {scopeText(item.jurisdiction)}</option>)}
      </select></Field>
      <Reason/>
      <label><input type="checkbox" name="approve_return"/> {t('I authorize return to a previous department if required.')}</label>
      <Button type="submit" variant="primary" disabled={busy}>{t('Save assignment')}</Button>
    </form>}</Data>
    <Feedback value={feedback}/>
  </Card>;
}

const sections = ['case-detail', 'human-review', 'work-orders', 'prooflock', 'policy-certificate'] as const;
export function CaseOversight({id, onBrowse}: {id: string; onBrowse: () => void}) {
  const {t} = useAdminCopy();
  const {token, user, expire, openCase, revision, refresh, summary} = useAdmin();
  const [section, setSection] = useState<string>('case-detail');
  const bench = useAdminData<Workbench>(id ? '/api/officer/grievances/' + encodeURIComponent(id) + '/workbench' : null);
  const departments = useAdminData<Directory>('/api/admin/departments');
  if (!id) return <Alert>{t('Select a grievance to see its authorized case record.')} <Button onClick={onBrowse}>{t('Grievance Management')}</Button></Alert>;
  return <>
    <div className="admin-actions"><Button onClick={onBrowse}>{t('Grievance Management')}</Button><strong>{id}</strong></div>
    <Data source={bench}>{detail => {
      const row: Grievance = {
        grievance_id: id,
        description_redacted: detail.description_redacted,
        category_id: detail.category_id,
        status: detail.status,
        broad_location: detail.broad_location,
        department_id: detail.department_id,
        created_at: '',
        due_at: null,
        sensitive: detail.policy.sensitive,
        identity_hiding: detail.policy.identity_hiding,
      };
      const selected = forOfficer(row);
      const list = {data: {cases: [selected], work_orders: [], pagination: {page: 1, limit: 1, total: 1}}};
      return <>
        <OperationalWorkspace section={section} token={token} user={{...user, department_assignment: null}} list={list}
          selected={selected} detail={{data: detail}}
          departments={departments.result?.data?.departments.map(item => ({...item, source: 'SYNTHETIC'}))}
          jurisdiction={scopeText(summary.jurisdiction)} revision={revision} onSelect={item => openCase(item.grievance_id)}
          onSection={next => {if (sections.some(value => value === next)) setSection(next);}}
          onExpired={expire} onChanged={refresh} onRetry={bench.retry} onListRetry={bench.retry}/>
        {section === 'case-detail' && <>
          <Assignment id={id} detail={detail}/>
          {!detail.protected && !row.sensitive && !row.identity_hiding && <CaseMemory token={token} record={selected} onExpired={expire}/>}
          <TrustTrail token={token} selected={selected} workbench={detail} onExpired={expire} openCertificate={() => setSection('policy-certificate')}/>
        </>}
        {section !== 'case-detail' && <Button onClick={() => setSection('case-detail')}>{t('Back to case overview')}</Button>}
      </>;
    }}</Data>
  </>;
}
