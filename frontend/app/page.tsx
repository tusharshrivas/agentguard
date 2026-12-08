"use client";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, getPw, setPw } from "@/lib/api";
import Chat from "@/components/Chat";
import Pending from "@/components/Pending";
import Audit from "@/components/Audit";
import Rules from "@/components/Rules";
import Directory from "@/components/Directory";
import { Err, btn, inp } from "@/components/ui";

const TABS = [["chat", "Agent"], ["pending", "Approvals"], ["audit", "Audit log"], ["rules", "Rules and policy"], ["directory", "Directory"]];

export default function Home() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [pw, setPwText] = useState("");
  const [err, setErr] = useState("");
  const [tab, setTab] = useState("chat");
  const [count, setCount] = useState(0);

  const refreshCount = useCallback(() => {
    api("/pending").then((r) => setCount(r.length)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!getPw()) return setAuthed(false);
    api("/me").then(() => setAuthed(true)).catch(() => setAuthed(false));
  }, []);

  useEffect(() => {
    if (!authed) return;
    refreshCount();
    const t = setInterval(refreshCount, 10000);
    return () => clearInterval(t);
  }, [authed, refreshCount]);

  async function login(e: FormEvent) {
    e.preventDefault();
    setErr("");
    setPw(pw);
    try {
      await api("/me");
      setAuthed(true);
    } catch (x) {
      setPw("");
      setErr((x as Error).message);
    }
  }

  if (authed === null) return null;
  if (!authed)
    return (
      <main className="mx-auto mt-24 max-w-sm space-y-4 px-4">
        <h1 className="text-2xl font-semibold">AgentGuard</h1>
        <p className="text-sm text-stone-600">Sign in with the admin password to review what the agent wants to do.</p>
        <form onSubmit={login} className="space-y-3">
          <input type="password" autoFocus value={pw} onChange={(e) => setPwText(e.target.value)} placeholder="Admin password" className={`${inp} w-full`} />
          <Err msg={err} />
          <button className={btn} disabled={!pw}>Sign in</button>
        </form>
      </main>
    );

  return (
    <main className="mx-auto max-w-5xl px-4 py-6">
      <header className="mb-5 flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">AgentGuard</h1>
          <p className="text-sm text-stone-600">The agent proposes. Code decides what runs. People approve the rest.</p>
        </div>
        <button className="text-sm text-stone-600 underline" onClick={() => { setPw(""); setAuthed(false); }}>Sign out</button>
      </header>
      <nav className="mb-5 flex flex-wrap gap-1 border-b border-stone-300">
        {TABS.map(([id, label]) => (
          <button key={id} onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === id ? "border-teal-800 font-semibold text-teal-900" : "border-transparent text-stone-600 hover:text-stone-900"}`}>
            {label}{id === "pending" && count > 0 ? ` (${count})` : ""}
          </button>
        ))}
      </nav>
      {tab === "chat" && <Chat />}
      {tab === "pending" && <Pending onChange={refreshCount} />}
      {tab === "audit" && <Audit />}
      {tab === "rules" && <Rules />}
      {tab === "directory" && <Directory />}
    </main>
  );
}
