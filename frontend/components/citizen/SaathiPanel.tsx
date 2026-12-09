'use client';

import Link from 'next/link';
import {useCallback,useState} from 'react';
import {useResource} from '@/components/account/use-resource';
import {Alert, Badge, Button, Card, Field, Skeleton} from '@/components/design-system/Primitives';
import {ApiError, request} from '@/lib/api';
import {caseId,citizenRead,citizenWrite,type Consent,type ConsentDetail} from '@/lib/citizen-portal';
import {useCitizenPortalCopy} from './portal-copy';

const loadText = (signal:AbortSignal) => request<{translations:Record<'en'|'hi'|'mr',string>}>('/api/saathi/consent-text',{signal});
const consentPattern=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const scopePath = (id:string) => '/api/saathi/consents/'+encodeURIComponent(id);

export default function SaathiPanel({token,userId,helperConsent,onHelper,expire}:{
  token:string;userId:number;helperConsent:string;onHelper:(value:string)=>void;expire:()=>void;
}) {
  const {t,locale,date} = useCitizenPortalCopy();
  const [open,setOpen] = useState(false);
  const [granted,setGranted] = useState<Consent>();
  const [record,setRecord] = useState<ConsentDetail>();
  const [id,setId] = useState('');
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [retry,setRetry] = useState(0);
  const fetchText=useCallback((signal:AbortSignal)=>loadText(signal),[retry]);
  const wording = useResource(open ? fetchText : null);

  async function act(action:()=>Promise<void>) {
    if (busy) return;
    setBusy(true);setError('');
    try {await action();}
    catch(error) {
      if (error instanceof ApiError && error.status===401) expire();
      else setError(t('The service could not complete the request. Try again.'));
    } finally {setBusy(false);}
  }

  const current = record?.consent;
  return <Card title={t('Saathi Assisted Filing')} id="saathi-filing">
    <details onToggle={event=>setOpen(event.currentTarget.open)}>
      <summary>{t('Saathi Assisted Filing')}</summary>
      <div className="citizen-stack">
        <p>{t('The represented citizen must review and confirm this draft.')}</p>
        <p>{t('Account ID')} · {userId}</p>
        {error && <Alert error>{error}</Alert>}
        {!helperConsent && <>
          {!wording ? <Skeleton label={t('Loading results…')}/> : !wording.data ? <Alert error>{t('Unavailable')} <Button onClick={()=>setRetry(n=>n+1)}>{t('Retry')}</Button></Alert> :
            <form method="post" className="citizen-form" onSubmit={event=>{
              event.preventDefault();
              const form=event.currentTarget;
              const data=new FormData(form);
              void act(async()=>{
                const consent=await citizenWrite<Consent>(token,'/api/saathi/consents','POST',{
                  helper_user_id:Number(data.get('helper')),language:locale,accepted:true,allow_clarification:data.has('clarify'),minutes:Number(data.get('minutes')),
                });
                setGranted(consent);setId(consent.consent_id);setRecord(undefined);form.reset();
              });
            }}>
              <Field label={t('Helper account ID')}><input name="helper" type="number" min={1} required/></Field>
              <Field label={t('Minutes of consent')}><input name="minutes" type="number" min={1} max={1440} defaultValue={30} required/></Field>
              <label className="citizen-check"><input name="clarify" type="checkbox"/>{t('Allow clarification on the assisted draft')}</label>
              <label className="citizen-check"><input name="accepted" required type="checkbox"/>{wording.data.translations[locale]}</label>
              <div><Button type="submit" disabled={busy} variant="primary">{t('Grant consent')}</Button></div>
            </form>}
          {granted && <Alert>{t('Share the consent ID privately with the helper.')} <code>{granted.consent_id}</code> · {t('Consent expires')} {date(granted.expires)}</Alert>}
          <form method="post" className="citizen-form" onSubmit={event=>{
            event.preventDefault();
            const key=id.trim();
            if (!consentPattern.test(key)) {setError(t('Check the entered fields and try again.'));return;}
            void act(async()=>setRecord(await citizenRead<ConsentDetail>(token,scopePath(key))));
          }}>
            <Field label={t('Consent ID')}><input value={id} maxLength={36} onChange={event=>setId(event.target.value)} required/></Field>
            <div><Button type="submit" disabled={busy}>{t('Check consent')}</Button></div>
            <p>{t('Only the represented citizen can use the consent status and confirmation controls.')}</p>
          </form>
          {current && <div className="citizen-stack">
            <p>{t('Helper account ID')} · {current.helper} · {t('Consent expires')} {date(current.expires)}</p>
            <Badge>{t(current.revoked?'Revoked':Date.parse(current.expires)<=Date.now()?'Expired':'Active')}</Badge>
            <p>{record?.text}</p>
            <div className="citizen-actions">
              {!current.revoked && <Button disabled={busy} onClick={()=>void act(async()=>{
                await citizenWrite(token,scopePath(current.id),'DELETE');
                setRecord(await citizenRead<ConsentDetail>(token,scopePath(current.id)));
              })}>{t('Revoke consent')}</Button>}
              {current.gid && caseId(current.gid) && <Link href={`/citizen?draft=${current.gid}`}>{t('Continue draft')}</Link>}
            </div>
          </div>}
        </>}
        <form method="post" className="citizen-form" onSubmit={event=>{
          event.preventDefault();
          const key=String(new FormData(event.currentTarget).get('helper-consent')).trim();
          if (!consentPattern.test(key)) {setError(t('Check the entered fields and try again.'));return;}
          setError('');onHelper(key);
        }}>
          <Field label={t('Helper consent ID')}><input name="helper-consent" defaultValue={helperConsent} maxLength={36} required/></Field>
          <div className="citizen-actions"><Button type="submit">{t('Help with a citizen’s draft')}</Button>
            {helperConsent && <Button onClick={()=>onHelper('')}>{t('Cancel assistance')}</Button>}</div>
        </form>
      </div>
    </details>
  </Card>;
}
