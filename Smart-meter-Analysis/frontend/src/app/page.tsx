import Link from "next/link";
import { Zap } from "lucide-react";

export default function HomePage() {
  return (
    <main className="grid min-h-screen place-items-center bg-slate-50 p-6">
      <section className="w-full max-w-xl rounded-2xl border border-slate-200 bg-white p-8 shadow-sm sm:p-10">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-teal-700 text-white">
          <Zap className="h-6 w-6" />
        </div>
        <p className="mt-6 text-xs font-semibold uppercase tracking-[0.18em] text-teal-700">
          Energy intelligence platform
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">Smart-meter Analysis</h1>
        <p className="mt-3 text-sm leading-6 text-slate-600">
          Smart meter analytics for consumption patterns, data quality and operational insights.
        </p>
        <Link
          href="/dashboard"
          className="mt-7 inline-flex h-11 items-center rounded-lg bg-slate-900 px-5 text-sm font-semibold text-white hover:bg-slate-800"
        >
          Open dashboard
        </Link>
      </section>
    </main>
  );
}
