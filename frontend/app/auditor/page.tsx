import type {Metadata} from 'next';
import AuditorPortal from '@/components/auditor/AuditorPortal';
import '@/components/design-system/v4.css';
import '../officer/command.css';
import '@/components/admin/admin.css';
import '@/components/auditor/auditor.css';

export const metadata: Metadata = {title: 'Auditor Portal | NIVARAN AI', robots: {index: false, follow: false}};

export default function AuditorPage() {
  return <AuditorPortal/>;
}
