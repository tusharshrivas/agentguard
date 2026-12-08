"""FastAPI app: REST API for the dashboard + the governed MCP server mounted at /mcp."""
import asyncio
import contextlib
import functools
import logging
from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import agent, audit, gateway
from .auth import AdminGate, require_admin
from .config import get_risk_config, get_settings
from .db import get_engine, ping
from .governance import GovernanceError, check_config
from .llm import LLMError
from .mcp_server import build_server
from .schemas import ChatIn, DecisionIn, RuleIn
from .tools import TOOLS

log = logging.getLogger("agentguard")
settings = get_settings()
mcp = build_server("agent")
mcp_asgi = mcp.streamable_http_app()


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    if not settings.admin_password:
        raise RuntimeError("ADMIN_PASSWORD must be set")
    problems = check_config(get_risk_config())
    if problems:
        raise RuntimeError("risk_config.yaml mismatch: " + "; ".join(problems))
    async with mcp.session_manager.run():  # FastAPI does not run mounted sub-app lifespans
        yield


app = FastAPI(title="AgentGuard", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=[settings.frontend_url],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["content-type", "x-admin-password"],
)
app.mount("/mcp", AdminGate(mcp_asgi))


@app.exception_handler(GovernanceError)
async def _gov_error(_, exc: GovernanceError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)


@app.exception_handler(LLMError)
async def _llm_error(_, exc: LLMError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)


def safe(fn):
    """Turn unexpected errors into HTTPException so the response still carries CORS headers."""
    if asyncio.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def awrap(*a, **k):
            try:
                return await fn(*a, **k)
            except (GovernanceError, LLMError, HTTPException):
                raise
            except Exception as e:
                log.exception("route failed")
                raise HTTPException(500, "Internal error") from e
        return awrap

    @functools.wraps(fn)
    def wrap(*a, **k):
        try:
            return fn(*a, **k)
        except (GovernanceError, LLMError, HTTPException):
            raise
        except Exception as e:
            log.exception("route failed")
            raise HTTPException(500, "Internal error") from e
    return wrap


@app.get("/health")
def health():
    try:
        ping()  # touches the DB: keeps Supabase from pausing
    except Exception:
        log.exception("health: database unreachable")
        return JSONResponse({"status": "degraded", "db": "down"}, status_code=503)
    return {"status": "ok", "db": "up", "time": datetime.now(timezone.utc).isoformat()}


api = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])


@api.get("/me")
def me():
    return {"ok": True}


@api.post("/chat")
@safe
async def chat(body: ChatIn):
    return await agent.chat(body.conversation_id, body.message)


@api.get("/conversations/{cid}")
@safe
def conversation(cid: UUID):
    return agent.get_conversation(str(cid))


@api.post("/plans/{pid}/run")
@safe
async def run_plan(pid: UUID):
    return await agent.run_plan(str(pid))


@api.post("/plans/{pid}/cancel")
@safe
def cancel_plan(pid: UUID):
    return agent.cancel_plan(str(pid))


@api.get("/pending")
@safe
def pending(view: str = Query("pending", pattern="^(pending|decided|all)$")):
    return gateway.list_pending(view)


@api.post("/pending/{pid}/approve")
@safe
def approve(pid: int, body: DecisionIn | None = None):
    body = body or DecisionIn()
    return gateway.approve(pid, body.decided_by, body.note)


@api.post("/pending/{pid}/deny")
@safe
def deny(pid: int, body: DecisionIn):
    return gateway.deny(pid, body.decided_by, body.note)


@api.get("/audit")
@safe
def audit_log(tool: str | None = None, status: str | None = None, user: str | None = None,
              q: str | None = None, date_from: date | None = None, date_to: date | None = None,
              limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    with get_engine().connect() as conn:
        return audit.search(conn, tool=tool, status=status, user=user, q=q, limit=limit, offset=offset,
                            date_from=date_from.isoformat() if date_from else None,
                            date_to=date_to.isoformat() if date_to else None)


@api.get("/rules")
@safe
def rules():
    return gateway.list_rules()


@api.post("/rules")
@safe
def create_rule(body: RuleIn):
    return gateway.create_rule(body)


@api.put("/rules/{rid}")
@safe
def update_rule(rid: int, body: RuleIn):
    return gateway.update_rule(rid, body)


@api.delete("/rules/{rid}")
@safe
def delete_rule(rid: int):
    return gateway.delete_rule(rid)


@api.get("/policy")
@safe
def policy():
    cfg = get_risk_config()
    return {"max_plan_steps": cfg.max_plan_steps, "default_timezone": settings.default_timezone,
            "tools": [{"name": n, "description": t.description, "risk": cfg.risk_of(n),
                       "read_only": cfg.is_read_only(n), "auto_approvable": cfg.auto_approvable(n)}
                      for n, t in TOOLS.items()]}


@api.get("/directory")
@safe
def directory():
    return gateway.directory()


app.include_router(api)
