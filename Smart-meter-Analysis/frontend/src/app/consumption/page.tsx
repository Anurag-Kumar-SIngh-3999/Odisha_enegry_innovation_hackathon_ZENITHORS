"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Activity, Gauge, Zap } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { ConsumptionChart, DemandChart } from "@/components/charts/AnalyticsCharts";
import { DataTable } from "@/components/tables/DataTable";
import { useAuth } from "@/components/auth/AuthProvider";
import { Consumption, ConsumptionFilters, getConsumption } from "@/services/analytics";
import { getMeters, Meter } from "@/services/meters";

export default function ConsumptionPage() {
  const { user } = useAuth();
  const [meters, setMeters] = useState<Meter[]>([]);
  const [meterError, setMeterError] = useState("");
  const [meterId, setMeterId] = useState("");
  const [category, setCategory] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [data, setData] = useState<Consumption | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback((activeFilters: ConsumptionFilters) => {
    setLoading(true);
    setError("");
    getConsumption({ pageSize: 200, ...activeFilters })
      .then(setData)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (user?.role !== "OFFICER") {
      getMeters({ pageSize: 200 })
        .then((response) => setMeters(response.items))
        .catch((requestError: Error) => setMeterError(requestError.message));
    }
    getConsumption({ pageSize: 200 })
      .then(setData)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, [user?.role]);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextFilters = {
      meterId: meterId || undefined,
      category: category || undefined,
      dateFrom: dateFrom || undefined,
      dateTo: dateTo || undefined,
    };
    loadData(nextFilters);
  }

  function exportCsv() {
    if (!data || data.meters.length === 0 || user?.role === "OFFICER") return;
    const rows = [
      ["meter_id", "consumer_category", "feeder_id", "consumption_kwh"],
      ...data.meters.map((item) => [
        item.meter_id,
        item.category ?? "",
        item.feeder ?? "",
        item.consumption_kwh.toString(),
      ]),
    ];
    const csv = rows.map((row) => row.map((field) => `"${field.replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "gridwise-consumption.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Consumption analytics" description={user?.role === "OFFICER" ? "Utility-level consumption aggregates; meter-level details are restricted" : "Consumption aggregates from imported meter readings"} onExport={user?.role === "OFFICER" ? undefined : exportCsv} />
      <form onSubmit={applyFilters} className="mt-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
        {user?.role !== "OFFICER" && (
          <select aria-label="Meter" className="h-10 rounded-lg border border-slate-200 px-3 text-sm" value={meterId} onChange={(event) => setMeterId(event.target.value)}>
            <option value="">All meters</option>
            {meters.map((meter) => <option key={meter.meter_id} value={meter.meter_id}>{meter.meter_id}</option>)}
          </select>
        )}
        <input aria-label="Category" className="h-10 rounded-lg border border-slate-200 px-3 text-sm" placeholder="All categories" value={category} onChange={(event) => setCategory(event.target.value)} />
        <input aria-label="From date" type="date" className="h-10 rounded-lg border border-slate-200 px-3 text-sm" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} />
        <input aria-label="To date" type="date" className="h-10 rounded-lg border border-slate-200 px-3 text-sm" value={dateTo} onChange={(event) => setDateTo(event.target.value)} />
        <button type="submit" className="h-10 rounded-lg bg-slate-900 text-sm font-semibold text-white">Apply filters</button>
      </form>
      {meterError && user?.role !== "OFFICER" && <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">Meter filter list unavailable: {meterError}</p>}
      {error && <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">Unable to load consumption: {error}</p>}
      {loading && <p role="status" className="mt-4 text-sm text-slate-500">Loading consumption data…</p>}
      {!loading && !error && data && (
        <>
          <section className="mt-4 grid gap-4 sm:grid-cols-3">
            <KpiCard label="Total consumption" value={`${(data.total_consumption_kwh / 1000).toLocaleString(undefined, { maximumFractionDigits: 2 })} MWh`} detail="Across readings matching the filters" icon={Zap} />
            <KpiCard label="Average daily consumption" value={`${data.average_daily_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 2 })} kWh`} detail="Per observed calendar day" icon={Activity} tone="blue" />
            <KpiCard label="Peak interval consumption" value={`${data.peak_interval_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 2 })} kWh`} detail="Largest synchronized timestamp total" icon={Gauge} tone="amber" />
          </section>
          {data.total_consumption_kwh === 0 ? (
            <section className="mt-4 rounded-xl border border-slate-200 bg-white p-6">
              <h2 className="font-bold text-slate-950">No readings match these filters</h2>
              <p className="mt-2 text-sm text-slate-500">Import a validated CSV dataset or adjust the selected filters.</p>
            </section>
          ) : (
            <>
              <section className="mt-4 grid gap-4 xl:grid-cols-2">
                <article className="rounded-xl border border-slate-200 bg-white p-5"><h2 className="font-bold">Daily consumption trend</h2><div className="mt-5 h-[280px]"><ConsumptionChart data={data.daily_trend} /></div></article>
                <article className="rounded-xl border border-slate-200 bg-white p-5"><h2 className="font-bold">Hourly energy distribution</h2><div className="mt-5 h-[280px]"><DemandChart data={data.hourly_distribution} /></div></article>
              </section>
              {user?.role !== "OFFICER" ? <section className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-white">
                <div className="px-5 py-4"><h2 className="font-bold">Consumer-wise consumption</h2><p className="mt-1 text-xs text-slate-500">Showing {data.meters.length} of {data.total_meters} meters</p></div>
                <DataTable columns={[{key:"meter",label:"Meter ID"},{key:"category",label:"Category"},{key:"feeder",label:"Feeder"},{key:"consumption",label:"Consumption",align:"right"}]} rows={data.meters.map((item) => ({
                  meter:item.meter_id, category:item.category ?? "Unclassified", feeder:item.feeder ?? "—", consumption:`${item.consumption_kwh.toFixed(3)} kWh`,
                }))} />
              </section> : <p className="mt-4 text-xs text-slate-500">Utility aggregates omit meter-level identifiers.</p>}
            </>
          )}
        </>
      )}
    </main>
  );
}
