"""Admin-password auth (header X-Admin-Password) with a small brute-force throttle."""
import hmac
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse

from .config import get_settings

_FAILS: dict[str, deque] = defaultdict(deque)
WINDOW_S, MAX_FAILS = 60.0, 8


def check_password(supplied: str) -> bool:
    expected = get_settings().admin_password
    return bool(expected) and hmac.compare_digest(supplied.encode(), expected.encode())


def _ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "")
    return xff.split(",")[-1].strip() or (request.client.host if request.client else "?")


def require_admin(request: Request) -> None:
    ip, now = _ip(request), time.monotonic()
    q = _FAILS[ip]
    while q and now - q[0] > WINDOW_S:
        q.popleft()
    if len(q) >= MAX_FAILS:
        raise HTTPException(429, "Too many failed attempts. Wait a minute.")
    if not check_password(request.headers.get("x-admin-password", "")):
        q.append(now)
        raise HTTPException(401, "Wrong or missing admin password.")


class AdminGate:
    """ASGI wrapper that protects the mounted MCP endpoint with the same password."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
            if not check_password(headers.get("x-admin-password", "")):
                await JSONResponse({"detail": "Unauthorized"}, status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)
