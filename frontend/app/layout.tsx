import type {Metadata} from 'next';
import './globals.css';
import './services.css';
import SiteHeader, {SiteFooter} from '@/components/shared/SiteHeader';
import ServiceWorkerRegister from '@/components/shared/ServiceWorkerRegister';
import {LocaleProvider} from '@/lib/locale-context';
export const metadata:Metadata={title:'NIVARAN AI | From complaint to verified resolution',description:'A multilingual civic grievance demonstration for Nanded district.',manifest:'/manifest.webmanifest',icons:{icon:'/nivaran-192.png'}};
export default function RootLayout({children}:{children:React.ReactNode}){
 return <html lang="en" data-scroll-behavior="smooth"><body><LocaleProvider><SiteHeader/><ServiceWorkerRegister/><div id="service-content" tabIndex={-1}>{children}</div><SiteFooter/></LocaleProvider></body></html>;
}
