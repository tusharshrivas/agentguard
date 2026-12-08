"""Pydantic models: strict tool arguments (extra=forbid) and API request bodies."""
import re
from datetime import time
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import (BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints,
                      field_validator, model_validator)

from .config import get_risk_config, get_settings

Department = Literal["general", "marketing", "sales", "finance", "engineering", "operations", "hr"]
LicenseName = Literal["email_basic", "office_suite", "crm_seat", "design_tools", "vpn_access"]
RevokeScope = Literal["all", "email_basic", "office_suite", "crm_seat", "design_tools", "vpn_access"]
TicketStatus = Literal["open", "in_progress", "waiting", "resolved", "closed"]
Priority = Literal["low", "normal", "high"]

_EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")


def _email(v: object) -> str:
    if not isinstance(v, str):
        raise ValueError("email must be a string")
    v = v.strip().lower()
    if len(v) > 120 or not _EMAIL_RE.match(v):
        raise ValueError("not a valid email address")
    domain = get_settings().company_domain
    if not v.endswith("@" + domain):
        raise ValueError(f"email must end with @{domain} (all data is fake)")
    return v


Email = Annotated[str, BeforeValidator(_email)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80,
                                        pattern=r"^[A-Za-z][A-Za-z .'-]*$")]
Subject = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
ReplyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
TicketId = Annotated[int, Field(ge=1, le=999_999)]


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FindUsersArgs(ToolArgs):
    query: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    include_archived: bool = False


class GetTicketArgs(ToolArgs):
    ticket_id: TicketId


class CreateUserAccountArgs(ToolArgs):
    full_name: Name
    email: Email
    department: Department = "general"


class AssignLicenseArgs(ToolArgs):
    user_email: Email
    license: LicenseName


class SendWelcomeEmailArgs(ToolArgs):
    user_email: Email
    message: ShortText = ""


class RevokeAccessArgs(ToolArgs):
    user_email: Email
    scope: RevokeScope = "all"


class ArchiveAccountArgs(ToolArgs):
    user_email: Email


class CreateTicketArgs(ToolArgs):
    requester_email: Email
    subject: Subject
    body: LongText = ""
    priority: Priority = "normal"


class UpdateTicketStatusArgs(ToolArgs):
    ticket_id: TicketId
    status: TicketStatus


class DraftReplyArgs(ToolArgs):
    ticket_id: TicketId
    body: ReplyText


class ResetPasswordArgs(ToolArgs):
    user_email: Email


# ---- API bodies ----
class ChatIn(BaseModel):
    conversation_id: UUID | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]


class DecisionIn(BaseModel):
    note: ShortText = ""
    decided_by: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40,
                                                 pattern=r"^[A-Za-z0-9 ._@-]+$")] = "admin"


class RuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str
    window_start: str
    window_end: str
    timezone: str = "UTC"
    enabled: bool = True

    @field_validator("tool")
    @classmethod
    def _tool(cls, v: str) -> str:
        if not get_risk_config().auto_approvable(v):
            raise ValueError("tool is unknown, low-risk, or not allowed to be auto-approved")
        return v

    @field_validator("window_start", "window_end")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        try:
            return time.fromisoformat(v).strftime("%H:%M")
        except ValueError:
            raise ValueError("use HH:MM, 24-hour") from None

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except Exception:
            raise ValueError("unknown IANA timezone, e.g. UTC or Asia/Kolkata") from None
        return v

    @model_validator(mode="after")
    def _distinct(self) -> "RuleIn":
        if self.window_start == self.window_end:
            raise ValueError("window start and end must differ")
        return self
