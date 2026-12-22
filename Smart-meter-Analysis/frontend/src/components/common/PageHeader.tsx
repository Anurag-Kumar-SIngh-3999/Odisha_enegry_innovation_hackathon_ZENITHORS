"use client";

import { Download, RefreshCw } from "lucide-react";

export function PageHeader({ title, description, onExport }: {
  title: string;
  description: string;
  onExport?: () => void;
}) {
  return (
    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <div className="flex items-center gap-2">
          <h2 className="text-xl font-bold text-slate-950">{title}</h2>
        </div>
        <p className="mt-1 text-sm text-slate-500">{description}</p>
      </div>
      <div className="flex gap-2">
        <button onClick={() => window.location.reload()} className="flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700">
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
        {onExport && <button onClick={onExport} className="flex h-10 items-center gap-2 rounded-lg bg-slate-900 px-3 text-sm font-medium text-white">
          <Download className="h-4 w-4" /> Export
        </button>}
      </div>
    </div>
  );
}
