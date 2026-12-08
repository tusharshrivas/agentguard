"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Badge, Err, Table, btn, btn2, inp } from "./ui";

const EMPTY = { tool: "", window_start: "09:00", window_end: "18:00", timezone: "UTC", enabled: true };

export default function Rules() {
  const [rules, setRules] = useState<any[]>([]);
  const [policy, setPolicy] = useState<any>(null);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      const [r, p] = await Promise.all([api("/rules"), api("/policy")]);
      setRules(r);
      setPolicy(p);
      setForm((f) => (f.tool ? f : { ...f, tool: p.tools.find((t: any) => t.auto_approvable)?.name ?? "", timezone: p.default_timezone }));
    } catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function run(fn: () => Promise<unknown>) {
    setErr("");
    try { await fn(); await load(); } catch (e) { setErr((e as Error).message); }
  }
  const body = (r: any, enabled = r.enabled) => ({ tool: r.tool, window_start: r.window_start, window_end: r.window_end, timezone: r.timezone, enabled });
  const save = () => run(async () => {
    await api(editing ? `/rules/${editing}` : "/rules", { method: editing ? "PUT" : "POST", body: form });
    setEditing(null);
  });
  const autoTools = (policy?.tools ?? []).filter((t: any) => t.auto_approvable);

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h2 className="font-semibold">Auto-approve windows</h2>
        <p className="max-w-prose text-sm text-stone-600">
          Inside a window, an eligible action runs without waiting for a person. Outside it, the action queues for approval.
          Only tools marked as eligible below can get a window. Revoking access and archiving accounts never can.
        </p>
        <Err msg={err} />
        <Table head={["Tool", "Window", "Timezone", "State", ""]} rows={rules.map((r) => [
          <span key="t" className="font-mono">{r.tool}</span>,
          `${r.window_start} to ${r.window_end}`, r.timezone,
          <Badge key="s" v={!r.enabled ? "denied" : r.active_now ? "active" : "pending"} />,
          <span key="a" className="flex gap-3 text-teal-800">
            <button className="underline" onClick={() => run(() => api(`/rules/${r.id}`, { method: "PUT", body: body(r, !r.enabled) }))}>{r.enabled ? "Disable" : "Enable"}</button>
            <button className="underline" onClick={() => { setEditing(r.id); setForm(body(r)); }}>Edit</button>
            <button className="underline" onClick={() => confirm("Delete this rule?") && run(() => api(`/rules/${r.id}`, { method: "DELETE" }))}>Delete</button>
          </span>,
        ])} />
        <div className="flex flex-wrap items-end gap-2">
          <select className={inp} value={form.tool} onChange={(e) => setForm({ ...form, tool: e.target.value })} aria-label="Tool">
            {autoTools.map((t: any) => <option key={t.name}>{t.name}</option>)}
          </select>
          <input type="time" className={inp} value={form.window_start} onChange={(e) => setForm({ ...form, window_start: e.target.value })} aria-label="Window start" />
          <input type="time" className={inp} value={form.window_end} onChange={(e) => setForm({ ...form, window_end: e.target.value })} aria-label="Window end" />
          <input className={`${inp} w-36`} value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })} placeholder="Asia/Kolkata" aria-label="Timezone" />
          <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={form.enabled} onChange={(e) => setForm({ ...form, enabled: e.target.checked })} /> Enabled</label>
          <button className={btn} onClick={save}>{editing ? "Save rule" : "Add rule"}</button>
          {editing && <button className={btn2} onClick={() => { setEditing(null); setForm({ ...EMPTY, tool: form.tool, timezone: form.timezone }); }}>Cancel edit</button>}
        </div>
      </section>
      <section className="space-y-3">
        <h2 className="font-semibold">Tool policy</h2>
        <p className="max-w-prose text-sm text-stone-600">Risk is set in risk_config.yaml and enforced in code. The model never sees or changes it. Unknown tools count as high risk.</p>
        <Table head={["Tool", "What it does", "Risk", "Read-only", "Can be auto-approved"]} rows={(policy?.tools ?? []).map((t: any) => [
          <span key="n" className="font-mono">{t.name}</span>, t.description, <Badge key="r" v={t.risk} />, t.read_only ? "Yes" : "No", t.auto_approvable ? "Yes" : "No",
        ])} />
      </section>
    </div>
  );
}
