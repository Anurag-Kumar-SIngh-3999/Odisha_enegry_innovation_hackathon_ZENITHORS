"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import {
  assignConsumerMeter,
  assignFieldMeter,
  createUser,
  getUsers,
  ManagedUser,
  NewUser,
  updateUser,
} from "@/services/users";
import { UserRole } from "@/services/auth";
import { createInspectionTask } from "@/services/field";

const roles: UserRole[] = ["ADMIN", "ANALYST", "OFFICER", "CONSUMER", "FIELD_PERSON"];
const initialForm: NewUser = {
  full_name: "",
  email: "",
  password: "",
  role: "ANALYST",
  is_active: true,
};

export default function UserManagementPage() {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [form, setForm] = useState(initialForm);
  const [meterIds, setMeterIds] = useState<Record<number, string>>({});
  const [taskTitles, setTaskTitles] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadUsers = useCallback(async () => {
    setError("");
    try {
      setUsers(await getUsers());
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to load users");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getUsers()
      .then((items) => { if (active) setUsers(items); })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : "Unable to load users");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await createUser(form);
      setForm(initialForm);
      setNotice("Account created. The user can sign in with the password you securely supplied.");
      await loadUsers();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to create account");
    } finally {
      setSaving(false);
    }
  }

  async function saveUser(id: number, patch: Partial<Pick<ManagedUser, "role" | "is_active">>) {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateUser(id, patch);
      setUsers((current) => current.map((user) => user.id === id ? updated : user));
      setNotice(`Account ${id} updated.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to update account");
    } finally {
      setSaving(false);
    }
  }

  async function linkMeter(user: ManagedUser) {
    const meterId = meterIds[user.id]?.trim();
    if (!meterId) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      if (user.role === "CONSUMER") await assignConsumerMeter(user.id, meterId);
      else await assignFieldMeter(user.id, meterId);
      setMeterIds((current) => ({ ...current, [user.id]: "" }));
      setNotice(`Meter ${meterId} linked to ${user.full_name}.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to assign meter");
    } finally {
      setSaving(false);
    }
  }

  async function assignTask(user: ManagedUser) {
    const meterId = meterIds[user.id]?.trim();
    const title = taskTitles[user.id]?.trim();
    if (!meterId || !title) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await createInspectionTask(user.id, meterId, title);
      setMeterIds((current) => ({ ...current, [user.id]: "" }));
      setTaskTitles((current) => ({ ...current, [user.id]: "" }));
      setNotice(`Inspection task assigned to ${user.full_name}.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to assign inspection task");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="p-4 sm:p-6 lg:p-8">
      <PageHeader title="User management" description="Create and maintain accounts for all five roles. Public registration is disabled." />
      {error && <p role="alert" className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p>}
      {notice && <p role="status" className="mt-5 rounded-lg border border-teal-200 bg-teal-50 p-4 text-sm text-teal-800">{notice}</p>}

      <form onSubmit={handleCreate} className="mt-6 rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="font-bold text-slate-950">Create an account</h2>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <input required maxLength={150} value={form.full_name} onChange={(event) => setForm((current) => ({ ...current, full_name: event.target.value }))} placeholder="Full name" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <input required type="email" maxLength={255} value={form.email} onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))} placeholder="Email" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <input required type="password" minLength={12} value={form.password} onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))} placeholder="Temporary password (12+ chars)" className="h-10 rounded-lg border border-slate-300 px-3 text-sm" />
          <select value={form.role} onChange={(event) => setForm((current) => ({ ...current, role: event.target.value as UserRole }))} className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm">
            {roles.map((role) => <option key={role} value={role}>{role.replaceAll("_", " ")}</option>)}
          </select>
          <button disabled={saving} className="h-10 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Saving…" : "Create account"}</button>
        </div>
      </form>

      <section className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="font-bold text-slate-950">Accounts</h2>
          <p className="mt-1 text-xs text-slate-500">Passwords and authentication tokens are never displayed here.</p>
        </div>
        {loading ? (
          <p role="status" className="p-5 text-sm text-slate-500">Loading accounts…</p>
        ) : users.length ? (
          <div className="divide-y divide-slate-100">
            {users.map((user) => (
              <article key={user.id} className="grid gap-3 p-4 xl:grid-cols-[minmax(180px,1fr)_180px_170px_minmax(220px,1fr)] xl:items-center">
                <div className="min-w-0">
                  <p className="truncate font-semibold text-slate-900">{user.full_name}</p>
                  <p className="truncate text-sm text-slate-500">{user.email}</p>
                  <p className="text-xs text-slate-400">Account #{user.id}</p>
                </div>
                <label className="text-xs font-medium text-slate-500">
                  Role
                  <select value={user.role} disabled={saving} onChange={(event) => void saveUser(user.id, { role: event.target.value as UserRole })} className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-800">
                    {roles.map((role) => <option key={role} value={role}>{role.replaceAll("_", " ")}</option>)}
                  </select>
                </label>
                <button type="button" disabled={saving} onClick={() => void saveUser(user.id, { is_active: !user.is_active })} className={`h-9 rounded-lg border px-3 text-sm font-semibold ${user.is_active ? "border-teal-200 bg-teal-50 text-teal-800" : "border-slate-300 bg-slate-50 text-slate-600"}`}>
                  {user.is_active ? "Active · deactivate" : "Inactive · activate"}
                </button>
                {(user.role === "CONSUMER" || user.role === "FIELD_PERSON") && (
                  <div className="flex gap-2">
                    <input value={meterIds[user.id] ?? ""} onChange={(event) => setMeterIds((current) => ({ ...current, [user.id]: event.target.value }))} placeholder={user.role === "CONSUMER" ? "Link meter to consumer" : "Assign field meter"} className="h-9 min-w-0 flex-1 rounded-lg border border-slate-300 px-2 text-sm" />
                    <button type="button" disabled={saving || !meterIds[user.id]?.trim()} onClick={() => void linkMeter(user)} className="h-9 rounded-lg bg-teal-700 px-3 text-xs font-semibold text-white disabled:opacity-50">Assign</button>
                  </div>
                )}
                {user.role === "FIELD_PERSON" && (
                  <div className="flex gap-2 xl:col-start-4">
                    <input value={taskTitles[user.id] ?? ""} onChange={(event) => setTaskTitles((current) => ({ ...current, [user.id]: event.target.value }))} placeholder="Inspection task title" className="h-9 min-w-0 flex-1 rounded-lg border border-slate-300 px-2 text-sm" />
                    <button type="button" disabled={saving || !meterIds[user.id]?.trim() || !taskTitles[user.id]?.trim()} onClick={() => void assignTask(user)} className="h-9 rounded-lg border border-teal-700 px-3 text-xs font-semibold text-teal-800 disabled:opacity-50">Assign task</button>
                  </div>
                )}
              </article>
            ))}
          </div>
        ) : (
          <p className="p-5 text-sm text-slate-500">No accounts are available.</p>
        )}
      </section>
    </main>
  );
}
