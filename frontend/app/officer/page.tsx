import type {Metadata} from 'next';
import OfficerCommandCenter from '@/components/officer/OfficerCommandCenter';

export const metadata: Metadata = {title: 'Officer Command Center | NIVARAN AI', robots: {index: false, follow: false}};

export default function OfficerPage() {
  return <OfficerCommandCenter/>;
}
