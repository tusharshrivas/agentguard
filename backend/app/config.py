"""Settings from env + the risk config (YAML). Risk is decided here, never by the LLM."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
RISK_LEVELS = ("low", "medium", "high")


def _db_url(raw: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if raw.startswith(prefix):
            return "postgresql+psycopg2://" + raw[len(prefix):]
    return raw


@dataclass(frozen=True)
class Settings:
    admin_password: str
    database_url: str
    frontend_url: str
    llm_provider: str
    gemini_api_key: str
    gemini_model: str
    company_domain: str
    default_timezone: str
    mcp_url: str


@lru_cache
def get_settings() -> Settings:
    env = os.getenv
    return Settings(
        admin_password=env("ADMIN_PASSWORD", ""),
        database_url=_db_url(env("DATABASE_URL", "")),
        frontend_url=env("FRONTEND_URL", "http://localhost:3000").rstrip("/"),
        llm_provider=env("LLM_PROVIDER", "gemini").lower(),
        gemini_api_key=env("GEMINI_API_KEY", ""),
        gemini_model=env("GEMINI_MODEL", "gemini-3.8-flash"),
        company_domain=env("COMPANY_DOMAIN", "acme-demo.test").lower(),
        default_timezone=env("DEFAULT_TIMEZONE", "UTC"),
        mcp_url=env("MCP_URL", f"http://127.0.0.1:{env('PORT', '8000')}/mcp/"),
    )


@dataclass(frozen=True)
class ToolPolicy:
    risk: str
    read_only: bool = False
    auto_approvable: bool = False


@dataclass(frozen=True)
class RiskConfig:
    default_risk: str
    max_plan_steps: int
    tools: dict[str, ToolPolicy]

    def risk_of(self, tool: str) -> str:
        p = self.tools.get(tool)
        return p.risk if p else self.default_risk  # unknown tools fail closed

    def is_read_only(self, tool: str) -> bool:
        p = self.tools.get(tool)
        return bool(p and p.read_only)

    def auto_approvable(self, tool: str) -> bool:
        p = self.tools.get(tool)
        return bool(p and p.auto_approvable and p.risk != "low")


def parse_risk_config(data: dict) -> RiskConfig:
    default = data.get("default_risk", "high")
    if default not in RISK_LEVELS:
        raise ValueError(f"default_risk must be one of {RISK_LEVELS}")
    tools: dict[str, ToolPolicy] = {}
    for name, p in (data.get("tools") or {}).items():
        risk = p.get("risk")
        read_only, auto = bool(p.get("read_only", False)), bool(p.get("auto_approvable", False))
        if risk not in RISK_LEVELS:
            raise ValueError(f"{name}: invalid risk {risk!r}")
        if read_only and risk != "low":
            raise ValueError(f"{name}: read_only tools must be low risk")
        if auto and risk == "low":
            raise ValueError(f"{name}: low-risk tools never need auto-approval")
        tools[name] = ToolPolicy(risk, read_only, auto)
    return RiskConfig(default, int(data.get("max_plan_steps", 12)), tools)


@lru_cache
def get_risk_config() -> RiskConfig:
    return parse_risk_config(yaml.safe_load((ROOT / "risk_config.yaml").read_text()))
