# Setup

Needs Python 3.11+, Node 20+, and free accounts on Supabase, Google AI Studio, Render, Vercel and GitHub.

## 1. Database
Create a Supabase project. Open Connect and copy the **Session pooler** string. It works over IPv4, which Render's free plan needs. URL-encode special characters in the password. This is `DATABASE_URL`.

## 2. Gemini key
Create a key at aistudio.google.com. This is `GEMINI_API_KEY`.

## 3. Backend (local)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # set ADMIN_PASSWORD, DATABASE_URL, GEMINI_API_KEY
pytest                                                # needs no database
python migrate.py --seed                              # add --reset to wipe and reseed
uvicorn app.main:app --reload --port 8000
```
Open http://localhost:8000/health. It should show `"status": "ok"`.
Make sure `backend/app/__init__.py` exists with double underscores. A file named `init.py` breaks every import.

## 4. Frontend (local)
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```
Open http://localhost:3000 and sign in with `ADMIN_PASSWORD`.

## 5. Planner evaluation (optional)
With the backend running and seeded:
```bash
cd backend && python evals/run_eval.py --start 0 --limit 10 --delay 8
```
The free Gemini quota is small. Run it in batches with `--start` and `--limit`.

## 6. Claude Desktop (optional)
Add this to `claude_desktop_config.json` using absolute paths, then restart Claude Desktop:
```json
{ "mcpServers": { "agentguard": {
  "command": "/ABS/PATH/backend/.venv/bin/python",
  "args": ["/ABS/PATH/backend/mcp_stdio.py"]
} } }
```
The server reads `backend/.env`. Its calls appear in the audit log as `claude-desktop` and follow the same rules.

## 7. Deploy
1. **Render:** New, Blueprint, pick the repo (it reads `render.yaml`). Set `ADMIN_PASSWORD`, `DATABASE_URL` and `GEMINI_API_KEY`. Leave `FRONTEND_URL` for step 3.
2. **Vercel:** import the repo, set Root Directory to `frontend`, and set `NEXT_PUBLIC_API_URL` to the Render URL.
3. Back on Render, set `FRONTEND_URL` to the Vercel URL (no trailing slash) and redeploy.
4. Seed the hosted database once from your machine: `cd backend && python migrate.py --seed`.
5. **Keepalive:** in GitHub, open Settings, Secrets and variables, Actions, and add the secret `API_URL` with the Render URL. Run the `keepalive` workflow once from the Actions tab. GitHub pauses scheduled workflows after 60 days without repo activity, so push a commit now and then.

## Troubleshooting
- **Browser CORS error:** `FRONTEND_URL` must exactly match the page's origin.
- **Database unreachable:** use the Session pooler string, not the direct connection.
- **429 from the agent:** the free Gemini quota is used up. Wait, or set `GEMINI_MODEL` to another Flash model.
- **First request is slow:** Render's free plan was asleep. The keepalive workflow prevents this.
- **A plan step fails:** an earlier step is still waiting. Approve steps in order.
