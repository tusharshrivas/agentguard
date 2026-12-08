import type { ReactNode } from "react";

const TONE: Record<string, string> = {
  low: "bg-emerald-100 text-emerald-900", executed: "bg-emerald-100 text-emerald-900", approved: "bg-emerald-100 text-emerald-900",
  ok: "bg-emerald-100 text-emerald-900", done: "bg-emerald-100 text-emerald-900", active: "bg-emerald-100 text-emerald-900",
  medium: "bg-amber-100 text-amber-900", pending: "bg-amber-100 text-amber-900", suspended: "bg-amber-100 text-amber-900",
  flagged: "bg-orange-100 text-orange-900",
  high: "bg-rose-100 text-rose-900", denied: "bg-rose-100 text-rose-900", failed: "bg-rose-100 text-rose-900", rejected: "bg-rose-100 text-rose-900",
};

export const Badge = ({ v }: { v?: string }) =>
  v ? <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${TONE[v] ?? "bg-stone-200 text-stone-700"}`}>{v}</span> : null;
export const Err = ({ msg }: { msg: string }) =>
  msg ? <p role="alert" className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">{msg}</p> : null;
export const Card = ({ children }: { children: ReactNode }) => (
  <div className="rounded border border-stone-300 bg-white p-3">{children}</div>
);
export const btn = "rounded bg-teal-800 px-3 py-1.5 text-sm font-medium text-white hover:bg-teal-700 disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-800";
export const btn2 = "rounded border border-stone-400 bg-white px-3 py-1.5 text-sm hover:bg-stone-100 disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-800";
export const inp = "rounded border border-stone-400 bg-white px-2 py-1.5 text-sm";

export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded border border-stone-300 bg-white">
      <table className="w-full text-left text-sm">
        <thead className="bg-stone-100 text-stone-600">
          <tr>{head.map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-stone-200">
          {rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="px-3 py-2 align-top">{c}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}
