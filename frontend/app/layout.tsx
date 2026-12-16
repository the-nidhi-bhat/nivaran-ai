import type {Metadata} from 'next';
import './globals.css';
import './services.css';
import '@/components/design-system/v4.css';
import '@/components/account/account.css';
import '@/components/geography/geography.css';
import './officer/officer.css';
import './officer/command.css';
import '@/components/citizen/portal.css';
import '@/components/admin/admin.css';
import '@/components/auditor/auditor.css';
import './public.css';
import './civic.css';
import './review.css';
import SiteHeader, {SiteFooter} from '@/components/shared/SiteHeader';
import ServiceWorkerRegister from '@/components/shared/ServiceWorkerRegister';
import {LocaleProvider} from '@/lib/locale-context';
export const metadata:Metadata={title:'NIVARAN AI | From complaint to verified resolution',description:'A multilingual civic grievance demonstration for Nanded district.',manifest:'/manifest.webmanifest',icons:{icon:'/nivaran-192.png'}};
export default function RootLayout({children}:{children:React.ReactNode}){
 return <html lang="en" suppressHydrationWarning><head>
   <script dangerouslySetInnerHTML={{__html:`try{const h=document.documentElement,l=localStorage.getItem('nivaran-language');if(l==='mr'||l==='hi')h.lang=l;h.dataset.easy=String(localStorage.getItem('nivaran-easy')==='true')}catch{}`}}/>
 </head><body><LocaleProvider><SiteHeader/><ServiceWorkerRegister/><div id="service-content" tabIndex={-1}>{children}</div><SiteFooter/></LocaleProvider></body></html>;
}
