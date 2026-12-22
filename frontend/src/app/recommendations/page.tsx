"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { getRecommendations, Recommendation } from "@/services/analytics";

export default function RecommendationsPage() {
  const [items, setItems] = useState<Recommendation[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getRecommendations()
      .then(setItems)
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Recommendations" description="Saved operational recommendations based on reviewed analytical evidence" />
      {loading && <p role="status" className="mt-6 text-sm text-slate-500">Loading recommendations…</p>}
      {error && <p role="alert" className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {!loading && !error && items.length === 0 && (
        <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="font-bold text-slate-950">No recommendations have been saved</h2>
          <p className="mt-2 text-sm text-slate-500">Recommendations will appear here when generated and stored by a future operational workflow. No sample recommendations are shown as real findings.</p>
        </section>
      )}
      {!loading && !error && (
        <div className="mt-6 grid gap-4">
          {items.map((item) => (
            <article key={item.id} className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                <div>
                  <div className="flex items-center gap-2"><h2 className="font-bold text-slate-950">{item.title}</h2><StatusBadge tone={item.priority.toLowerCase() === "high" ? "red" : "amber"}>{item.priority} priority</StatusBadge></div>
                  <p className="mt-2 text-sm text-slate-600">{item.reason}</p>
                </div>
                <StatusBadge tone="slate">{item.status}</StatusBadge>
              </div>
              {item.supporting_evidence && <p className="mt-3 text-sm text-slate-600">Evidence: {item.supporting_evidence}</p>}
              <div className="mt-4 grid gap-3 rounded-lg bg-slate-50 p-4 sm:grid-cols-[140px_1fr]">
                <div><div className="text-xs text-slate-500">Related asset</div><div className="mt-1 text-sm font-semibold">{item.related_meter_or_feeder ?? "Not specified"}</div></div>
                <div><div className="text-xs text-slate-500">Suggested next action</div><div className="mt-1 text-sm font-semibold">{item.suggested_next_action}</div></div>
              </div>
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
