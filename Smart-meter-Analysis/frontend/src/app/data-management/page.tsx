"use client";

import { ChangeEvent, useCallback, useEffect, useState } from "react";
import { Upload } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { DataTable } from "@/components/tables/DataTable";
import { DatasetImport, getUploadHistory, importCsv, previewCsv, UploadPreview, UploadResult } from "@/services/uploads";

export default function DataManagementPage() {
  const [file, setFile] = useState<File | null>(null);
  const [isSynthetic, setIsSynthetic] = useState(false);
  const [preview, setPreview] = useState<UploadPreview | null>(null);
  const [result, setResult] = useState<UploadResult | null>(null);
  const [history, setHistory] = useState<DatasetImport[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [loading, setLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [error, setError] = useState("");

  const loadHistory = useCallback(() => {
    setHistoryError("");
    getUploadHistory()
      .then(setHistory)
      .catch((requestError: Error) => setHistoryError(requestError.message));
  }, []);

  useEffect(() => {
    getUploadHistory()
      .then(setHistory)
      .catch((requestError: Error) => setHistoryError(requestError.message))
      .finally(() => setHistoryLoading(false));
  }, []);

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setFile(selected);
    setPreview(null);
    setResult(null);
    setError("");
  }

  async function handlePreview() {
    if (!file) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      setPreview(await previewCsv(file));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "CSV preview failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleImport() {
    if (!file || !preview || preview.valid_count === 0) return;
    setLoading(true);
    setError("");
    try {
      const imported = await importCsv(file, isSynthetic);
      setResult(imported);
      setPreview(imported);
      loadHistory();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "CSV import failed");
    } finally {
      setLoading(false);
    }
  }

  const historyRows = history.map((item) => ({
    dataset: <span className="font-medium text-slate-900">{item.filename}</span>,
    records: `${item.valid_count.toLocaleString()} / ${item.record_count.toLocaleString()}`,
    status: <StatusBadge tone={item.status === "completed" ? "teal" : "amber"}>{item.status.replaceAll("_", " ")}</StatusBadge>,
    date: new Date(item.created_at).toLocaleString(),
  }));

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="Data management" description="Preview, validate and import CSV meter readings" />
      <section className="mt-6 grid gap-4 lg:grid-cols-[1fr_2fr]">
        <article className="rounded-xl border border-dashed border-slate-300 bg-white p-6">
          <div className="grid h-12 w-12 place-items-center rounded-lg bg-teal-50 text-teal-700"><Upload className="h-5 w-5" /></div>
          <h2 className="mt-4 font-bold text-slate-950">Upload meter readings</h2>
          <p className="mt-2 text-sm text-slate-500">Required columns: meter_id, timestamp, energy_kwh. Voltage, current, power factor, feeder and category are optional.</p>
          <input type="file" accept=".csv,text/csv" onChange={chooseFile} className="mt-4 block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-semibold" />
          {file && <p className="mt-2 truncate text-xs text-slate-500">{file.name} · {(file.size / 1024).toFixed(1)} KB</p>}
          <label className="mt-4 flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={isSynthetic} onChange={(event) => setIsSynthetic(event.target.checked)} />
            Mark imported readings as synthetic demonstration data
          </label>
          <div className="mt-5 flex flex-wrap gap-2">
            <button type="button" disabled={!file || loading} onClick={handlePreview} className="h-10 rounded-lg border border-slate-200 px-4 text-sm font-semibold text-slate-700 disabled:opacity-50">
              {loading ? "Working…" : "Preview & validate"}
            </button>
            <button type="button" disabled={!file || !preview?.valid_count || loading || Boolean(result)} onClick={handleImport} className="h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">
              Import valid rows
            </button>
          </div>
          {error && <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          {result && <p role="status" className="mt-4 rounded-lg border border-teal-200 bg-teal-50 p-3 text-sm text-teal-800">Imported {result.imported_count} readings. {result.invalid_count} rows were skipped or duplicated.</p>}
        </article>

        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-bold text-slate-950">Import validation preview</h2>
          {!preview && <p className="mt-3 text-sm text-slate-500">Select a CSV and preview it before importing.</p>}
          {preview && (
            <>
              <div className="mt-4 grid grid-cols-3 gap-3">
                <div className="rounded-lg bg-slate-50 p-3"><div className="text-xs text-slate-500">Rows</div><div className="mt-1 font-bold">{preview.row_count}</div></div>
                <div className="rounded-lg bg-teal-50 p-3"><div className="text-xs text-teal-700">Valid</div><div className="mt-1 font-bold text-teal-800">{preview.valid_count}</div></div>
                <div className="rounded-lg bg-amber-50 p-3"><div className="text-xs text-amber-700">Invalid/duplicate</div><div className="mt-1 font-bold text-amber-800">{preview.invalid_count}</div></div>
              </div>
              {preview.issues.length > 0 && (
                <div className="mt-4 max-h-36 overflow-auto rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  {preview.issues.slice(0, 10).map((issue) => <p key={issue.row}>Row {issue.row}: {issue.reasons.join(", ")}</p>)}
                  {preview.issues_truncated && <p className="mt-1">Additional issue details omitted; total invalid count remains accurate.</p>}
                </div>
              )}
              {preview.preview.length > 0 && <pre className="mt-4 max-h-40 overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-100">{JSON.stringify(preview.preview, null, 2)}</pre>}
            </>
          )}
        </article>
      </section>

      <section className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="px-5 py-4"><h2 className="font-bold">Dataset import history</h2></div>
        {historyError && <p role="alert" className="px-5 pb-4 text-sm text-red-700">Unable to load import history: {historyError}</p>}
        {historyLoading && <p role="status" className="px-5 pb-5 text-sm text-slate-500">Loading import history...</p>}
        {!historyLoading && history.length ? <DataTable columns={[{key:"dataset",label:"Dataset"},{key:"records",label:"Imported / total",align:"right"},{key:"status",label:"Status"},{key:"date",label:"Imported"}]} rows={historyRows}/> : !historyLoading && !historyError && <p className="px-5 pb-5 text-sm text-slate-500">No datasets have been imported yet.</p>}
      </section>
    </main>
  );
}
