"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { DemandChart } from "@/components/charts/AnalyticsCharts";
import { DataTable } from "@/components/tables/DataTable";
import { getPeakDemand, PeakDemand } from "@/services/analytics";

export default function PeakDemandPage() {
  const [data, setData] = useState<PeakDemand | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getPeakDemand()
      .then(setData)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Peak energy analysis" description="Energy readings are shown in kWh; interval duration is needed to calculate kW demand." />
      {loading && <p role="status" className="mt-6 text-sm text-slate-500">Loading peak energy data…</p>}
      {error && <p role="alert" className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {!loading && !error && data && (
        <>
          {data.hourly_consumption.length === 0 ? (
            <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6">
              <h2 className="font-bold text-slate-950">No meter readings available</h2>
              <p className="mt-2 text-sm text-slate-500">Import readings to see hourly and feeder consumption patterns.</p>
            </section>
          ) : (
            <>
              <section className="mt-6 grid gap-4 sm:grid-cols-2">
                <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Peak interval consumption</p><p className="mt-2 text-3xl font-bold">{data.peak_interval_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 2 })} kWh</p><p className="mt-1 text-xs text-slate-500">{data.peak_timestamp ? new Date(data.peak_timestamp).toLocaleString() : "No peak timestamp"}</p></article>
                <article className="rounded-xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Demand unit limitation</p><p className="mt-2 text-sm leading-6 text-slate-700">{data.data_note}</p></article>
              </section>
              <section className="mt-4 grid gap-4 xl:grid-cols-[1.4fr_1fr]">
                <article className="rounded-xl border border-slate-200 bg-white p-5"><h2 className="font-bold">Hourly energy distribution</h2><div className="mt-5 h-[290px]"><DemandChart data={data.hourly_consumption} /></div></article>
                <article className="overflow-hidden rounded-xl border border-slate-200 bg-white"><div className="px-5 py-4"><h2 className="font-bold">Feeder consumption</h2><p className="mt-1 text-xs text-slate-500">Total imported energy per feeder · kWh</p></div><DataTable columns={[{key:"feeder",label:"Feeder"},{key:"consumption",label:"Total kWh",align:"right"}]} rows={data.feeder_consumption.map((item) => ({feeder:item.feeder,consumption:item.consumption_kwh.toFixed(2)}))}/></article>
              </section>
            </>
          )}
        </>
      )}
    </main>
  );
}
