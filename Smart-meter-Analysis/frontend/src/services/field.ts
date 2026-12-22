import { apiGet, apiPatch, apiPost } from "./api";

export interface FieldMeter {
  meter_id: string;
  feeder_code: string | null;
  location: string | null;
  status: string;
}

export interface InspectionTask {
  id: number;
  meter_id: string;
  title: string;
  description: string | null;
  status: string;
  due_date: string | null;
  observations: string | null;
  created_at: string;
  updated_at: string;
}

export interface MeterEvent {
  id: number;
  meter_id: string;
  event_type: string;
  description: string;
  occurred_at: string;
}

export interface PowerFailureReport {
  id: number;
  meter_id: string;
  description: string;
  status: string;
  reported_at: string;
}

export interface FieldActivityReport {
  id: number;
  meter_id: string | null;
  summary: string;
  submitted_at: string;
}

export const getAssignedMeters = () => apiGet<FieldMeter[]>("/api/v1/field/meters");
export const getInspectionTasks = () => apiGet<InspectionTask[]>("/api/v1/field/tasks");
export const updateInspectionTask = (
  id: number,
  update: { status?: string; observations?: string },
) => apiPatch<InspectionTask>(`/api/v1/field/tasks/${id}`, update);
export const createInspectionTask = (
  field_user_id: number,
  meter_id: string,
  title: string,
) => apiPost<InspectionTask>("/api/v1/field/tasks", { field_user_id, meter_id, title });
export const getPowerFailures = () =>
  apiGet<PowerFailureReport[]>("/api/v1/field/power-failures");
export const reportPowerFailure = (meter_id: string, description: string) =>
  apiPost<PowerFailureReport>("/api/v1/field/power-failures", { meter_id, description });
export const getFieldActivityReports = () =>
  apiGet<FieldActivityReport[]>("/api/v1/field/activity-reports");
export const submitFieldActivityReport = (summary: string, meter_id?: string) =>
  apiPost<FieldActivityReport>("/api/v1/field/activity-reports", {
    summary,
    ...(meter_id ? { meter_id } : {}),
  });
export const getMeterEvents = (meterId: string) =>
  apiGet<MeterEvent[]>(`/api/v1/field/meters/${encodeURIComponent(meterId)}/events`);
