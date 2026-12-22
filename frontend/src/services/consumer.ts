import { apiGet } from "./api";
import { Consumption, Recommendation } from "./analytics";
import { Meter } from "./meters";

export interface ConsumerDashboard {
  consumer_number: string;
  linked_meters: number;
  total_consumption_kwh: number;
  average_daily_consumption_kwh: number;
  peak_interval_consumption_kwh: number;
  daily_trend: Array<{ date: string; kwh: number }>;
}

export interface ConsumerBill {
  id: number;
  bill_number: string;
  billing_period_start: string;
  billing_period_end: string;
  amount_due: string;
  amount_paid: string;
  due_date: string;
  status: string;
  created_at: string;
}

export const getConsumerDashboard = () =>
  apiGet<ConsumerDashboard>("/api/v1/consumer/dashboard");
export const getConsumerConsumption = () =>
  apiGet<Consumption>("/api/v1/consumer/consumption");
export const getConsumerMeters = () =>
  apiGet<Meter[]>("/api/v1/consumer/meters");
export const getConsumerBills = () =>
  apiGet<ConsumerBill[]>("/api/v1/consumer/bills");
export const getConsumerRecommendations = () =>
  apiGet<Recommendation[]>("/api/v1/consumer/recommendations");
