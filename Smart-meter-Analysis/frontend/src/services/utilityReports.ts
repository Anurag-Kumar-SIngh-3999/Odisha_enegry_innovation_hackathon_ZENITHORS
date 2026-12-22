import { apiGet } from "./api";
import { DashboardSummary, getDashboardSummary } from "./dashboard";

export interface AnomalySummary {
  total: number;
  by_severity: Array<{ severity: string; count: number }>;
  by_category: Array<{ category: string; count: number }>;
}

export interface SegmentSummary {
  cluster_id: number;
  segment_label: string;
  meter_count: number;
  average_daily_consumption: number | null;
  peak_consumption: number | null;
  night_consumption: number | null;
}

export const getAnomalySummary = () =>
  apiGet<AnomalySummary>("/api/v1/anomalies/summary");
export const getSegmentSummary = () =>
  apiGet<SegmentSummary[]>("/api/v1/segmentation/summary");
export { getDashboardSummary };
export type { DashboardSummary };
