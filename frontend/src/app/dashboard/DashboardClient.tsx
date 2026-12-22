"use client";

import { useEffect, useState } from "react";
import { Activity, Gauge, Grid2X2, Layers3, Database, TrendingUp, Zap } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { CategoryChart, ConsumptionChart, DemandChart } from "@/components/charts/AnalyticsCharts";
import { getDashboardSummary, DashboardSummary } from "@/services/dashboard";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getDashboardSummary()
      .then(setSummary)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <main className="p-4 sm:p-6 lg:p-8">
        <PageHeader title="Pilot overview" description="Loading dashboard data from Smart-meter Analysis API" />
        <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <div key={index} className="h-32 animate-pulse rounded-xl border border-slate-200 bg-slate-100" />
          ))}
        </div>
      </main>
    );
  }

  if (error) {
    return (
      <main className="p-4 sm:p-6 lg:p-8">
        <PageHeader title="Pilot overview" description="Dashboard API status" />
        <div className="mt-6 rounded-xl border border-red-200 bg-red-50 p-5">
          <h2 className="font-bold text-red-800">Unable to load dashboard data</h2>
          <p className="mt-2 text-sm text-red-700">{error}</p>
          <p className="mt-2 text-sm text-red-700">Verify that FastAPI is running and NEXT_PUBLIC_API_URL is configured.</p>
        </div>
      </main>
    );
  }

  if (!summary) return null;

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Pilot overview" description="Smart meter performance and energy intelligence summary" />
      <section className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <KpiCard label="Total smart meters" value={summary.total_smart_meters.toLocaleString()} detail="Database meter inventory" icon={Database} tone="blue" />
        <KpiCard label="Total consumption" value={`${(summary.total_energy_kwh / 1000).toLocaleString(undefined, { maximumFractionDigits: 1 })} MWh`} detail="From stored meter readings" icon={Zap} tone="teal" />
        <KpiCard label="Average daily consumption" value={`${summary.average_daily_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh`} detail="Calculated from stored readings" icon={TrendingUp} />
        <KpiCard label="Peak interval consumption" value={`${summary.peak_interval_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh`} detail="Highest recorded synchronized interval total" icon={Gauge} tone="amber" />
        <KpiCard label="Active anomalies" value={summary.active_anomalies.toLocaleString()} detail="Database analytical results" icon={Activity} tone="amber" />
        <KpiCard label="Consumer segments" value={summary.consumer_segments.toLocaleString()} detail="Distinct segment assignments" icon={Layers3} tone="violet" />
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]">
          <article className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex items-center justify-between">
              <div><h2 className="font-bold text-slate-950">Daily consumption</h2><p className="mt-1 text-xs text-slate-500">Stored trend · kWh</p></div>
              <Grid2X2 className="h-5 w-5 text-slate-400" />
            </div>
            {summary.daily_consumption.length ? (
              <div className="mt-5 h-[260px]"><ConsumptionChart data={summary.daily_consumption} /></div>
            ) : <p className="mt-6 text-sm text-slate-500">No readings in the last seven days.</p>}
          </article>
          <article className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-bold text-slate-950">Consumer categories</h2>
            {summary.category_distribution.length ? (
              <>
                <CategoryChart data={summary.category_distribution} />
                <div className="grid grid-cols-2 gap-2">
                  {summary.category_distribution.map((item) => (
                    <div key={item.name} className="flex items-center gap-2 text-xs text-slate-600">
                      <span className="h-2 w-2 rounded-full" style={{ background: item.fill }} />
                      <span>{item.name}</span><span className="ml-auto font-semibold text-slate-900">{item.value}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : <p className="mt-5 text-sm text-slate-500">No category assignments available.</p>}
          </article>
        </section>

      <section className="mt-4 rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-bold text-slate-950">Hourly demand</h2>
          <p className="mt-1 text-xs text-slate-500">Stored energy by hour · kWh</p>
          {summary.hourly_demand.length ? (
            <div className="mt-5 h-[230px]"><DemandChart data={summary.hourly_demand} /></div>
          ) : <p className="mt-6 text-sm text-slate-500">No readings are available to calculate hourly usage.</p>}
      </section>
    </main>
  );
}
