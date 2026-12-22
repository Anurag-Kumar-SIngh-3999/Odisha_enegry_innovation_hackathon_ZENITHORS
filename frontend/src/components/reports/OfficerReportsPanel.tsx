"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import {
  AnomalySummary,
  DashboardSummary,
  SegmentSummary,
  getAnomalySummary,
  getDashboardSummary,
  getSegmentSummary,
} from "@/services/utilityReports";

export type OfficerReportSection = "overview" | "anomalies" | "segments";

const titles: Record<OfficerReportSection, string> = {
  overview: "Utility reports",
  anomalies: "Anomaly summary",
  segments: "Consumer segmentation summary",
};

function SummaryTable({ headers, rows }: { headers: string[]; rows: string[][] }) {
  if (!rows.length) return <p className="p-5 text-sm text-slate-500">No stored results are available yet.</p>;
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

export function OfficerReportsPanel({ section }: { section: OfficerReportSection }) {
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalySummary | null>(null);
  const [segments, setSegments] = useState<SegmentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        if (section === "overview") {
          const [dashboardData, anomalyData, segmentData] = await Promise.all([
            getDashboardSummary(),
            getAnomalySummary(),
            getSegmentSummary(),
          ]);
          if (!active) return;
          setDashboard(dashboardData);
          setAnomalies(anomalyData);
          setSegments(segmentData);
        } else if (section === "anomalies") {
          setAnomalies(await getAnomalySummary());
        } else {
          setSegments(await getSegmentSummary());
        }
      } catch (requestError) {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load utility reports");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, [section]);

  const anomalyRows = anomalies?.by_severity.map((item) => [item.severity, String(item.count)]) ?? [];
  const segmentRows = segments.map((item) => [
    item.segment_label,
    String(item.meter_count),
    item.average_daily_consumption === null ? "—" : item.average_daily_consumption.toFixed(2),
    item.peak_consumption === null ? "—" : item.peak_consumption.toFixed(2),
    item.night_consumption === null ? "—" : item.night_consumption.toFixed(2),
  ]);

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title={titles[section]} description="Utility-level summaries only; consumer-level identities and billing details are not included." />
      {error && <p role="alert" className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {loading ? (
        <p role="status" className="mt-6 text-sm text-slate-500">Loading utility reports…</p>
      ) : (
        <>
          {section === "overview" && dashboard && (
            <section className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {[
                ["Meters in service", dashboard.total_smart_meters.toLocaleString()],
                ["Recorded energy", `${dashboard.total_energy_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh`],
                ["Active anomalies", dashboard.active_anomalies.toLocaleString()],
                ["Segment groups", segments.length.toLocaleString()],
              ].map(([label, value]) => (
                <article key={label} className="rounded-xl border border-slate-200 bg-white p-5">
                  <p className="text-sm text-slate-500">{label}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-950">{value}</p>
                </article>
              ))}
            </section>
          )}
          {section !== "segments" && (
            <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
              <div className="border-b border-slate-100 p-4">
                <h2 className="font-semibold text-slate-900">Anomalies by severity</h2>
                <p className="mt-1 text-xs text-slate-500">Total stored results: {anomalies?.total ?? 0}</p>
              </div>
              <SummaryTable headers={["Severity", "Result count"]} rows={anomalyRows} />
            </section>
          )}
          {section !== "anomalies" && (
            <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
              <div className="border-b border-slate-100 p-4"><h2 className="font-semibold text-slate-900">Segment profile averages</h2></div>
              <SummaryTable headers={["Segment", "Meters", "Avg daily kWh", "Peak kWh", "Night kWh"]} rows={segmentRows} />
            </section>
          )}
        </>
      )}
    </main>
  );
}
