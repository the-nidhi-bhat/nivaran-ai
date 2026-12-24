'use client';

import {usePathname} from 'next/navigation';
import Link from 'next/link';
import {useCallback, useEffect, useState, type ReactNode} from 'react';
import {Alert, Button, Skeleton} from '@/components/design-system/Primitives';
import {ApiError} from '@/lib/api';
import {forgetSession, portalFor, readAccount, type Account, type AccountRole} from '@/lib/account';
import {getSessionToken} from '@/lib/auth';
import {useAccountCopy} from './copy';
import {useResource} from './use-resource';

export default function AccountGate({role, children}: {
  role?: AccountRole; children: (token: string, user: Account, expire: () => void) => ReactNode;
}) {
  const {t,locale} = useAccountCopy();
  const path=usePathname()||'/citizen/dashboard';
  const login=role?'/login?portal='+(role==='regional_admin'?'admin':role)+(role==='citizen'?'&next='+encodeURIComponent(path):''):'/portals';
  const [token, setToken] = useState<string>();
  const [expired, setExpired] = useState(false);
  const [retry, setRetry] = useState(0);

  const expire = useCallback(() => {
    if (token) forgetSession(token);
    setToken('');
    setExpired(true);
  }, [token]);

  useEffect(() => setToken(getSessionToken()), []);
  useEffect(() => {
    if (!token) return;
    function check() {
      if (getSessionToken() !== token) expire();
    }
    const timer = window.setInterval(check, 1000);
    window.addEventListener('focus', check);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', check);
    };
  }, [token, expire]);

  const load = useCallback(async (signal: AbortSignal) => {
    const {user} = await readAccount(token!, signal);
    portalFor(user);
    return user;
  }, [token, retry]);
  const result = useResource(token ? load : null);
  const unauthorized = result?.error instanceof ApiError && result.error.status === 401;
  useEffect(() => {
    if (unauthorized) expire();
  }, [unauthorized, expire]);

  if (token === undefined || (token && !result)) return <Skeleton label={t('Verifying session…')}/>;
  if ((!token || unauthorized) && role==='citizen') {
    const l=(en:string,hi:string,mr:string)=>({en,hi,mr})[locale];
    return <section className="citizen-entry">
      <div>
        <small>{l('Citizen portal','नागरिक पोर्टल','नागरिक पोर्टल')}</small>
        <h1>{path==='/citizen'?l('Report a grievance','शिकायत दर्ज करें','तक्रार नोंदवा'):l('Your citizen account','आपका नागरिक खाता','तुमचे नागरिक खाते')}</h1>
        <p>{l('Describe the issue, check your draft and confirm before submitting. Your account keeps your case history private.','समस्या लिखें, मसौदा जाँचें और भेजने से पहले पुष्टि करें। आपका खाता आपकी शिकायतों का विवरण निजी रखता है।','समस्या लिहा, मसुदा तपासा आणि पाठवण्यापूर्वी पुष्टी करा. तुमच्या खात्यात तक्रारींची माहिती खाजगी राहते.')}</p>
      </div>
      <div>
        <p role="status">{t(expired || unauthorized ? 'Your session is no longer active. Sign in again.' : 'Sign in to continue.')}</p>
        <Link className="v4-button v4-button--primary" href={login}>{t('Sign in')}</Link>
        <Link className="v4-button" href={'/register?next='+encodeURIComponent(path)}>{t('Create citizen account')}</Link>
        <Link href="/help">{t('Help')}</Link>
      </div>
    </section>;
  }
  if (!token || unauthorized) return <Alert>{t(expired || unauthorized ? 'Your session is no longer active. Sign in again.' : 'Sign in to continue.')} <Link href={login}>{t('Sign in')}</Link></Alert>;
  if (!result?.data) return <Alert error>{t('The service could not complete the request. Try again.')} <Button onClick={() => setRetry(n => n + 1)}>{t('Retry')}</Button></Alert>;
  if (role && result.data.role !== role) return <Alert error>{t('You do not have access to this portal.')} <Link href={portalFor(result.data)}>{t('Go to my portal')}</Link></Alert>;
  return children(token, result.data, expire);
}
