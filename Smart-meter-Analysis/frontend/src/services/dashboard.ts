import { apiGet } from "./api";

export interface DashboardSummary {
  total_smart_meters: number;
  total_energy_kwh: number;
  average_daily_consumption_kwh: number;
  peak_interval_consumption_kwh: number;
  active_anomalies: number;
  consumer_segments: number;
  daily_consumption: Array<{ date: string; kwh: number }>;
  hourly_demand: Array<{ hour: string; kwh: number }>;
  category_distribution: Array<{ name: string; value: number; fill: string }>;
  data_source: string;
}

export function getDashboardSummary() {
  return apiGet<DashboardSummary>("/api/v1/dashboard/summary");
}
