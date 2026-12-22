import { apiGet, apiPost } from "./api";

export interface Anomaly {
  meter_id: string;
  timestamp: string;
  recorded_consumption: number | null;
  expected_consumption: number | null;
  z_score: number | null;
  anomaly_category: string;
  severity: string;
  detection_explanation: string;
}

export interface Segment {
  meter_id: string;
  cluster_id: number;
  segment_label: string;
  average_daily_consumption: number | null;
  peak_consumption: number | null;
  night_consumption: number | null;
  consumption_variability: number | null;
  peak_to_average_ratio: number | null;
}

export interface ForecastPoint {
  date: string;
  actual?: number;
  predicted: number;
}

export interface Forecast {
  horizon: number;
  points: ForecastPoint[];
  mae: number | null;
  rmse: number | null;
  mape: number | null;
  baseline_mae: number | null;
}

export interface Consumption {
  total_consumption_kwh: number;
  average_daily_consumption_kwh: number;
  peak_interval_consumption_kwh: number;
  daily_trend: Array<{ date: string; kwh: number }>;
  hourly_distribution: Array<{ hour: string; kwh: number }>;
  meters: Array<{ meter_id: string; category: string | null; feeder: string | null; consumption_kwh: number }>;
  total_meters: number;
  page: number;
  page_size: number;
}

export interface PeakDemand {
  peak_interval_consumption_kwh: number;
  peak_timestamp: string | null;
  hourly_consumption: Array<{ hour: string; kwh: number }>;
  feeder_consumption: Array<{ feeder: string; consumption_kwh: number }>;
  data_note: string;
}

export interface Recommendation {
  id: number;
  title: string;
  reason: string;
  related_meter_or_feeder: string | null;
  priority: string;
  supporting_evidence: string | null;
  suggested_next_action: string;
  status: string;
  created_at: string;
}

export interface ConsumptionFilters {
  meterId?: string;
  category?: string;
  dateFrom?: string;
  dateTo?: string;
  page?: number;
  pageSize?: number;
}

export function getConsumption(filters: ConsumptionFilters = {}) {
  const query = new URLSearchParams();
  if (filters.meterId) query.set("meter_id", filters.meterId);
  if (filters.category) query.set("category", filters.category);
  if (filters.dateFrom) query.set("date_from", filters.dateFrom);
  if (filters.dateTo) query.set("date_to", filters.dateTo);
  if (filters.page) query.set("page", String(filters.page));
  if (filters.pageSize) query.set("page_size", String(filters.pageSize));
  return apiGet<Consumption>(`/api/v1/consumption${query.size ? `?${query}` : ""}`);
}

export const getAnomalies = (threshold = 3.5) =>
  apiGet<Anomaly[]>(`/api/v1/anomalies?threshold=${threshold}&limit=100`);
export const runAnomalies = (threshold = 3.5) =>
  apiPost<Anomaly[]>("/api/v1/anomalies/run", { threshold });
export const getSegments = (clusterCount = 3) =>
  apiGet<Segment[]>(`/api/v1/segmentation?cluster_count=${clusterCount}`);
export const runSegmentation = (clusterCount = 3) =>
  apiPost<Segment[]>("/api/v1/segmentation/run", { cluster_count: clusterCount });
export const getForecast = (horizon = 7) =>
  apiGet<Forecast>(`/api/v1/forecast?horizon=${horizon}`);
export const runForecast = (horizon = 7) =>
  apiPost<Forecast>("/api/v1/forecast/run", { horizon });
export const getPeakDemand = () => apiGet<PeakDemand>("/api/v1/peak-demand");
export const getRecommendations = () => apiGet<Recommendation[]>("/api/v1/recommendations");
