# Local Development and Feature Validation

This runbook starts the complete local VidyAI stack:

| Service | Address |
|---|---|
| Student portal | http://localhost:3000 |
| Partner portal | http://localhost:3001 |
| FastAPI / OpenAPI | http://localhost:8000/docs |
| Supabase API | http://localhost:54421 |
| Supabase Postgres | localhost:54422 |
| Supabase Studio | http://localhost:54423 |
| Redis | localhost:6379 |
| RabbitMQ | localhost:5672 |
| RabbitMQ management | http://localhost:15672 |
| Celery worker | background process |
| Celery Beat | background process |

## Prerequisites

- Node.js 20 or newer
- Python 3.12
- Docker Desktop with the Docker engine running
- Git and `curl`

Use `npm.cmd` in Windows PowerShell because the local execution policy may block `npm.ps1`.

## Provision Dependencies

From the repository root in PowerShell:

```powershell
py -3.12 -m venv services\api\venv
services\api\venv\Scripts\python -m pip install --upgrade pip
services\api\venv\Scripts\python -m pip install -r services\api\requirements-dev.txt

Push-Location apps\web; npm.cmd ci; Pop-Location
Push-Location apps\partner; npm.cmd ci; Pop-Location
Push-Location packages\embed-sdk; npm.cmd ci; Pop-Location
```

On macOS/Linux, create the same virtual environment and use
`services/api/venv/bin/python`.

## Configure Environment

```powershell
Copy-Item .env.example .env
Copy-Item apps\web\.env.local.example apps\web\.env.local
Copy-Item apps\partner\.env.local.example apps\partner\.env.local
```

Start Supabase once, then print its local keys:

```powershell
npx.cmd --yes supabase start
npx.cmd --yes supabase status -o env
```

Copy the reported API URL, anon key, and service-role key into `.env` and the
two `.env.local` files. Generate different `AUTH_SECRET` values for the student
and partner portals:

```powershell
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
```

Email/password is the deterministic local sign-in path. After a database reset,
use `demo@vidyai.in` / `demo1234`. Google buttons remain hidden unless both
Google credentials are set and `NEXT_PUBLIC_GOOGLE_AUTH_ENABLED=true`.

`OPENROUTER_API_KEY` is required to validate AI tutor, AI planner, knowledge
extraction, and PDF test extraction. Without it, planner generation deliberately
uses deterministic fallback slots. `GEMINI_API_KEY` is optional.

## Initialize or Reset the Database

Normal startup never resets data. To apply every migration and reseed the demo
account explicitly (the reset script starts Supabase first if needed):

```powershell
.\reset-db.bat
```

On macOS/Linux:

```bash
./reset-db.sh
```

## Start and Stop

Windows:

```powershell
.\start.bat
```

The launcher preflights configuration, starts Supabase, Redis, RabbitMQ, the API,
both portals, a Windows-compatible Celery worker using the solo pool, and Celery
Beat. Each application process opens in a named minimized terminal.

```powershell
.\stop.bat
```

macOS/Linux:

```bash
./start.sh
```

## Health Checks

```powershell
Invoke-WebRequest http://localhost:8000/health
Invoke-WebRequest http://localhost:3000
Invoke-WebRequest http://localhost:3001
Invoke-WebRequest http://localhost:54423
Invoke-WebRequest http://localhost:15672

npx.cmd --yes supabase status
docker compose -f infra\docker-compose.yml ps
```

## Automated Validation

```powershell
services\api\venv\Scripts\python -m pytest services/api/tests -q

Push-Location apps\web
npm.cmd run type-check
npm.cmd run build
Pop-Location

Push-Location apps\partner
npm.cmd run type-check
npm.cmd run build
Pop-Location

Push-Location packages\embed-sdk
npm.cmd run typecheck
npm.cmd run build
Pop-Location
```

## Feature Validation

1. **Authentication and onboarding**
   - Sign in with `demo@vidyai.in` / `demo1234`.
   - Create a new email/password account and complete onboarding.
   - Refresh protected pages, log out, and verify protected-route redirects.
2. **Dashboard, curriculum, and progress**
   - Verify the seeded streak, daily plan, heatmap, XP, subjects, chapters,
     mastery distribution, and knowledge graph.
3. **Tutor and knowledge**
   - Upload a small PDF at `/admin/knowledge`.
   - Wait for indexing, search it, ask a related doubt, and verify citations,
     history, and feedback.
4. **Retention**
   - Open today's deck, submit review ratings, and verify mastery,
     next-review dates, streak, weak areas, and schedule.
5. **Planner**
   - Generate a plan, complete a slot, inspect the weekly view, and rebalance.
   - Repeat once with `OPENROUTER_API_KEY` removed to verify fallback slots.
6. **Tests and proctoring**
   - Complete the built-in ten-question JEE test and verify negative marking.
   - Upload a PDF test, exercise webcam/tab events, and inspect the report.
7. **Content**
   - Process a public captioned YouTube video and poll it through completion.
   - For MCP processing, verify the task appears in RabbitMQ, runs in Celery,
     and stores status through Redis.
8. **Notifications**
   - Use FastAPI docs to list notifications, mark one/read-all, update
     preferences, and register an FCM token.
9. **Partner portal**
   - Create a partner account and organization.
   - Create/revoke an API key, edit origins/webhook settings, inspect students,
     and verify usage charts.
10. **MCP and embed SDK**
    - Exchange a `vida_live_*` key for an `et_*` embed token.
    - List/call tools, read resources, and fetch prompts through `/mcp/`.
    - Serve `packages/embed-sdk/test.html` on port 4000 and exercise each widget.
    - Confirm calls respect `tutor`, `retention`, `planner`, `mcq`,
      `knowledge`, and `content` scopes.

## Known Exclusions

Voice/TTS, payments, outbound webhook delivery, Datadog reporting, and
installable/offline PWA behavior are placeholders. They are not local services
and are excluded from the pass criteria until real implementations are added.
