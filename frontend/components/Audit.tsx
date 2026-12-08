"use client";
import { useCallback, useEffect, useState } from "react";
import { api, when } from "@/lib/api";
import { Badge, Card, Err, btn2, inp } from "./ui";

const STATUSES = ["executed", "failed", "pending", "approved", "denied", "rejected", "flagged", "ok"];
const LIMIT = 25;

export default function Audit() {
  const [f, setF] = useState({ q: "", tool: "", status: "", user: "", date_from: "", date_to: "" });
  const [tools, setTools] = useState<string[]>([]);
  const [data, setData] = useState<{ total: number; items: any[] }>({ total: 0, items: [] });
  const [offset, setOffset] = useState(0);
  const [err, setErr] = useState("");

  useEffect(() => { api("/policy").then((p) => setTools(p.tools.map((t: any) => t.name))).catch(() => {}); }, []);

  const load = useCallback(async () => {
    const p = new URLSearchParams({ limit: String(LIMIT), offset: String(offset) });
    Object.entries(f).forEach(([k, v]) => v && p.set(k, v));
    try { setData(await api(`/audit?${p}`)); setErr(""); } catch (e) { setErr((e as Error).message); }
  }, [f, offset]);

  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);

  const set = (k: string, v: string) => { setOffset(0); setF((s) => ({ ...s, [k]: v })); };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <input className={`${inp} min-w-48 flex-1`} placeholder="Search everything" value={f.q} onChange={(e) => set("q", e.target.value)} />
        <input className={`${inp} w-44`} placeholder="User email" value={f.user} onChange={(e) => set("user", e.target.value)} />
        <select className={inp} value={f.tool} onChange={(e) => set("tool", e.target.value)}>
          <option value="">Any tool</option>{tools.map((t) => <option key={t}>{t}</option>)}
        </select>
        <select className={inp} value={f.status} onChange={(e) => set("status", e.target.value)}>
          <option value="">Any status</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <input type="date" aria-label="From date" className={inp} value={f.date_from} onChange={(e) => set("date_from", e.target.value)} />
        <input type="date" aria-label="To date" className={inp} value={f.date_to} onChange={(e) => set("date_to", e.target.value)} />
      </div>
      <Err msg={err} />
      {data.items.length === 0 && <p className="text-sm text-stone-600">No audit entries match these filters.</p>}
      {data.items.map((it) => (
        <Card key={it.id}>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="text-xs text-stone-500">{when(it.ts)}</span>
            <Badge v={it.status} />
            <span className="font-mono">{it.tool ?? it.event}</span>
            <Badge v={it.risk} />
            <span className="text-stone-700">{it.actor}{it.target ? ` on ${it.target}` : ""}</span>
          </div>
          {it.decision_reason && <p className="mt-1 text-xs text-stone-600">{it.decision_reason}</p>}
          <details className="mt-1 text-xs">
            <summary className="cursor-pointer text-teal-800">Details</summary>
            <pre className="mt-1 overflow-x-auto rounded bg-stone-100 p-2">
              {JSON.stringify({ event: it.event, reason: it.reason, note: it.note, pending_id: it.pending_id, args: it.args, result: it.result }, null, 2)}
            </pre>
          </details>
        </Card>
      ))}
      <div className="flex items-center gap-3 text-sm text-stone-600">
        <button className={btn2} disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - LIMIT))}>Previous</button>
        <span>{data.total === 0 ? 0 : offset + 1} to {Math.min(offset + LIMIT, data.total)} of {data.total}</span>
        <button className={btn2} disabled={offset + LIMIT >= data.total} onClick={() => setOffset(offset + LIMIT)}>Next</button>
      </div>
    </div>
  );
}
