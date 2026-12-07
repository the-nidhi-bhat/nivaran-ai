import type {Metadata} from 'next';
import OfficerCommandCenter from '@/components/officer/OfficerCommandCenter';
import '@/components/design-system/v4.css';
import './officer.css';
import './command.css';

export const metadata: Metadata = {title: 'Officer Command Center | NIVARAN AI', robots: {index: false, follow: false}};

export default function OfficerPage() {
  return <OfficerCommandCenter/>;
}
