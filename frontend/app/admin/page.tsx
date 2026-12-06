import type {Metadata} from 'next';
import RegionalAdmin from '@/components/admin/RegionalAdmin';
import '@/components/design-system/v4.css';
import '../officer/command.css';
import '@/components/admin/admin.css';

export const metadata: Metadata = {title: 'Regional Administrator | NIVARAN AI', robots: {index: false, follow: false}};

export default function RegionalAdminPage() {
  return <RegionalAdmin/>;
}
