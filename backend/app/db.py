"""Lazy SQLAlchemy engine (small pool + pre-ping: friendly to Supabase free poolers)."""
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import get_settings


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return create_engine(
        url, pool_size=3, max_overflow=2, pool_pre_ping=True, pool_recycle=240,
        connect_args={"connect_timeout": 15},
    )


def ping() -> None:
    with get_engine().connect() as conn:
        conn.execute(text("select 1"))
