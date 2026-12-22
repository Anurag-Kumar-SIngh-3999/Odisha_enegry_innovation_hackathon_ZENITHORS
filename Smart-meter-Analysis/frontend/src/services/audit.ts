import { apiGet } from "./api";

export interface AuditLogRecord {
  id: number;
  actor_user_id: number;
  action: string;
  resource_type: string;
  resource_id: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export const getAuditLogs = () => apiGet<AuditLogRecord[]>("/api/v1/audit-logs?limit=200");
