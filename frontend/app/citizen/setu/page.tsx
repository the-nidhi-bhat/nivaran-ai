'use client';

import CitizenShell from '@/components/citizen/CitizenShell';
import SetuOffline from '@/components/citizen/SetuOffline';

export default function CitizenSetuPage() {
  return <CitizenShell>{member => <SetuOffline token={member.token} userId={member.user.user_id} expire={member.expire}/>}</CitizenShell>;
}
