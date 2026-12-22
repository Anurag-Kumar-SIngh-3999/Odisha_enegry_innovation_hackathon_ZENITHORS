"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { DataTable } from "@/components/tables/DataTable";
import { useAuth } from "@/components/auth/AuthProvider";
import { getSegments, runSegmentation, Segment } from "@/services/analytics";

export default function SegmentationPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<Segment[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    getSegments(3)
      .then(setItems)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleRun() {
    setRunning(true);
    setError("");
    try {
      setItems(await runSegmentation(3));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to run segmentation");
    } finally {
      setRunning(false);
    }
  }

  const summaries = ["Low Consumption", "Moderate Consumption", "High Consumption"].map((label) => {
    const rows = items.filter((item) => item.segment_label === label);
    return { label, count: rows.length, average: rows.reduce((sum, row) => sum + (row.average_daily_consumption ?? 0), 0) / (rows.length || 1) };
  });

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Consumer segmentation" description="Standardised K-Means consumer profiles" />
      {user && ["ADMIN", "ANALYST"].includes(user.role) && (
        <button type="button" disabled={running} onClick={() => void handleRun()} className="mt-4 h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">
          {running ? "Running segmentation…" : "Run segmentation"}
        </button>
      )}
      {loading && <p role="status" className="mt-6 text-sm text-slate-500">Loading consumer profiles...</p>}
      {error && <p className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {!loading && !error && items.length === 0 && (
        <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="font-bold text-slate-950">No consumer profiles available</h2>
          <p className="mt-2 text-sm text-slate-500">Import readings for at least three meters to run segmentation.</p>
        </section>
      )}
      {!loading && !error && items.length > 0 && (
        <>
          <section className="mt-6 grid gap-4 md:grid-cols-3">
            {summaries.map((item) => (
              <article key={item.label} className="rounded-xl border border-slate-200 bg-white p-5">
                <StatusBadge tone={item.label === "High Consumption" ? "amber" : item.label === "Moderate Consumption" ? "blue" : "teal"}>{item.label}</StatusBadge>
                <p className="mt-4 text-2xl font-bold">{item.count} meters</p>
                <p className="mt-1 text-sm text-slate-500">Average: {item.average.toFixed(1)} kWh/day</p>
              </article>
            ))}
          </section>
          <section className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-white">
            <div className="px-5 py-4"><h2 className="font-bold">Segment profiles</h2></div>
            {items.length ? <DataTable columns={[{key:"meter",label:"Meter"},{key:"segment",label:"Segment"},{key:"average",label:"Average daily use",align:"right"},{key:"peak",label:"Peak use",align:"right"},{key:"variability",label:"Variability",align:"right"}]} rows={items.slice(0,100).map((item) => ({
              meter:item.meter_id, segment:item.segment_label, average:item.average_daily_consumption === null ? "—" : `${item.average_daily_consumption.toFixed(1)} kWh`, peak:item.peak_consumption === null ? "—" : `${item.peak_consumption.toFixed(1)} kWh`, variability:item.consumption_variability?.toFixed(1) ?? "—",
            }))}/> : <p className="px-5 pb-5 text-sm text-slate-500">No meter profiles are available.</p>}
          </section>
        </>
      )}
    </main>
  );
}
