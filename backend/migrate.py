"""Apply schema (and optional demo data). Usage: python migrate.py [--seed] [--reset]"""
import sys
from pathlib import Path

from app.db import get_engine

SQL_DIR = Path(__file__).resolve().parent / "sql"
DROP = (
    "drop table if exists audit_log, auto_approve_rules, pending_actions, messages, plans, "
    "conversations, outbox, ticket_replies, tickets, user_licenses, users cascade;"
)


def run(sql: str) -> None:
    raw = get_engine().raw_connection()  # raw cursor: multi-statement scripts, no % interpolation
    try:
        raw.cursor().execute(sql)
        raw.commit()
    finally:
        raw.close()


if __name__ == "__main__":
    flags = set(sys.argv[1:])
    if "--reset" in flags:
        run(DROP)
        flags.add("--seed")
    run((SQL_DIR / "schema.sql").read_text())
    if "--seed" in flags:
        run((SQL_DIR / "seed.sql").read_text())
    print("migration done" + (" (seeded)" if "--seed" in flags else ""))
