import type {CaseMemoryResult, IncidentGroupDetail, Insights, Notification, SlaAlert} from '@/lib/api';
import type {DecisionTrail} from './command-api';

export type LoadResult<T> = {data?: T; error?: unknown};
export type MemoryRecord = Omit<CaseMemoryResult['supporting_cases'][number], 'score' | 'resolution_text'> & {
  score: number | null; dense_score?: number | null; bm25_score?: number | null;
  rrf_score?: number | null; retrieval_explanation?: string;
};
export type MemoryResult = Omit<CaseMemoryResult, 'supporting_cases'> & {
  grievance_id: string; ranking_method?: string; supporting_cases: MemoryRecord[];
};
export type RadarCandidate = {
  candidate_id: string; category_id: string; grievance_ids: string[]; count: number; status: string;
  severity: string; reason: string; urgency_reasons: string[]; signals: string[];
  evidence: {
    geographic_matches: string[]; temporal_span_hours: number; temporal_window_hours: number;
    semantic_pair_count: number; semantic_mean_cosine: number; candidate_score: number;
    semantic_thresholds: number[]; pairs: Array<{similarity: number; threshold: number; span_hours: number; geo_match: string}>;
  };
};
export type DeadlineAlert = SlaAlert & {alert_key: string; risk_score: number; risk_level: string; risk_reasons: string[]; uncertainty: string[]};
export type IntelligenceReport = Omit<Insights, 'incident_candidates' | 'sla_alerts'> & {
  incident_candidates: RadarCandidate[]; sla_alerts: DeadlineAlert[];
  incident_analysis?: {analysis_mode: string; semantic_available: boolean | null; truncated?: boolean};
};
export type IncidentRecord = IncidentGroupDetail;
export type NotificationFeed = {notifications: Notification[]};
export type AccountabilityFeed = DecisionTrail;

const eventTypes = [
  ['mock-webhook-dispatched', 'Local assignment dispatch'],
  ['case-confirmed', 'Grievance confirmed'],
  ['work-order-completed', 'Completion assertion recorded'],
  ['review-approved', 'Human review approved'],
  ['dispute', 'Disputed resolution'],
  ['partial_resolution', 'Partially resolved'],
  ['resolution-citizen-confirmed', 'Citizen-verified resolution'],
  ['resolution-human-review-required', 'Human review is required.'],
  ['human-approved-resolution', 'Protected closure approved'],
  ['repeat-resolution-failure', 'Repeated resolution failure'],
  ['jurisdiction-resolved-by-citizen', 'Citizen updated jurisdiction'],
  ['evidence-submitted', 'Evidence submitted'],
] as const;

export function notificationType(row: Notification) {
  const type = row.event_key?.split(':', 1)[0];
  return eventTypes.find(([event]) => event === type)?.[1] ?? (row.channel === 'sla_rescue' ? 'SLA Alerts' : 'Operational notification');
}
