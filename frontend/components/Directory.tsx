"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Badge, Err, Table, btn2 } from "./ui";

export default function Directory() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => { api("/directory").then(setD).catch((e) => setErr(e.message)); }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return <Err msg={err} />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <p className="text-sm text-stone-600">The mock IT system behind the agent. Approve an action, refresh, and watch these tables change.</p>
        <button className={btn2} onClick={load}>Refresh</button>
      </div>
      <Err msg={err} />
      <h2 className="font-semibold">Users</h2>
      <Table head={["Name", "Email", "Department", "Status", "Licenses"]} rows={d.users.map((u: any) => [
        u.full_name, u.email, u.department, <Badge key="s" v={u.status} />,
        (u.licenses.join(", ") || "none") + (u.must_change_password ? " (must change password)" : ""),
      ])} />
      <h2 className="font-semibold">Tickets</h2>
      <Table head={["Id", "Requester", "Subject", "Priority", "Status"]} rows={d.tickets.map((t: any) => [t.id, t.requester_email, t.subject, t.priority, t.status])} />
      <h2 className="font-semibold">Outbox (nothing is ever sent)</h2>
      <Table head={["Id", "To", "Subject", "Kind"]} rows={d.outbox.map((o: any) => [o.id, o.to_email, o.subject, o.kind])} />
      <h2 className="font-semibold">Draft replies</h2>
      <Table head={["Id", "Ticket", "Draft"]} rows={d.drafts.map((r: any) => [r.id, r.ticket_id, r.body])} />
    </div>
  );
}
