"use client";

import { FormEvent, useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import {
  FieldActivityReport,
  FieldMeter,
  InspectionTask,
  MeterEvent,
  PowerFailureReport,
  getAssignedMeters,
  getFieldActivityReports,
  getInspectionTasks,
  getMeterEvents,
  getPowerFailures,
  reportPowerFailure,
  submitFieldActivityReport,
  updateInspectionTask,
} from "@/services/field";

export type FieldSection = "dashboard" | "meters" | "events" | "failures" | "tasks" | "reports";

const titles: Record<FieldSection, string> = {
  dashboard: "Field operations dashboard",
  meters: "Assigned meters",
  events: "Assigned meter events",
  failures: "Power failure reports",
  tasks: "Inspection tasks",
  reports: "Field activity reports",
};

function Table({ headers, rows }: { headers: string[]; rows: string[][] }) {
  if (!rows.length) return <p className="p-5 text-sm text-slate-500">No assigned records are available.</p>;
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

export function FieldPanel({ section }: { section: FieldSection }) {
  const [meters, setMeters] = useState<FieldMeter[]>([]);
  const [tasks, setTasks] = useState<InspectionTask[]>([]);
  const [events, setEvents] = useState<MeterEvent[]>([]);
  const [failures, setFailures] = useState<PowerFailureReport[]>([]);
  const [reports, setReports] = useState<FieldActivityReport[]>([]);
  const [selectedMeter, setSelectedMeter] = useState("");
  const [description, setDescription] = useState("");
  const [summary, setSummary] = useState("");
  const [observations, setObservations] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    getAssignedMeters()
      .then((items) => {
        if (!active) return;
        setMeters(items);
        setSelectedMeter((current) => current || items[0]?.meter_id || "");
      })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load assigned meters");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const loadSection = async () => {
      try {
        if (section === "tasks" || section === "dashboard") setTasks(await getInspectionTasks());
        if (section === "failures" || section === "dashboard") setFailures(await getPowerFailures());
        if (section === "reports") setReports(await getFieldActivityReports());
      } catch (requestError) {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load field records");
      }
    };
    void loadSection();
    return () => { active = false; };
  }, [section]);

  useEffect(() => {
    if (section !== "events" || !selectedMeter) return;
    let active = true;
    getMeterEvents(selectedMeter)
      .then((items) => { if (active) setEvents(items); })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load meter events");
      });
    return () => { active = false; };
  }, [section, selectedMeter]);

  async function handleTaskUpdate(task: InspectionTask, status?: string) {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateInspectionTask(task.id, {
        ...(status ? { status } : {}),
        ...(observations[task.id] ? { observations: observations[task.id] } : {}),
      });
      setTasks((current) => current.map((item) => item.id === updated.id ? updated : item));
      setNotice(`Inspection task ${updated.id} updated.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to update inspection task");
    } finally {
      setSaving(false);
    }
  }

  async function handleFailure(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedMeter || !description.trim()) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await reportPowerFailure(selectedMeter, description.trim());
      setFailures((current) => [result, ...current]);
      setDescription("");
      setNotice("Power failure report submitted.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to submit power failure report");
    } finally {
      setSaving(false);
    }
  }

  async function handleActivityReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!summary.trim()) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await submitFieldActivityReport(summary.trim(), selectedMeter || undefined);
      setReports((current) => [result, ...current]);
      setSummary("");
      setNotice("Field activity report submitted.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to submit field activity report");
    } finally {
      setSaving(false);
    }
  }

  const table = section === "meters"
    ? {
        headers: ["Meter", "Feeder", "Location", "Status"],
        rows: meters.map((meter) => [meter.meter_id, meter.feeder_code ?? "—", meter.location ?? "—", meter.status]),
      }
    : section === "events"
      ? {
          headers: ["Date", "Meter", "Event", "Description"],
          rows: events.map((item) => [new Date(item.occurred_at).toLocaleString(), item.meter_id, item.event_type, item.description]),
        }
      : section === "failures"
        ? {
            headers: ["Reported", "Meter", "Description", "Status"],
            rows: failures.map((item) => [new Date(item.reported_at).toLocaleString(), item.meter_id, item.description, item.status]),
          }
        : section === "reports"
          ? {
              headers: ["Submitted", "Meter", "Activity"],
              rows: reports.map((item) => [new Date(item.submitted_at).toLocaleString(), item.meter_id ?? "General", item.summary]),
            }
          : {
              headers: ["Task", "Meter", "Status", "Due"],
              rows: tasks.map((item) => [item.title, item.meter_id, item.status.replaceAll("_", " "), item.due_date ? new Date(item.due_date).toLocaleDateString() : "—"]),
            };

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title={titles[section]} description="Operational records are restricted to meters and tasks assigned to your account." />
      {error && <p role="alert" className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {notice && <p role="status" className="mt-5 rounded-lg border border-teal-200 bg-teal-50 p-4 text-sm text-teal-800">{notice}</p>}
      {loading ? (
        <p role="status" className="mt-6 text-sm text-slate-500">Loading assigned work…</p>
      ) : (
        <>
          {section === "dashboard" && (
            <section className="mt-6 grid gap-3 sm:grid-cols-3">
              {[
                ["Assigned meters", meters.length],
                ["Open inspections", tasks.filter((task) => task.status !== "completed").length],
                ["Power failure reports", failures.length],
              ].map(([label, value]) => (
                <article key={label} className="rounded-xl border border-slate-200 bg-white p-5">
                  <p className="text-sm text-slate-500">{label}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-950">{value}</p>
                </article>
              ))}
            </section>
          )}
          {(section === "events" || section === "failures" || section === "reports") && (
            <label className="mt-5 block max-w-sm text-sm font-medium text-slate-700">
              Assigned meter
              <select value={selectedMeter} onChange={(event) => setSelectedMeter(event.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3">
                {meters.map((meter) => <option key={meter.meter_id} value={meter.meter_id}>{meter.meter_id}</option>)}
              </select>
            </label>
          )}
          {section === "failures" && (
            <form onSubmit={handleFailure} className="mt-4 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
              <input value={description} onChange={(event) => setDescription(event.target.value)} maxLength={4000} required placeholder="Describe the power failure" className="min-h-10 flex-1 rounded-lg border border-slate-300 px-3 text-sm" />
              <button disabled={saving || !selectedMeter} className="h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Submitting…" : "Submit report"}</button>
            </form>
          )}
          {section === "reports" && (
            <form onSubmit={handleActivityReport} className="mt-4 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
              <input value={summary} onChange={(event) => setSummary(event.target.value)} maxLength={4000} required placeholder="Summarize your field activity" className="min-h-10 flex-1 rounded-lg border border-slate-300 px-3 text-sm" />
              <button disabled={saving} className="h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Submitting…" : "Submit activity"}</button>
            </form>
          )}
          <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
            {section === "tasks" ? (
              tasks.length ? (
                <div className="divide-y divide-slate-100">
                  {tasks.map((task) => (
                    <article key={task.id} className="grid gap-3 p-4 lg:grid-cols-[minmax(0,1fr)_260px]">
                      <div>
                        <div className="font-semibold text-slate-900">{task.title} · {task.meter_id}</div>
                        <p className="mt-1 text-sm text-slate-600">{task.description ?? "No additional instructions."}</p>
                        <p className="mt-1 text-xs text-slate-500">Status: {task.status.replaceAll("_", " ")}{task.due_date ? ` · Due ${new Date(task.due_date).toLocaleDateString()}` : ""}</p>
                      </div>
                      <div className="flex flex-col gap-2">
                        <input value={observations[task.id] ?? task.observations ?? ""} onChange={(event) => setObservations((current) => ({ ...current, [task.id]: event.target.value }))} maxLength={4000} placeholder="Inspection observations" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
                        <div className="flex gap-2">
                          <button disabled={saving} onClick={() => void handleTaskUpdate(task)} className="h-9 flex-1 rounded-lg border border-slate-300 text-xs font-semibold">Save notes</button>
                          <button disabled={saving} onClick={() => void handleTaskUpdate(task, "completed")} className="h-9 flex-1 rounded-lg bg-teal-700 text-xs font-semibold text-white">Complete</button>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              ) : <p className="p-5 text-sm text-slate-500">No inspection tasks are assigned.</p>
            ) : (
              <Table headers={table.headers} rows={table.rows} />
            )}
          </section>
        </>
      )}
    </main>
  );
}
