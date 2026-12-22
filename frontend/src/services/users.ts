import { apiDelete, apiGet, apiPatch, apiPost } from "./api";
import { UserRole } from "./auth";

export interface ManagedUser {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  consumer_profile_id: number | null;
  field_profile_id: number | null;
}

export interface NewUser {
  full_name: string;
  email: string;
  password: string;
  role: UserRole;
  is_active: boolean;
}

export const getUsers = () => apiGet<ManagedUser[]>("/api/v1/users");
export const createUser = (user: NewUser) => apiPost<ManagedUser>("/api/v1/users", user);
export const updateUser = (id: number, patch: Partial<Pick<ManagedUser, "full_name" | "email" | "role" | "is_active">>) =>
  apiPatch<ManagedUser>(`/api/v1/users/${id}`, patch);
export const assignConsumerMeter = (id: number, meterId: string) =>
  apiPost<void>(`/api/v1/users/${id}/meters`, { meter_id: meterId });
export const unassignConsumerMeter = (id: number, meterId: string) =>
  apiDelete<void>(`/api/v1/users/${id}/meters/${encodeURIComponent(meterId)}`);
export const assignFieldMeter = (id: number, meterId: string) =>
  apiPost<{ field_user_id: number; meter_id: string }>(
    `/api/v1/users/${id}/field-assignments`,
    { meter_id: meterId },
  );
export const createConsumerBill = (id: number, bill: {
  bill_number: string;
  billing_period_start: string;
  billing_period_end: string;
  amount_due: number;
  amount_paid: number;
  due_date: string;
  status: "unpaid" | "partially_paid" | "paid" | "overdue";
}) => apiPost<{ id: number; bill_number: string; consumer_user_id: number; status: string }>(
  `/api/v1/users/${id}/bills`,
  bill,
);
