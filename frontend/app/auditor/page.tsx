import type {Metadata} from 'next';
import AuditorPortal from '@/components/auditor/AuditorPortal';

export const metadata: Metadata = {title: 'Auditor Portal | NIVARAN AI', robots: {index: false, follow: false}};

export default function AuditorPage() {
  return <AuditorPortal/>;
}
