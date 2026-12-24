import type {Metadata} from 'next';
import RegionalAdmin from '@/components/admin/RegionalAdmin';

export const metadata: Metadata = {title: 'Regional Administrator | NIVARAN AI', robots: {index: false, follow: false}};

export default function RegionalAdminPage() {
  return <RegionalAdmin/>;
}
