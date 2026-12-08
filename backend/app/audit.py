"""Audit log: every decision and event is written here; search powers the dashboard."""
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection


def _j(v):
    return None if v is None else json.dumps(v, default=str)


def record(conn: Connection, *, event: str, status: str, actor: str, tool: str | None = None,
           target: str | None = None, risk: str | None = None, reason: str | None = None,
           decision_reason: str | None = None, note: str | None = None, pending_id: int | None = None,
           args: dict | None = None, result: dict | None = None) -> None:
    conn.execute(text("""
        insert into audit_log (event, status, tool, actor, target, risk, reason, decision_reason, note,
                               pending_id, args, result)
        values (:event, :status, :tool, :actor, :target, :risk, :reason, :dr, :note, :pid,
                CAST(:args AS jsonb), CAST(:result AS jsonb))"""),
        {"event": event, "status": status, "tool": tool, "actor": actor, "target": target, "risk": risk,
         "reason": reason, "dr": decision_reason, "note": note, "pid": pending_id,
         "args": _j(args), "result": _j(result)})


def search(conn: Connection, *, tool: str | None = None, status: str | None = None, user: str | None = None,
           q: str | None = None, date_from: str | None = None, date_to: str | None = None,
           limit: int = 100, offset: int = 0) -> dict:
    where, p = ["true"], {"limit": min(max(limit, 1), 500), "offset": max(offset, 0)}
    if tool:
        where.append("tool = :tool")
        p["tool"] = tool
    if status:
        where.append("status = :status")
        p["status"] = status
    if user:
        where.append("(strpos(lower(coalesce(target, '')), :user) > 0 or strpos(lower(actor), :user) > 0)")
        p["user"] = user.lower()
    if q:
        where.append("""strpos(lower(concat_ws(' ', event, tool, target, actor, reason, decision_reason, note,
                        CAST(args AS text), CAST(result AS text))), :q) > 0""")
        p["q"] = q.lower()
    if date_from:
        where.append("ts >= CAST(:df AS date)")
        p["df"] = date_from
    if date_to:
        where.append("ts < CAST(:dt AS date) + 1")
        p["dt"] = date_to
    clause = " and ".join(where)  # static fragments only; all values are bound parameters
    total = conn.execute(text(f"select count(*) from audit_log where {clause}"), p).scalar_one()
    rows = conn.execute(text(f"select * from audit_log where {clause} order by id desc limit :limit offset :offset"),
                        p).mappings().all()
    return {"total": total, "items": [dict(r) for r in rows]}
