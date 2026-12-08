"""Enforcement point: every tool call (agent, Claude Desktop) and every approval passes through here."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.engine import Connection

from . import audit
from .config import get_risk_config
from .db import get_engine
from .governance import GovernanceError, Rule, decide, target_of, validate_args
from .schemas import RuleIn
from .tools import TOOLS, ToolDef, ToolError

log = logging.getLogger("agentguard.gateway")


def _j(v) -> str:
    return json.dumps(v, default=str)


def load_rules(conn: Connection) -> list[Rule]:
    rows = conn.execute(text("""select id, tool, window_start, window_end, timezone
                                from auto_approve_rules where enabled order by id""")).mappings().all()
    return [Rule(r["id"], r["tool"], r["window_start"], r["window_end"], r["timezone"]) for r in rows]


def _execute(conn: Connection, spec: ToolDef, model) -> tuple[bool, dict]:
    sp = conn.begin_nested()  # savepoint: a failed tool rolls back, the audit row still commits
    try:
        result = spec.run(conn, model)
        sp.commit()
        return True, result
    except ToolError as e:
        sp.rollback()
        return False, {"error": str(e)}
    except Exception:
        sp.rollback()
        log.exception("tool %s crashed", spec.name)
        return False, {"error": "Internal error while running the tool."}


def handle_call(tool: str, raw_args: dict, reason: str, actor: str) -> dict:
    """Validate -> decide in code -> run now or queue. Always audited."""
    cfg = get_risk_config()
    reason = (reason or "").strip()[:300]
    model, err = validate_args(tool, raw_args)
    if err or model is None:
        with get_engine().begin() as conn:
            audit.record(conn, event="rejected", status="rejected", tool=tool, actor=actor,
                         risk=cfg.risk_of(tool), reason=reason, decision_reason=err,
                         args=raw_args if isinstance(raw_args, dict) else None)
        return {"status": "rejected", "error": err}
    spec = TOOLS[tool]
    args = model.model_dump()
    base = dict(tool=tool, actor=actor, target=target_of(args), reason=reason, args=args)
    with get_engine().begin() as conn:
        d = decide(tool, cfg, load_rules(conn), datetime.now(timezone.utc))
        if d.outcome == "run":
            ok, result = _execute(conn, spec, model)
            status = "executed" if ok else "failed"
            audit.record(conn, event=status, status=status, risk=d.risk, decision_reason=d.why,
                         result=result, **base)
            return {"status": status, "risk": d.risk, "decision": d.why, "result": result}
        pid = conn.execute(text("""
            insert into pending_actions (tool, args, risk, target, reason, policy_reason, requested_by)
            values (:t, CAST(:a AS jsonb), :r, :tg, :re, :pr, :by) returning id"""),
            {"t": tool, "a": _j(args), "r": d.risk, "tg": base["target"], "re": reason,
             "pr": d.why, "by": actor}).scalar_one()
        audit.record(conn, event="queued", status="pending", risk=d.risk, decision_reason=d.why,
                     pending_id=pid, **base)
    return {"status": "pending", "pending_id": pid, "risk": d.risk, "decision": d.why,
            "message": "Queued for human approval. Nothing has run."}


def _lock(conn: Connection, pid: int):
    row = conn.execute(text("select * from pending_actions where id = :i for update"), {"i": pid}).mappings().first()
    if row is None:
        raise GovernanceError("Pending action not found.", 404)
    if row["status"] != "pending":
        raise GovernanceError(f"This action is already {row['status']}.", 409)
    return row


def approve(pid: int, decided_by: str = "admin", note: str = "") -> dict:
    with get_engine().begin() as conn:
        row = _lock(conn, pid)
        if row["plan_id"] is not None:
            blocker = conn.execute(text("""
                select step_index from pending_actions
                where plan_id = CAST(:p AS uuid) and step_index < :i and status = 'pending'
                order by step_index limit 1"""), {"p": str(row["plan_id"]), "i": row["step_index"]}).scalar()
            if blocker is not None:
                raise GovernanceError(f"Resolve step {blocker + 1} of this plan first (steps depend on each other).", 409)
        base = dict(tool=row["tool"], actor=decided_by, target=row["target"], risk=row["risk"],
                    reason=row["reason"], pending_id=pid, args=row["args"])
        audit.record(conn, event="approved", status="approved", note=note,
                     decision_reason=f"Approved by {decided_by}.", **base)
        spec = TOOLS.get(row["tool"])
        model, err = validate_args(row["tool"], row["args"])
        if spec is None or model is None:
            ok, result = False, {"error": err or "unknown tool"}
        else:
            ok, result = _execute(conn, spec, model)
        status = "executed" if ok else "failed"
        conn.execute(text("""update pending_actions set status = :s, decided_by = :by, decision_note = :n,
                             decided_at = now(), result = CAST(:r AS jsonb) where id = :i"""),
                     {"s": status, "by": decided_by, "n": note, "r": _j(result), "i": pid})
        audit.record(conn, event=status, status=status, decision_reason="Ran after human approval.",
                     result=result, **base)
    return {"status": status, "pending_id": pid, "result": result}


def deny(pid: int, decided_by: str, note: str) -> dict:
    if len(note.strip()) < 3:
        raise GovernanceError("A note explaining the denial is required.", 422)
    with get_engine().begin() as conn:
        row = _lock(conn, pid)
        conn.execute(text("""update pending_actions set status = 'denied', decided_by = :by,
                             decision_note = :n, decided_at = now() where id = :i"""),
                     {"by": decided_by, "n": note, "i": pid})
        audit.record(conn, event="denied", status="denied", tool=row["tool"], actor=decided_by,
                     target=row["target"], risk=row["risk"], reason=row["reason"], note=note,
                     pending_id=pid, args=row["args"], decision_reason=f"Denied by {decided_by}.")
    return {"status": "denied", "pending_id": pid}


def list_pending(view: str = "pending") -> list[dict]:
    where, order = {
        "pending": ("status = 'pending'", "id asc"),
        "decided": ("status <> 'pending'", "decided_at desc nulls last, id desc"),
    }.get(view, ("true", "id desc"))
    with get_engine().connect() as conn:
        rows = conn.execute(text(f"select * from pending_actions where {where} order by {order} limit 100")).mappings().all()
    return [dict(r) for r in rows]


# ---- auto-approve rules (editable from the UI) ----
def list_rules() -> list[dict]:
    now = datetime.now(timezone.utc)
    with get_engine().connect() as conn:
        rows = conn.execute(text("""select id, tool, window_start, window_end, timezone, enabled, created_by,
                                    created_at from auto_approve_rules order by id""")).mappings().all()
    out = []
    for r in rows:
        rule = Rule(r["id"], r["tool"], r["window_start"], r["window_end"], r["timezone"])
        out.append({**dict(r), "window_start": r["window_start"].strftime("%H:%M"),
                    "window_end": r["window_end"].strftime("%H:%M"),
                    "active_now": bool(r["enabled"] and rule.active(now))})
    return out


def _rule_params(rule: RuleIn) -> dict:
    return {"t": rule.tool, "s": rule.window_start, "e": rule.window_end, "z": rule.timezone, "en": rule.enabled}


def create_rule(rule: RuleIn, actor: str = "admin") -> dict:
    with get_engine().begin() as conn:
        rid = conn.execute(text("""insert into auto_approve_rules (tool, window_start, window_end, timezone, enabled, created_by)
                                   values (:t, CAST(:s AS time), CAST(:e AS time), :z, :en, :by) returning id"""),
                           {**_rule_params(rule), "by": actor}).scalar_one()
        audit.record(conn, event="rule_created", status="ok", actor=actor, tool=rule.tool,
                     reason=f"{rule.window_start}-{rule.window_end} {rule.timezone}",
                     decision_reason="Auto-approve rule created.", note=f"rule #{rid}")
    return {"id": rid}


def update_rule(rid: int, rule: RuleIn, actor: str = "admin") -> dict:
    with get_engine().begin() as conn:
        row = conn.execute(text("""update auto_approve_rules set tool = :t, window_start = CAST(:s AS time),
                                   window_end = CAST(:e AS time), timezone = :z, enabled = :en
                                   where id = :i returning id"""), {**_rule_params(rule), "i": rid}).first()
        if row is None:
            raise GovernanceError("Rule not found.", 404)
        audit.record(conn, event="rule_updated", status="ok", actor=actor, tool=rule.tool,
                     reason=f"{rule.window_start}-{rule.window_end} {rule.timezone}",
                     decision_reason="Auto-approve rule updated.",
                     note=f"rule #{rid}, {'enabled' if rule.enabled else 'disabled'}")
    return {"id": rid}


def delete_rule(rid: int, actor: str = "admin") -> dict:
    with get_engine().begin() as conn:
        row = conn.execute(text("delete from auto_approve_rules where id = :i returning tool"), {"i": rid}).first()
        if row is None:
            raise GovernanceError("Rule not found.", 404)
        audit.record(conn, event="rule_deleted", status="ok", actor=actor, tool=row[0],
                     decision_reason="Auto-approve rule deleted.", note=f"rule #{rid}")
    return {"id": rid}


def directory() -> dict:
    """Read-only snapshot of the mock backend, so approvals visibly change something."""
    with get_engine().connect() as conn:
        users = conn.execute(text("""
            select u.email, u.full_name, u.department, u.status, u.must_change_password,
                   coalesce((select array_agg(l.license order by l.license)
                             from user_licenses l where l.user_id = u.id), '{}') as licenses
            from users u order by u.full_name""")).mappings().all()
        tickets = conn.execute(text("select id, requester_email, subject, priority, status from tickets order by id desc limit 25")).mappings().all()
        outbox = conn.execute(text("select id, to_email, subject, kind, sent, created_at from outbox order by id desc limit 10")).mappings().all()
        drafts = conn.execute(text("select id, ticket_id, status, body from ticket_replies order by id desc limit 10")).mappings().all()
    return {"users": [dict(r) for r in users], "tickets": [dict(r) for r in tickets],
            "outbox": [dict(r) for r in outbox], "drafts": [dict(r) for r in drafts]}
