'use client';

import {useCallback, useEffect, useMemo, useState} from 'react';
import {Alert, Badge, Button, Card, EmptyState, Field, Skeleton} from '@/components/design-system/Primitives';
import {useResource} from '@/components/account/use-resource';
import {useCitizenPortalCopy} from './portal-copy';
import {ApiError, request, type Category} from '@/lib/api';
import {categoryName} from '@/lib/category-name';
import {citizenRead, citizenWrite} from '@/lib/citizen-portal';
import {deleteDraft, listDrafts, privateDraftText, saveDraft, type OfflineDraft, type SetuSyncedFields} from '@/lib/offline';

type SetuResult = {index?: number; operation_id?: string; state: string; reason?: string;
  current_version?: number; grievance_id?: string; version?: number; receipt_id?: string; action?: string};
type SetuResponse = {operations: SetuResult[]};
type SetuServerDraft = {
  grievance_id: string; version: number; status: string; description: string; broad_location: string; category_id: string;
  district_code?: string | null; subdistrict_code?: string | null; locality_code?: string | null;
};
type SyncMode = 'draft' | 'confirm';

const readCategories = (signal: AbortSignal) => request<Category[]>('/api/categories', {signal});

export default function SetuOffline({token, userId, expire}: {token: string; userId: number; expire: () => void}) {
  const {t, locale, date} = useCitizenPortalCopy();
  const [online, setOnline] = useState(true);
  const [drafts, setDrafts] = useState<OfflineDraft[]>([]);
  const [selected, setSelected] = useState<string>('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('');
  const [broad, setBroad] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState<SyncMode | 'save' | 'delete' | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const categories = useResource(useCallback((signal: AbortSignal) => readCategories(signal), []));

  const chosen = categories?.data?.find(item => item.category_id === category);
  const protectedCase = Boolean(chosen?.sensitive || chosen?.identity_hiding || privateDraftText(description,broad));
  const valid = description.trim().length >= 12 && Boolean(chosen) && broad.trim().length >= 2 && !protectedCase;
  const current = drafts.find(item => item.id === selected);
  const editorFields = {description: description.trim(), category_id: category, broad_location: broad.trim()};
  const editorDirty = Boolean(current) && (
    editorFields.description !== current!.description ||
    editorFields.category_id !== current!.category_id ||
    editorFields.broad_location !== current!.broad_location
  );
  const syncedMatches = Boolean(current?.setu_synced && current && (
    current.description === current.setu_synced.description &&
    current.category_id === current.setu_synced.category_id &&
    current.broad_location === current.setu_synced.broad_location
  ));
  const readOnly = Boolean(current?.setu_confirmed);
  const needsSyncBeforeConfirm = Boolean(current?.setu_gid && !current.setu_confirmed && (editorDirty || !syncedMatches));
  const canConfirm = Boolean(current?.setu_gid && !current.setu_confirmed && !current.setu_conflict &&
    syncedMatches && !editorDirty && confirmed && valid && online && !busy);

  const refresh = useCallback(async () => {
    try {
      const rows = await listDrafts();
      setDrafts(rows.filter(item => item.owner_id === userId)
        .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)));
    } catch {
      setError('Offline storage is unavailable in this browser.');
    }
  }, [userId]);

  useEffect(() => {void refresh();}, [refresh]);
  useEffect(() => {
    const sync = () => setOnline(navigator.onLine);
    sync();
    window.addEventListener('online', sync);
    window.addEventListener('offline', sync);
    return () => {
      window.removeEventListener('online', sync);
      window.removeEventListener('offline', sync);
    };
  }, []);

  const pending = useMemo(() => drafts.filter(item => item.setu_gid && !item.setu_confirmed).length, [drafts]);

  function resetEditor() {
    setSelected('');
    setDescription('');
    setCategory('');
    setBroad('');
    setConfirmed(false);
    setError('');
    setNotice('');
  }

  function edit(draft: OfflineDraft) {
    if (draft.setu_confirmed) {
      setError(t('This draft is already confirmed and cannot be edited on this device.'));
      return;
    }
    setSelected(draft.id);
    setDescription(draft.description);
    setCategory(draft.category_id);
    setBroad(draft.broad_location);
    setConfirmed(false);
    setError('');
    setNotice('');
  }

  async function persistLocal() {
    if (readOnly) {
      setError(t('This draft is already confirmed and cannot be edited on this device.'));
      return;
    }
    if (!valid || busy) return;
    setBusy('save');
    setError('');
    setNotice('');
    try {
      const id = selected || crypto.randomUUID();
      const base: OfflineDraft = current ?? {
        id, owner_id: userId, description: '', category_id: '', broad_location: '', created_at: new Date().toISOString(),
      };
      const next: OfflineDraft = {
        ...base,
        id, owner_id: userId,
        description: description.trim(), category_id: category, broad_location: broad.trim(),
        created_at: base.created_at || new Date().toISOString(),
      };
      await saveDraft(next);
      setSelected(id);
      await refresh();
      setNotice(t('Draft saved on this device. Submission is still pending.'));
    } catch {
      setError(t('Could not save this draft on this device.'));
    } finally {
      setBusy(null);
    }
  }

  async function remove(draft: OfflineDraft) {
    setBusy('delete');
    setError('');
    try {
      await deleteDraft(draft.id);
      if (selected === draft.id) resetEditor();
      await refresh();
      setNotice(t('Local draft deleted.'));
    } catch {
      setError(t('Could not delete this draft.'));
    } finally {
      setBusy(null);
    }
  }

  async function adoptServer(server: SetuServerDraft, message: string) {
    if (!current) return;
    const synced: SetuSyncedFields = {
      description: server.description, category_id: server.category_id, broad_location: server.broad_location,
    };
    const next: OfflineDraft = {
      ...current,
      description: synced.description,
      category_id: synced.category_id,
      broad_location: synced.broad_location,
      district_code: server.district_code ?? current.district_code,
      subdistrict_code: server.subdistrict_code ?? current.subdistrict_code,
      locality_code: server.locality_code ?? current.locality_code,
      setu_gid: server.grievance_id,
      setu_version: server.version,
      setu_conflict: false,
      setu_synced: synced,
    };
    await saveDraft(next);
    await refresh();
    setDescription(synced.description);
    setCategory(synced.category_id);
    setBroad(synced.broad_location);
    setConfirmed(false);
    setError(message);
  }

  async function synchronize(mode: SyncMode) {
    if (!current || !online || busy) return;
    if (protectedCase) {
      setError(t('Sensitive and identity-protecting categories must be reported directly online, not stored on this device.'));
      return;
    }
    if (mode !== 'confirm' && !valid) return;
    if (mode === 'confirm') {
      if (!current.setu_gid || !confirmed) {
        setError(t('Explicit citizen confirmation is required before submission.'));
        return;
      }
      if (current.setu_conflict || editorDirty || !syncedMatches) {
        setError(t('Synchronize your changes before confirming this draft.'));
        return;
      }
    }
    setBusy(mode);
    setError('');
    setNotice('');
    try {
      const action = mode === 'confirm' ? 'confirm' : current.setu_gid ? 'edit' : 'create';
      if (action === 'confirm') {
        const server = await citizenRead<SetuServerDraft>(token, '/api/setu/drafts/' + encodeURIComponent(current.id));
        if (server.status !== 'DRAFT') {
          const done: OfflineDraft = {
            ...current, setu_confirmed: true, setu_gid: server.grievance_id, setu_version: server.version,
          };
          await saveDraft(done);
          await refresh();
          setError(t('This draft is already confirmed and cannot be edited on this device.'));
          return;
        }
        const snapshot = current.setu_synced;
        if (!snapshot || server.version !== current.setu_version ||
            server.description !== snapshot.description || server.category_id !== snapshot.category_id ||
            server.broad_location !== snapshot.broad_location) {
          await adoptServer(server, `${t('The server draft changed elsewhere. Loaded the latest server version')} ${server.version}. ${t('Review and retry.')}`);
          return;
        }
      }
      const fields: Record<string, string> = action === 'confirm' ? {} : {
        description: editorFields.description, category_id: editorFields.category_id, broad_location: editorFields.broad_location,
        ...(current.district_code ? {district_code: current.district_code} : {}),
        ...(current.subdistrict_code ? {subdistrict_code: current.subdistrict_code} : {}),
        ...(current.locality_code ? {locality_code: current.locality_code} : {}),
      };
      const expected_version = current.setu_version ?? 0;
      const citizen_confirmed = action === 'confirm';
      const hash = JSON.stringify({action, expected_version, fields, citizen_confirmed});
      const stored = current.setu_ops?.[action];
      const operation_id = stored && stored.hash === hash ? stored.id : crypto.randomUUID();
      const prepared: OfflineDraft = {
        ...current,
        setu_ops: {...current.setu_ops, [action]: {id: operation_id, hash}},
      };
      await saveDraft(prepared);
      const response = await citizenWrite<SetuResponse>(token, '/api/setu/sync', 'POST', {
        operations: [{operation_id, draft_id: current.id, action, expected_version, fields, citizen_confirmed}],
      });
      const result = response.operations?.[0];
      if (!result) throw new Error('Missing synchronization acknowledgement');
      if (result.state === 'accepted' && result.grievance_id && typeof result.version === 'number') {
        const synced: SetuSyncedFields = {
          description: fields.description, category_id: fields.category_id, broad_location: fields.broad_location,
        };
        const accepted: OfflineDraft = {
          ...prepared,
          description: action === 'confirm' ? prepared.description : synced.description,
          category_id: action === 'confirm' ? prepared.category_id : synced.category_id,
          broad_location: action === 'confirm' ? prepared.broad_location : synced.broad_location,
          setu_gid: result.grievance_id,
          setu_version: result.version,
          setu_confirmed: action === 'confirm' ? true : Boolean(prepared.setu_confirmed),
          setu_conflict: false,
          setu_synced: action === 'confirm' ? prepared.setu_synced : synced,
        };
        await saveDraft(accepted);
        await refresh();
        setNotice(action === 'confirm'
          ? `${t('Confirmed submission')}: ${result.grievance_id}`
          : `${t('Synchronization acknowledgement')}: ${result.grievance_id} (${t('Version')} ${result.version})`);
        if (action === 'confirm') setConfirmed(false);
        return;
      }
      if (result.state === 'conflict' && typeof result.current_version === 'number') {
        try {
          const server = await citizenRead<SetuServerDraft>(token, '/api/setu/drafts/' + encodeURIComponent(current.id));
          await adoptServer(server, `${t('The server draft changed elsewhere. Loaded the latest server version')} ${server.version}. ${t('Review and retry.')}`);
        } catch (caught) {
          if (caught instanceof ApiError && caught.status === 401) throw caught;
          const moved: OfflineDraft = {
            ...prepared, setu_version: result.current_version, setu_conflict: true, setu_synced: undefined,
          };
          await saveDraft(moved);
          await refresh();
          setError(`${t('The server draft changed. Reloaded version')} ${result.current_version}. ${t('Review and retry.')}`);
        }
        return;
      }
      const reason = result.reason ? ` (${result.reason.replace(/_/g, ' ')})` : '';
      setError(`${t('Synchronization was not accepted')}${reason}. ${t('The draft remains saved locally.')}`);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        expire();
        return;
      }
      setError(caught instanceof ApiError ? caught.message : t('Synchronization failed. The draft is still saved locally; retry when connected.'));
    } finally {
      setBusy(null);
    }
  }

  const statusFor = (draft: OfflineDraft) => draft.setu_confirmed
    ? t('Confirmed submission')
    : draft.setu_gid ? `${t('Synchronized draft')} (${t('version')} ${draft.setu_version ?? 0})`
    : t('Saved on this device');

  return <>
    <header className="citizen-heading">
      <h1>{t('Setu Offline')}</h1>
      <p>{t('Save now. Review when connected. Local drafts are not server submissions until you synchronize and explicitly confirm them.')}</p>
    </header>
    <div role="status" className={`v4-alert${online ? '' : ' v4-alert--error'}`}>
      {online ? t('Device online') : t('Device offline')} — {t('Drafts on this device')}: {drafts.length}
      {pending > 0 && <> · {t('Awaiting confirmation')}: {pending}</>}
    </div>

    <Card title={{en:'Prepare a local draft',hi:'डिवाइस पर मसौदा बनाएँ',mr:'डिव्हाइसवर मसुदा तयार करा'}[locale]} id="setu-editor">
      
      {!categories?.data ? categories?.error ? <Alert error>{t('The service could not complete the request. Try again.')}</Alert> :
        <Skeleton label={t('Loading results.')}/> :
        <form method="post" className="citizen-form" noValidate onSubmit={event => {event.preventDefault(); void persistLocal();}}>
          <Field label={t('Description')}>
            <textarea rows={5} maxLength={4000} disabled={readOnly} value={description} onChange={event => setDescription(event.target.value)}/>
          </Field>
          <Field label={t('Category')}>
            <select disabled={readOnly} value={category} onChange={event => setCategory(event.target.value)}>
              <option value="">{t('Select a category')}</option>
              {categories?.data?.map(row => <option key={row.category_id} value={row.category_id}>{categoryName(row, locale)}</option>)}
            </select>
          </Field>
          <Field label={t('Broad location')}>
            <input maxLength={120} disabled={readOnly} value={broad} onChange={event => setBroad(event.target.value)}/>
          </Field>
          {readOnly && <Alert>{t('This draft is already confirmed and cannot be edited on this device.')}</Alert>}
          {protectedCase && <Alert error>{t('Sensitive and identity-protecting categories must be reported directly online, not stored on this device.')}</Alert>}
          {!online && <Alert>{t('You are offline. You can save eligible drafts on this device and synchronize later.')}</Alert>}
          {needsSyncBeforeConfirm && <Alert>{t('Synchronize your changes before confirming this draft.')}</Alert>}
          {error && <Alert error>{error}</Alert>}
          {notice && <Alert>{notice}</Alert>}
          <div className="citizen-actions">
            <Button type="submit" variant="primary" disabled={!valid || Boolean(busy) || readOnly}>{busy === 'save' ? t('Saving') : t('Save on this device')}</Button>
            {current && !current.setu_gid && <Button disabled={!online || !valid || Boolean(busy)} onClick={() => void synchronize('draft')}>
              {busy === 'draft' ? t('Synchronizing') : t('Synchronize draft (creates a server draft)')}
            </Button>}
            {current?.setu_gid && !current.setu_confirmed && <>
              <Button disabled={!online || !valid || Boolean(busy)} onClick={() => void synchronize('draft')}>
                {busy === 'draft' ? t('Synchronizing') : t('Synchronize changes')}
              </Button>
              <label className="citizen-check">
                <input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)}/>
                {t('I confirm this reported issue is accurate and I authorize submission.')}
              </label>
              <Button disabled={!canConfirm} onClick={() => void synchronize('confirm')}>
                {busy === 'confirm' ? t('Synchronizing') : t('Confirm synchronized draft')}
              </Button>
            </>}
            {current && <Button disabled={Boolean(busy)} onClick={resetEditor}>{t('New draft')}</Button>}
          </div>
          {current?.setu_gid && <p>{t('Synchronized draft reference')}: <strong>{current.setu_gid}</strong> · {t('Version')} {current.setu_version ?? 0}</p>}
          <p>{t('Each synchronization uses a stable operation identifier. Retries return the original receipt and do not duplicate the draft.')}</p>
        </form>}
    </Card>

    <Card title={t('Drafts on this device')} id="setu-drafts">
      {!drafts.length ? <EmptyState>{t('No saved drafts on this device.')}</EmptyState> :
        <ul className="citizen-list">
          {drafts.map(draft => <li key={draft.id}>
            <strong>{draft.broad_location || t('Untitled draft')}</strong>
            <Badge tone={draft.setu_confirmed ? 'green' : draft.setu_gid ? 'blue' : 'amber'}>{statusFor(draft)}</Badge>
            <span>{date(draft.created_at)}</span>
            <Button disabled={Boolean(busy) || Boolean(draft.setu_confirmed)} onClick={() => edit(draft)}>{t('Edit')}</Button>
            <Button disabled={Boolean(busy)} onClick={() => void remove(draft)}>{t('Delete')}</Button>
            {draft.setu_gid && <a className="v4-button v4-button--secondary" href={`/track?case=${encodeURIComponent(draft.setu_gid)}`}>{t('Track grievance')}</a>}
          </li>)}
        </ul>}
      <p>{t('Locally saved drafts are not server submissions and have no official grievance ID until synchronization and explicit confirmation.')}</p>
    </Card>
  </>;
}
