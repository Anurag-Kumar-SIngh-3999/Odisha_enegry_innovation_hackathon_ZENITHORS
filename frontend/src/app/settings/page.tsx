import { PageHeader } from "@/components/common/PageHeader";

export default function SettingsPage() {
  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Settings" description="Display-only workspace preview; no settings API is configured" />
      <section className="mt-6 grid gap-4 lg:grid-cols-2">
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-bold">Workspace</h2>
          <div className="mt-4 space-y-4">
            <label className="block"><span className="text-sm text-slate-600">Organisation</span><input className="mt-2 h-10 w-full rounded-lg border border-slate-200 px-3" value="Odisha Pilot" readOnly /></label>
            <label className="block"><span className="text-sm text-slate-600">Reporting timezone</span><input className="mt-2 h-10 w-full rounded-lg border border-slate-200 px-3" value="Asia/Kolkata" readOnly /></label>
          </div>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-bold">Access model</h2>
          <p className="mt-2 text-sm text-slate-500">Authentication and role controls will be introduced after backend security is implemented.</p>
          <div className="mt-4 rounded-lg border border-slate-200 p-4">
            <div className="text-sm font-semibold">Access control status</div>
            <div className="mt-1 text-sm text-slate-500">Authentication and role management are not implemented.</div>
          </div>
        </article>
      </section>
    </main>
  );
}
