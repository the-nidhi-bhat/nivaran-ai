'use client';

import {usePathname} from 'next/navigation';
import Link from 'next/link';
import {ShieldCheck} from 'lucide-react';
import AccountGate from '@/components/account/AccountGate';
import {useAccountAction} from '@/components/account/AuthFrame';
import {Alert, Button} from '@/components/design-system/Primitives';
import {signOut, type Account} from '@/lib/account';
import LanguageSwitcher from './LanguageSwitcher';
import {useCitizenPortalCopy} from './portal-copy';

type Member = {token: string; user: Account; expire: () => void};
const menu = [
  ['/citizen/dashboard','Dashboard'], ['/citizen','Report Grievance'], ['/citizen/grievances','My Grievances'],
  ['/citizen/dashboard#drafts','My Drafts'], ['/citizen/notifications','Notifications'],
  ['/citizen/setu','Setu Offline'], ['/citizen/profile','Profile and Settings'], ['/help','Help'],
] as const;

function Workspace({token, user, children}: Member & {children: React.ReactNode}) {
  const {t} = useCitizenPortalCopy();
  const path=usePathname();
  const logout = useAccountAction();
  return <div className="citizen-shell-content">
    <div className="citizen-member"><strong>{user.profile.display_name || user.username}</strong>
      <Button disabled={logout.busy} onClick={() => void logout.run(async () => {
        await signOut(token);
        window.location.replace('/login');
      })}>{t('Sign out')}</Button>
    </div>
    {logout.error && <Alert error>{t(logout.error)}</Alert>}
    <nav className="citizen-nav" aria-label={t('Citizen navigation')}>
      {menu.map(([href, label]) => <Link href={href} key={href} aria-current={path===href?"page":undefined}>{t(label)}</Link>)}
    </nav>
    {children}
  </div>;
}

export default function CitizenShell({children}: {children: (member: Member) => React.ReactNode}) {
  const {t, locale, setLocale, easyMode, setEasyMode} = useCitizenPortalCopy();
  return <div className="v4 citizen-shell" lang={locale}>
    <a className="skip-content" href="#citizen-main">{t('Skip to content')}</a>
    <header>
      <div className="citizen-tools"><Button onClick={() => setEasyMode(!easyMode)} aria-pressed={easyMode}>{t(easyMode?'Normal Mode':'Easy Mode')}</Button>
        <LanguageSwitcher value={locale} onChange={setLocale}/></div>
      <div className="citizen-brand"><Link href="/"><ShieldCheck size={22} aria-hidden="true"/> NIVARAN AI</Link><span>{t('Citizen Portal')}</span></div>
    </header>
    <main id="citizen-main" tabIndex={-1}>
      <AccountGate role="citizen">{(token, user, expire) =>
        <Workspace token={token} user={user} expire={expire}>{children({token,user,expire})}</Workspace>}</AccountGate>
    </main>
  </div>;
}
