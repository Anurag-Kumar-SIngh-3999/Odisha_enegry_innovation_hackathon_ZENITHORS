"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { ConsumptionChart } from "@/components/charts/AnalyticsCharts";
import { useAuth } from "@/components/auth/AuthProvider";
import { Forecast, getForecast, runForecast } from "@/services/analytics";

export default function ForecastingPage() {
  const { user } = useAuth();
  const [forecast, setForecast] = useState<Forecast | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    getForecast(7)
      .then(setForecast)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleRun() {
    setRunning(true);
    setError("");
    try {
      setForecast(await runForecast(7));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to run forecasting");
    } finally {
      setRunning(false);
    }
  }

  const chartData = forecast?.points.map((point) => ({
    date: new Date(point.date).toLocaleDateString("en-IN", { month: "short", day: "numeric" }),
    kwh: point.actual ?? point.predicted,
  })) ?? [];

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Consumption forecasting" description="Ridge (weekday and weekly lag) or seasonal-naive, whichever validates better" />
      {user && ["ADMIN", "ANALYST"].includes(user.role) && (
        <button type="button" disabled={running} onClick={() => void handleRun()} className="mt-4 h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">
          {running ? "Running forecast…" : "Run forecast"}
        </button>
      )}
      {loading && <p role="status" className="mt-6 text-sm text-slate-500">Loading forecast...</p>}
      {error && <p className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {!loading && !error && forecast?.points.length === 0 && (
        <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="font-bold text-slate-950">No forecast points available</h2>
          <p className="mt-2 text-sm text-slate-500">Import enough chronological readings to generate a forecast.</p>
        </section>
      )}
      {!loading && !error && forecast && forecast.points.length > 0 && (
        <>
          <section className="mt-6 grid gap-4 sm:grid-cols-4">
            <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">MAE</p><p className="mt-2 text-2xl font-bold">{forecast.mae?.toFixed(1) ?? "—"}</p></article>
            <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">RMSE</p><p className="mt-2 text-2xl font-bold">{forecast.rmse?.toFixed(1) ?? "—"}</p></article>
            <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">MAPE</p><p className="mt-2 text-2xl font-bold">{forecast.mape !== null ? `${forecast.mape?.toFixed(1)}%` : "N/A"}</p></article>
            <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Baseline MAE</p><p className="mt-2 text-2xl font-bold">{forecast.baseline_mae?.toFixed(1) ?? "—"}</p></article>
          </section>
          <section className="mt-4 rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-bold">Test and forecast trend</h2>
            <div className="mt-5 h-[330px]"><ConsumptionChart data={chartData}/></div>
          </section>
        </>
      )}
    </main>
  );
}
