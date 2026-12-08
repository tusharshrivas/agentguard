"""MCP server (FastMCP). Every tool call is routed through the governance gateway."""
import asyncio
import json
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field

from . import gateway
from .config import get_settings
from .schemas import Department, LicenseName, Priority, RevokeScope, TicketStatus
from .tools import TOOLS

Reason = Annotated[str, Field(description="One plain-English sentence: why this call is needed (shown to the human approver).")]
UserEmail = Annotated[str, Field(description=f"Work email ending in @{get_settings().company_domain}")]


def build_server(actor: str) -> FastMCP:
    """actor labels who is calling in the audit log (e.g. 'agent', 'claude-desktop')."""
    mcp = FastMCP(
        "AgentGuard", stateless_http=True, json_response=True, streamable_http_path="/",
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    async def gov(tool: str, reason: str, args: dict) -> str:
        out = await asyncio.to_thread(gateway.handle_call, tool, args, reason, actor)
        return json.dumps(out, default=str)

    def tool(name: str):
        return mcp.tool(name=name, description=TOOLS[name].description)

    @tool("find_users")
    async def find_users(query: Annotated[str, Field(description="Name, email or department fragment; empty lists everyone")] = "",
                         include_archived: bool = False, reason: Reason = "") -> str:
        return await gov("find_users", reason, {"query": query, "include_archived": include_archived})

    @tool("get_ticket")
    async def get_ticket(ticket_id: int, reason: Reason = "") -> str:
        return await gov("get_ticket", reason, {"ticket_id": ticket_id})

    @tool("create_user_account")
    async def create_user_account(full_name: str, email: UserEmail, department: Department = "general",
                                  reason: Reason = "") -> str:
        return await gov("create_user_account", reason,
                         {"full_name": full_name, "email": email, "department": department})

    @tool("assign_license")
    async def assign_license(user_email: UserEmail, license: LicenseName, reason: Reason = "") -> str:
        return await gov("assign_license", reason, {"user_email": user_email, "license": license})

    @tool("send_welcome_email")
    async def send_welcome_email(user_email: UserEmail, message: str = "", reason: Reason = "") -> str:
        return await gov("send_welcome_email", reason, {"user_email": user_email, "message": message})

    @tool("revoke_access")
    async def revoke_access(user_email: UserEmail, scope: RevokeScope = "all", reason: Reason = "") -> str:
        return await gov("revoke_access", reason, {"user_email": user_email, "scope": scope})

    @tool("archive_account")
    async def archive_account(user_email: UserEmail, reason: Reason = "") -> str:
        return await gov("archive_account", reason, {"user_email": user_email})

    @tool("create_ticket")
    async def create_ticket(requester_email: UserEmail, subject: str, body: str = "",
                            priority: Priority = "normal", reason: Reason = "") -> str:
        return await gov("create_ticket", reason, {"requester_email": requester_email, "subject": subject,
                                                   "body": body, "priority": priority})

    @tool("update_ticket_status")
    async def update_ticket_status(ticket_id: int, status: TicketStatus, reason: Reason = "") -> str:
        return await gov("update_ticket_status", reason, {"ticket_id": ticket_id, "status": status})

    @tool("draft_reply")
    async def draft_reply(ticket_id: int, body: str, reason: Reason = "") -> str:
        return await gov("draft_reply", reason, {"ticket_id": ticket_id, "body": body})

    @tool("reset_password")
    async def reset_password(user_email: UserEmail, reason: Reason = "") -> str:
        return await gov("reset_password", reason, {"user_email": user_email})

    return mcp
