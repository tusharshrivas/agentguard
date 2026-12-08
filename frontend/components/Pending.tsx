"use client";
import { useCallback, useEffect, useState } from "react";
import { api, fmtArgs, when } from "@/lib/api";
import { Badge, Card, Err, btn, btn2, inp } from "./ui";

export default function Pending({ onChange }: { onChange?: () => void }) {
  const [view, setView] = useState<"pending" | "decided">("pending");
  const [items, setItems] = useState<any[]>([]);
  const [who, setWho] = useState("admin");
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState<number | null>(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try { setItems(await api(`/pending?view=${view}`)); } catch (e) { setErr((e as Error).message); }
  }, [view]);

  useEffect(() => {
    load();
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, [load]);

  async function decide(id: number, verb: "approve" | "deny") {
    setBusy(id); setErr("");
    try {
      await api(`/pending/${id}/${verb}`, { method: "POST", body: { note: notes[id] ?? "", decided_by: who } });
      await load();
      onChange?.();
    } catch (e) { setErr(`Action #${id}: ${(e as Error).message}`); } finally { setBusy(null); }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {(["pending", "decided"] as const).map((v) => (
          <button key={v} className={view === v ? btn : btn2} onClick={() => setView(v)}>{v === "pending" ? "Waiting for you" : "Decided"}</button>
        ))}
        <label className="ml-auto flex items-center gap-2 text-sm text-stone-600">
          Deciding as <input value={who} onChange={(e) => setWho(e.target.value)} maxLength={40} className={`${inp} w-32`} />
        </label>
      </div>
      <Err msg={err} />
      {items.length === 0 && <p className="text-sm text-stone-600">{view === "pending" ? "Nothing is waiting. Ask the agent for a risky action to see it here." : "No decisions yet."}</p>}
      {items.map((it) => (
        <Card key={it.id}>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono font-medium">#{it.id} {it.tool}</span>
            <Badge v={it.risk} />
            {it.status !== "pending" && <Badge v={it.status} />}
            {it.plan_id && <span className="text-xs text-stone-500">plan step {it.step_index + 1}</span>}
          </div>
          <p className="mt-1 text-sm">{it.reason || "No reason given."}</p>
          <p className="font-mono text-xs text-stone-700">{fmtArgs(it.args)}</p>
          <p className="mt-1 text-xs text-stone-600">{it.policy_reason} Requested by {it.requested_by} on {when(it.created_at)}.</p>
          {it.status === "pending" ? (
            <div className="mt-3 flex flex-wrap gap-2">
              <input value={notes[it.id] ?? ""} onChange={(e) => setNotes({ ...notes, [it.id]: e.target.value })} placeholder="Note (required to deny)" className={`${inp} min-w-48 flex-1`} />
              <button className={btn} disabled={busy === it.id} onClick={() => decide(it.id, "approve")}>Approve and run</button>
              <button className={btn2} disabled={busy === it.id || (notes[it.id] ?? "").trim().length < 3} onClick={() => decide(it.id, "deny")}>Deny</button>
            </div>
          ) : (
            <p className="mt-2 text-xs text-stone-700">
              {it.decided_by} on {when(it.decided_at)}{it.decision_note ? `: ${it.decision_note}` : ""}
              {it.result && ` Result: ${it.result.message || it.result.error || ""}`}
            </p>
          )}
        </Card>
      ))}
    </div>
  );
}
