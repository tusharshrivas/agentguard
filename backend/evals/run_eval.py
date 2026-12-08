"""Planner eval. Sends each request to a RUNNING, seeded backend and scores the proposed plan.
Nothing is executed (plans are only proposed). Free Gemini quota is small: use --start/--limit to resume.
Usage: python evals/run_eval.py [--api http://localhost:8000] [--start 0] [--limit 20] [--delay 8]
Score per case: 0 if wrong tool sequence or a forbidden tool; else 0.5 + 0.5 * (matched args / expected args)."""
import argparse
import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / ".env")


def score_case(case: dict, steps: list[dict]) -> tuple[float, str]:
    exp, got = case["expected"], [(s["tool"], s["args"]) for s in steps]
    bad = [t for t, _ in got if t in case.get("forbidden", [])]
    if bad:
        return 0.0, f"forbidden tool proposed: {bad}"
    got_names, exp_names = [t for t, _ in got], [e["tool"] for e in exp]
    if case.get("allow_extra"):  # expected calls must appear in order; extras are fine
        picked, i = [], 0
        for tool, args in got:
            if i < len(exp) and tool == exp[i]["tool"]:
                picked.append(args)
                i += 1
        if i < len(exp):
            return 0.0, f"expected {exp_names}, got {got_names}"
    else:
        if got_names != exp_names:
            return 0.0, f"expected {exp_names}, got {got_names}"
        picked = [a for _, a in got]
    checks = [(a, k, v) for e, a in zip(exp, picked) for k, v in e.get("args", {}).items()]
    if not checks:
        return 1.0, "ok"
    hits = sum(1 for a, k, v in checks if str(a.get(k, "")).lower() == str(v).lower())
    return 0.5 + 0.5 * hits / len(checks), f"tools ok, args {hits}/{len(checks)}"


def ask(client: httpx.Client, api: str, headers: dict, message: str, retries: int = 2, wait: int = 45) -> dict:
    for attempt in range(retries + 1):
        r = client.post(f"{api}/api/chat", json={"message": message}, headers=headers)
        if r.status_code == 429 and attempt < retries:
            time.sleep(wait)  # free-tier rate limit: wait and retry
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("unreachable")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--delay", type=float, default=8.0)
    args = ap.parse_args()
    cases = json.loads((HERE / "cases.json").read_text())[args.start:args.start + args.limit]
    headers = {"x-admin-password": os.getenv("ADMIN_PASSWORD", "")}
    total, errors = 0.0, 0
    with httpx.Client(timeout=180) as client:
        for i, case in enumerate(cases, args.start + 1):
            try:
                data = ask(client, args.api, headers, case["request"])
                score, note = score_case(case, (data.get("plan") or {}).get("steps", []))
            except Exception as e:
                score, note, errors = 0.0, f"error: {e}", errors + 1
            total += score
            print(f"{i:>2}. {score:.2f}  {case['request'][:58]:<58}  {note}", flush=True)
            time.sleep(args.delay)
    n = len(cases)
    print(f"\nSCORE: {total:.1f} / {n}  ({100 * total / max(n, 1):.0f}%)" + (f"   [{errors} errors]" if errors else ""))


if __name__ == "__main__":
    main()
