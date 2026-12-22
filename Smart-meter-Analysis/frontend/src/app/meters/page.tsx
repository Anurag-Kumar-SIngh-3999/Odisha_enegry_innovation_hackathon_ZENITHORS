"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { useAuth } from "@/components/auth/AuthProvider";
import { createMeter, getMeters, Meter, NewMeter, updateMeter } from "@/services/meters";

const emptyMeter: NewMeter = { meter_id: "", status: "active" };

export default function MeterManagementPage() {
  const { user } = useAuth();
  const [meters, setMeters] = useState<Meter[]>([]);
  const [form, setForm] = useState(emptyMeter);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const loadMeters = useCallback(async () => {
    setError("");
    try {
      setMeters((await getMeters({ pageSize: 200 })).items);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to load meter inventory");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getMeters({ pageSize: 200 })
      .then((response) => { if (active) setMeters(response.items); })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load meter inventory");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await createMeter(form);
      setForm(emptyMeter);
      await loadMeters();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to create meter");
    } finally {
      setSaving(false);
    }
  }

  async function toggleMeterStatus(meter: Meter) {
    setSaving(true);
    setError("");
    try {
      await updateMeter(meter.meter_id, {
        status: meter.status === "active" ? "inactive" : "active",
      });
      await loadMeters();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to update meter");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Meter inventory" description="Operational meter records. Field personnel see only their assigned meters." />
      {error && <p role="alert" className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {user?.role === "ADMIN" && (
        <form onSubmit={handleCreate} className="mt-5 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
          <input required maxLength={50} value={form.meter_id} onChange={(event) => setForm((current) => ({ ...current, meter_id: event.target.value }))} placeholder="Meter ID" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <input maxLength={50} value={form.feeder_code ?? ""} onChange={(event) => setForm((current) => ({ ...current, feeder_code: event.target.value || null }))} placeholder="Feeder code" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <input maxLength={50} value={form.consumer_category ?? ""} onChange={(event) => setForm((current) => ({ ...current, consumer_category: event.target.value || null }))} placeholder="Consumer category" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <input maxLength={150} value={form.location ?? ""} onChange={(event) => setForm((current) => ({ ...current, location: event.target.value || null }))} placeholder="Location" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <button disabled={saving} className="h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Creating…" : "Add meter"}</button>
        </form>
      )}
      <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
        {loading ? <p role="status" className="p-5 text-sm text-slate-500">Loading meters…</p> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>{["Meter", "Feeder", "Category", "Location", "Status", ...(user?.role === "ADMIN" ? ["Action"] : [])].map((item) => <th key={item} className="px-4 py-3">{item}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {meters.map((meter) => (
                  <tr key={meter.meter_id}>
                    <td className="px-4 py-3 font-medium">{meter.meter_id}</td>
                    <td className="px-4 py-3">{meter.feeder_code ?? "—"}</td>
                    <td className="px-4 py-3">{meter.consumer_category ?? "—"}</td>
                    <td className="px-4 py-3">{meter.location ?? "—"}</td>
                    <td className="px-4 py-3">{meter.status}</td>
                    {user?.role === "ADMIN" && <td className="px-4 py-3"><button type="button" disabled={saving} onClick={() => void toggleMeterStatus(meter)} className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold">{meter.status === "active" ? "Deactivate" : "Activate"}</button></td>}
                  </tr>
                ))}
                {!meters.length && <tr><td className="px-4 py-5 text-slate-500" colSpan={user?.role === "ADMIN" ? 6 : 5}>No meter records.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}
