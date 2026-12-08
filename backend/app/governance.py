"""Pure policy: risk lookup, auto-approve windows, argument validation. No DB, no LLM."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ValidationError

from .config import RiskConfig
from .tools import TOOLS


class GovernanceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def in_window(start: time, end: time, now_t: time) -> bool:
    if start < end:
        return start <= now_t < end
    return now_t >= start or now_t < end  # overnight window


@dataclass(frozen=True)
class Rule:
    id: int
    tool: str
    start: time
    end: time
    tz: str = "UTC"

    def label(self) -> str:
        return f"#{self.id} {self.tool} {self.start:%H:%M}-{self.end:%H:%M} {self.tz}"

    def active(self, now: datetime) -> bool:
        return in_window(self.start, self.end, now.astimezone(ZoneInfo(self.tz)).time())


@dataclass(frozen=True)
class Decision:
    outcome: str  # "run" | "queue"
    risk: str
    why: str
    rule_id: int | None = None


def decide(tool: str, cfg: RiskConfig, rules: list[Rule], now: datetime) -> Decision:
    """The ONLY place that decides run-vs-queue. Inputs: config + rules + clock. Never the LLM."""
    risk = cfg.risk_of(tool)
    if risk == "low":
        return Decision("run", risk, "Low risk: runs immediately.")
    if cfg.auto_approvable(tool):
        for r in rules:
            if r.tool == tool and r.active(now):
                return Decision("run", risk, f"Auto-approved by rule {r.label()}.", r.id)
        return Decision("queue", risk, f"{risk.title()} risk: needs human approval (no auto-approve rule matches now).")
    return Decision("queue", risk, f"{risk.title()} risk: needs human approval (auto-approve is not allowed for this tool).")


def validate_args(tool: str, raw: object) -> tuple[BaseModel | None, str | None]:
    spec = TOOLS.get(tool)
    if spec is None:
        return None, f"unknown tool '{tool}'"
    if not isinstance(raw, dict):
        return None, "arguments must be an object"
    try:
        return spec.args_model.model_validate(raw), None
    except ValidationError as e:
        return None, "; ".join(f"{'.'.join(map(str, x['loc'])) or 'args'}: {x['msg']}" for x in e.errors())


def target_of(args: dict) -> str | None:
    for key in ("user_email", "email", "requester_email"):
        if args.get(key):
            return str(args[key])
    return f"ticket:{args['ticket_id']}" if args.get("ticket_id") else None


def check_config(cfg: RiskConfig) -> list[str]:
    problems = [f"{n} is registered but missing in risk_config.yaml" for n in TOOLS if n not in cfg.tools]
    problems += [f"{n} is in risk_config.yaml but has no tool" for n in cfg.tools if n not in TOOLS]
    return problems
