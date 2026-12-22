"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { DataTable } from "@/components/tables/DataTable";
import { useAuth } from "@/components/auth/AuthProvider";
import { Anomaly, getAnomalies, runAnomalies } from "@/services/analytics";

export default function AnomaliesPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<Anomaly[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    getAnomalies()
      .then(setItems)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleRun() {
    setRunning(true);
    setError("");
    try {
      setItems(await runAnomalies());
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to run anomaly detection");
    } finally {
      setRunning(false);
    }
  }

  const rows = items.map((item) => ({
    meter: <span className="font-semibold text-slate-900">{item.meter_id}</span>,
    observation: item.anomaly_category.replace("_", " "),
    severity: <StatusBadge tone={item.severity === "high" ? "red" : item.severity === "medium" ? "amber" : "blue"}>{item.severity}</StatusBadge>,
    zscore: item.z_score?.toFixed(2) ?? "—",
    recorded: item.recorded_consumption === null ? "—" : `${item.recorded_consumption.toFixed(2)} kWh`,
  }));

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Anomaly monitoring" description="Z-Score analytical observations; field verification is required" />
      {user && ["ADMIN", "ANALYST"].includes(user.role) && (
        <button type="button" disabled={running} onClick={() => void handleRun()} className="mt-4 h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">
          {running ? "Running detection…" : "Run anomaly detection"}
        </button>
      )}
      {loading && <p className="mt-6 text-sm text-slate-500">Loading stored Z-Score results…</p>}
      {error && <p className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {!loading && !error && (
        <section className="mt-6 grid gap-4 sm:grid-cols-3">
          <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Analytical observations</p><p className="mt-2 text-3xl font-bold">{items.length}</p></article>
          <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Threshold</p><p className="mt-2 text-3xl font-bold">|Z| &gt; 3</p></article>
          <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Classification</p><p className="mt-2 text-lg font-bold text-amber-700">Not theft confirmed</p></article>
        </section>
      )}
      {!loading && !error && (
        <section className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-white">
          <div className="px-5 py-4"><h2 className="font-bold">Anomaly queue</h2></div>
          {rows.length ? (
            <DataTable columns={[{key:"meter",label:"Meter"},{key:"observation",label:"Category"},{key:"severity",label:"Severity"},{key:"zscore",label:"Z-Score",align:"right"},{key:"recorded",label:"Recorded",align:"right"}]} rows={rows}/>
          ) : <p className="px-5 pb-5 text-sm text-slate-500">No stored results match the threshold. An analyst can run detection to refresh them.</p>}
        </section>
      )}
    </main>
  );
}
