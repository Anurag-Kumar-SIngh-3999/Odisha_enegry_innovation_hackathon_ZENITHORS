import { apiGet, apiPatch, apiPost } from "./api";

export interface Meter {
  meter_id: string;
  feeder_code: string | null;
  consumer_category: string | null;
  location: string | null;
  status: string;
  installed_at: string | null;
}

export interface MeterListResponse {
  items: Meter[];
  total: number;
  page: number;
  page_size: number;
}

export interface NewMeter {
  meter_id: string;
  feeder_code?: string | null;
  consumer_category?: string | null;
  location?: string | null;
  status: string;
}

export type MeterUpdate = Partial<Pick<NewMeter, "feeder_code" | "consumer_category" | "location" | "status">>;

export function getMeters(params: { page?: number; pageSize?: number; search?: string; category?: string } = {}) {
  const query = new URLSearchParams();
  if (params.page) query.set("page", String(params.page));
  if (params.pageSize) query.set("page_size", String(params.pageSize));
  if (params.search) query.set("search", params.search);
  if (params.category) query.set("category", params.category);
  const suffix = query.toString();
  return apiGet<MeterListResponse>(`/api/v1/meters${suffix ? `?${suffix}` : ""}`);
}

export const createMeter = (meter: NewMeter) =>
  apiPost<Meter>("/api/v1/meters", meter);
export const updateMeter = (meterId: string, patch: MeterUpdate) =>
  apiPatch<Meter>(`/api/v1/meters/${encodeURIComponent(meterId)}`, patch);
