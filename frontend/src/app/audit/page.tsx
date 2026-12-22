"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { AuditLogRecord, getAuditLogs } from "@/services/audit";

export default function AuditLogPage() {
  const [records, setRecords] = useState<AuditLogRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getAuditLogs()
      .then((items) => { if (active) setRecords(items); })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load audit records");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Audit log" description="Administrator and field-operation changes. Authentication secrets are excluded." />
      {error && <p role="alert" className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
        {loading ? <p role="status" className="p-5 text-sm text-slate-500">Loading audit history…</p> : records.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>{["Time", "Actor", "Action", "Resource", "Details"].map((item) => <th key={item} className="px-4 py-3">{item}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.map((item) => (
                  <tr key={item.id}>
                    <td className="whitespace-nowrap px-4 py-3">{new Date(item.created_at).toLocaleString()}</td>
                    <td className="px-4 py-3">{item.actor_user_id}</td>
                    <td className="px-4 py-3 font-medium">{item.action}</td>
                    <td className="px-4 py-3">{item.resource_type} · {item.resource_id}</td>
                    <td className="max-w-sm px-4 py-3"><code className="break-all text-xs">{JSON.stringify(item.details ?? {})}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="p-5 text-sm text-slate-500">No audit records have been recorded.</p>}
      </section>
    </main>
  );
}
