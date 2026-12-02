'use client';
import {useOfficerCopy} from '@/components/officer/officer-copy';
/** Maps only statuses actually produced by the backend (grievances.status, work_orders.state, insights severity/status). Unknown values fall back to a neutral pill showing the raw value. */
const TONE:Record<string,'neutral'|'teal'|'navy'|'amber'|'red'|'green'>={
  DRAFT:'neutral',
  ASSIGNED:'teal',
  AWAITING_CITIZEN:'navy',
  HUMAN_REVIEW:'amber',
  REOPENED:'amber',
  CLOSED:'green',
  CREATED:'teal',
  COMPLETED:'green',
  OVERDUE:'red',
  DUE_SOON:'amber',
  REVIEW_REQUIRED:'amber',
};
export default function StatusPill({label,tone,className}:{label:string;tone?:'neutral'|'teal'|'navy'|'amber'|'red'|'green';className?:string}){
  const {statusLabel}=useOfficerCopy();
  const color=tone||TONE[label]||'neutral';
  return <span className={`o-pill o-pill--${color}${className?' '+className:''}`}>{statusLabel(label)}</span>;
}
