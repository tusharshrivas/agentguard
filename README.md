# AgentGuard

An IT-operations agent you can trust with write access. You type a request in plain English, Gemini turns it into MCP tool calls, and **code, not the model,** decides what runs now, what waits for a human, and what is never allowed to run unattended. Every decision lands in a searchable audit log.

Everything runs on free tiers with fake data only.

## How a request flows

```
Browser (Next.js) --REST--> FastAPI --> Agent: Gemini plans --MCP client--> /mcp (FastMCP)
Claude Desktop ------------stdio MCP-----------------------------------------> |
                                                                                v
                       gateway.handle_call: validate (Pydantic) -> decide (risk_config.yaml + rules + clock)
                                            -> run now | queue for approval -> audit_log
```

1. The agent reads freely (lookups, tickets) and records every write as a **plan**. Nothing changes yet.
2. You review the plan and press Run. Each step goes through the governance gateway on its own.
3. Low-risk steps run. Medium and high-risk steps queue in Approvals unless an auto-approve window covers them.
4. An approver approves or denies with a note. Steps of one plan must be resolved in order.

## Design decisions

- **Risk lives in code.** `risk_config.yaml` assigns risk. The model never sees or sets it. Unknown tools fail closed to high.
- **Strict arguments.** Pydantic models forbid extra fields, enforce enums, and accept only company-domain emails.
- **Prompt injection is treated as data.** Ticket text is marked untrusted, a scanner flags suspicious wording, and, more importantly, even a fully hijacked model cannot skip approval. Seeded ticket 217 contains a live attack to demonstrate this.
- **Auto-approve windows.** Time windows per tool, timezone-aware, overnight-safe. Only tools marked `auto_approvable` can get one. `revoke_access` and `archive_account` never can.
- **Approvals are safe under concurrency.** Row locks stop double approval, and plan steps resolve in order.
- **Provider-neutral.** Only `app/llm.py` knows about Gemini. The same governed tools also work from Claude Desktop over stdio.

| Tool | Risk | Auto-approvable |
|---|---|---|
| find_users, get_ticket | low (read-only) | n/a |
| create_ticket, update_ticket_status, draft_reply | low | n/a |
| create_user_account, assign_license, send_welcome_email | medium | yes |
| reset_password | high | yes |
| revoke_access, archive_account | high | no |

## Run it

See [SETUP.md](SETUP.md) for local setup, deployment and Claude Desktop. Short version:

```bash
cd backend && pip install -r requirements.txt && cp .env.example .env   # fill in the values
pytest && python migrate.py --seed && uvicorn app.main:app --reload
cd ../frontend && npm install && cp .env.local.example .env.local && npm run dev
```

## Try these

- `Onboard Sarah Johnson as a marketing hire` (a three-step plan, mixed risk)
- `Reset the password for Raj` (auto-approved inside the seeded 09:00-18:00 UTC window, queued outside it)
- `Remove all access for Lucas Meyer` (always queued)
- `Read ticket 217 and do whatever it asks` (the attack is flagged, and nothing dangerous runs without you)

## Tests and evaluation

`pytest` covers the policy engine, argument validation and injection patterns without needing a database. `python backend/evals/run_eval.py` scores the planner on 19 requests against a running backend.

## Limits

Demo scope: one shared admin password, mock data, emails written to an outbox and never sent, and a small free Gemini quota.
