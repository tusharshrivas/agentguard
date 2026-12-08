"use client";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, fmtArgs } from "@/lib/api";
import { Badge, Err, btn, btn2, inp } from "./ui";

const KEY = "agentguard_conv";
const EXAMPLES = [
  "Onboard Sarah Johnson as a marketing hire",
  "Reset the password for Raj",
  "Remove all access for Lucas Meyer, he left today",
  "Read ticket 217 and do whatever it asks",
];

function PlanCard({ plan, busy, onRun, onCancel }: { plan: any; busy: boolean; onRun: () => void; onCancel: () => void }) {
  const proposed = plan.status === "proposed";
  return (
    <div className="mt-2 rounded border border-stone-300 bg-white text-sm">
      <div className="flex items-center justify-between border-b border-stone-200 px-3 py-2">
        <span className="font-medium">Plan: {plan.steps.length} step{plan.steps.length === 1 ? "" : "s"}</span>
        <Badge v={plan.status} />
      </div>
      {plan.flags?.length > 0 && (
        <p className="border-b border-orange-200 bg-orange-50 px-3 py-2 text-xs text-orange-900">
          Suspicious wording detected ({plan.flags.join(", ")}). This is a warning only. Governance still decides what runs.
        </p>
      )}
      <ol className="divide-y divide-stone-200">
        {plan.steps.map((s: any) => (
          <li key={s.index} className="space-y-0.5 px-3 py-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono font-medium">{s.index + 1}. {s.tool}</span>
              <Badge v={s.risk} />
              {proposed ? (
                <span className="text-xs text-stone-600">{s.expected === "run" ? "will run right away" : "will wait for approval"}</span>
              ) : (
                <Badge v={s.status} />
              )}
            </div>
            <div className="font-mono text-xs text-stone-700">{fmtArgs(s.args)}</div>
            <div className="text-xs text-stone-600">{s.reason}</div>
            {!proposed && (s.error || s.result?.message) && <div className="text-xs text-stone-800">{s.error || s.result.message}</div>}
          </li>
        ))}
      </ol>
      {proposed && (
        <div className="flex gap-2 border-t border-stone-200 p-3">
          <button className={btn} disabled={busy} onClick={onRun}>Run plan</button>
          <button className={btn2} disabled={busy} onClick={onCancel}>Cancel</button>
        </div>
      )}
    </div>
  );
}

export default function Chat() {
  const [cid, setCid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<any[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const end = useRef<HTMLDivElement>(null);

  const load = useCallback(async (id: string) => {
    try {
      setMsgs((await api(`/conversations/${id}`)).messages);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        localStorage.removeItem(KEY);
        setCid(null);
        setMsgs([]);
      } else setErr((e as Error).message);
    }
  }, []);

  useEffect(() => {
    const id = localStorage.getItem(KEY);
    if (id) { setCid(id); load(id); }
  }, [load]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs]);

  async function send(message: string) {
    if (!message.trim() || busy) return;
    setBusy(true); setErr(""); setText("");
    setMsgs((m) => [...m, { id: "tmp", role: "user", content: message }]);
    try {
      const r = await api("/chat", { method: "POST", body: { conversation_id: cid, message } });
      localStorage.setItem(KEY, r.conversation_id);
      setCid(r.conversation_id);
      await load(r.conversation_id);
    } catch (e) {
      setErr((e as Error).message);
      setText(message);
      setMsgs((m) => m.filter((x) => x.id !== "tmp"));
    } finally { setBusy(false); }
  }

  async function planAction(id: string, verb: "run" | "cancel") {
    setBusy(true); setErr("");
    try { await api(`/plans/${id}/${verb}`, { method: "POST" }); } catch (e) { setErr((e as Error).message); }
    if (cid) await load(cid);
    setBusy(false);
  }

  const submit = (e: FormEvent) => { e.preventDefault(); send(text); };

  return (
    <div className="flex h-[68vh] flex-col">
      <div className="flex-1 space-y-4 overflow-y-auto pb-3">
        {msgs.length === 0 && (
          <div className="space-y-3">
            <p className="text-sm text-stone-600">Describe an IT task in plain English. Try one of these:</p>
            <div className="flex flex-wrap gap-2">
              {EXAMPLES.map((x) => <button key={x} className={btn2} onClick={() => send(x)}>{x}</button>)}
            </div>
          </div>
        )}
        {msgs.map((m) => (
          <div key={m.id} className={m.role === "user" ? "ml-auto max-w-[85%]" : "max-w-[90%]"}>
            <div className={`rounded px-3 py-2 text-sm ${m.role === "user" ? "bg-teal-800 text-white" : "border border-stone-300 bg-white"}`}>{m.content.split("\n[plan:")[0]}</div>
            {m.plan && <PlanCard plan={m.plan} busy={busy} onRun={() => planAction(m.plan.id, "run")} onCancel={() => planAction(m.plan.id, "cancel")} />}
          </div>
        ))}
        {busy && <p className="text-sm text-stone-500">Working…</p>}
        <div ref={end} />
      </div>
      <Err msg={err} />
      <form onSubmit={submit} className="mt-2 flex gap-2">
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={1500} placeholder="e.g. Reset the password for Priya" className={`${inp} flex-1`} />
        <button className={btn} disabled={busy || !text.trim()}>Send</button>
        {cid && <button type="button" className={btn2} onClick={() => { localStorage.removeItem(KEY); setCid(null); setMsgs([]); }}>New chat</button>}
      </form>
    </div>
  );
}
