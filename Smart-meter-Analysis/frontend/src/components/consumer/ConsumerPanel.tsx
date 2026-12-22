"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { Consumption, Recommendation } from "@/services/analytics";
import {
  ConsumerBill,
  ConsumerDashboard,
  getConsumerBills,
  getConsumerConsumption,
  getConsumerDashboard,
  getConsumerMeters,
  getConsumerRecommendations,
} from "@/services/consumer";
import { Meter } from "@/services/meters";

export type ConsumerSection = "dashboard" | "consumption" | "bills" | "meters" | "recommendations";

const sectionTitles: Record<ConsumerSection, string> = {
  dashboard: "My electricity dashboard",
  consumption: "My consumption",
  bills: "My bills",
  meters: "My linked meters",
  recommendations: "My energy recommendations",
};

function Table({ headers, rows }: { headers: string[]; rows: string[][] }) {
  if (!rows.length) return <p className="p-5 text-sm text-slate-500">No records are available.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500">
          <tr>{headers.map((header) => <th key={header} className="px-4 py-3 font-semibold">{header}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((row, index) => (
            <tr key={`${row[0]}-${index}`} className="text-slate-700">
              {row.map((cell, cellIndex) => <td key={cellIndex} className="px-4 py-3">{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ConsumerPanel({ section }: { section: ConsumerSection }) {
  const [dashboard, setDashboard] = useState<ConsumerDashboard | null>(null);
  const [consumption, setConsumption] = useState<Consumption | null>(null);
  const [bills, setBills] = useState<ConsumerBill[]>([]);
  const [meters, setMeters] = useState<Meter[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        switch (section) {
          case "dashboard":
            setDashboard(await getConsumerDashboard());
            break;
          case "consumption":
            setConsumption(await getConsumerConsumption());
            break;
          case "bills":
            setBills(await getConsumerBills());
            break;
          case "meters":
            setMeters(await getConsumerMeters());
            break;
          case "recommendations":
            setRecommendations(await getConsumerRecommendations());
            break;
        }
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "Unable to load your account data");
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [section]);

  const trends = section === "dashboard"
    ? dashboard?.daily_trend ?? []
    : consumption?.daily_trend ?? [];
  const table = section === "consumption"
    ? {
        headers: ["Meter", "Category", "Feeder", "Consumption (kWh)"],
        rows: (consumption?.meters ?? []).map((meter) => [
          meter.meter_id,
          meter.category ?? "—",
          meter.feeder ?? "—",
          meter.consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 2 }),
        ]),
      }
    : section === "bills"
      ? {
          headers: ["Bill", "Period", "Amount due", "Paid", "Due date", "Status"],
          rows: bills.map((bill) => [
            bill.bill_number,
            `${new Date(bill.billing_period_start).toLocaleDateString()} – ${new Date(bill.billing_period_end).toLocaleDateString()}`,
            bill.amount_due,
            bill.amount_paid,
            new Date(bill.due_date).toLocaleDateString(),
            bill.status.replaceAll("_", " "),
          ]),
        }
      : section === "meters"
        ? {
            headers: ["Meter", "Feeder", "Category", "Location", "Status"],
            rows: meters.map((meter) => [
              meter.meter_id,
              meter.feeder_code ?? "—",
              meter.consumer_category ?? "—",
              meter.location ?? "—",
              meter.status,
            ]),
          }
        : section === "recommendations"
          ? {
              headers: ["Recommendation", "Reason", "Priority", "Next action"],
              rows: recommendations.map((item) => [
                item.title,
                item.reason,
                item.priority,
                item.suggested_next_action,
              ]),
            }
          : {
              headers: ["Day", "Consumption (kWh)"],
              rows: trends.map((item) => [
                item.date,
                item.kwh.toLocaleString(undefined, { maximumFractionDigits: 2 }),
              ]),
            };

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title={sectionTitles[section]} description="Information is limited to your authenticated consumer account." />
      {error && <p role="alert" className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {loading ? (
        <p role="status" className="mt-6 text-sm text-slate-500">Loading your information…</p>
      ) : (
        <>
          {(section === "dashboard" || section === "consumption") && (
            <section className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <article className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Consumer account</p>
                <p className="mt-2 text-lg font-bold">{dashboard?.consumer_number ?? "Personal account"}</p>
              </article>
              <article className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Linked meters</p>
                <p className="mt-2 text-lg font-bold">{dashboard?.linked_meters ?? consumption?.total_meters ?? 0}</p>
              </article>
              <article className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Total consumption</p>
                <p className="mt-2 text-lg font-bold">{(dashboard?.total_consumption_kwh ?? consumption?.total_consumption_kwh ?? 0).toLocaleString(undefined, { maximumFractionDigits: 2 })} kWh</p>
              </article>
              <article className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Peak interval use</p>
                <p className="mt-2 text-lg font-bold">{(dashboard?.peak_interval_consumption_kwh ?? consumption?.peak_interval_consumption_kwh ?? 0).toLocaleString(undefined, { maximumFractionDigits: 2 })} kWh</p>
              </article>
            </section>
          )}
          <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
            <Table headers={table.headers} rows={table.rows} />
          </section>
        </>
      )}
    </main>
  );
}
