# Cehpoint Multilingual Helpdesk

A production-ready, multilingual customer support helpdesk and intelligent ticket routing platform built with **FastAPI**, **SQLAlchemy 2.0**, **React**, **TypeScript**, and **Tailwind CSS**.

Designed to handle customer support across **English**, **Hindi (Devanagari)**, **Hinglish (romanised)**, **Bangla (Bengali script)**, and **Banglish (romanised)** with deterministic offline classification, SLA-backed queue routing, an Agent Workspace, multilingual AI reply drafts, and live analytics.

---

## Key Features

- **Multilingual Language & Script Detection (Offline-First)**:
  - Accurately classifies **English**, **Hindi (Devanagari)**, **Hinglish (Latin)**, **Bangla (Bengali)**, and **Banglish (Latin)**, including mixed-script inputs (e.g. English subject + Bangla/Hindi body).
  - Achieves **>=95% language detection accuracy** across the 600-ticket benchmark dataset (`backend/evaluate.py`).
- **Hybrid Routing Rules & Triage**:
  - Priority-ordered keyword and category rules with `min_confidence` thresholds.
  - Deterministic **urgent security escalation** for ransomware, hacked accounts, phishing, and data breaches.
  - Low-confidence tickets automatically route to the **Triage** queue (`1h` SLA).
  - Admin-only Routing Rules CRUD + live routing simulator (`POST /api/rules/test`).
- **Agent Workspace & Ticket Lifecycle**:
  - Assign tickets to yourself or another agent (`POST /api/tickets/{ref}/assign`).
  - Transition lifecycle status (`open` -> `in_progress` -> `pending` -> `resolved` -> `closed`) with automatic `resolved_at` and system audit notes.
  - Send **Public Replies** (tracks `first_responded_at` SLA) or **Internal Notes**.
  - Reroute tickets with full `Correction` audit history (`POST /api/tickets/{ref}/reroute`).
- **Live SLA Timers**:
  - Queue SLA targets: **Security (30m)**, **Triage (1h)**, **Technical (2h)**, **Account (3h)**, **Billing (4h)**, **Other (8h)**, tightened automatically for urgent/high tickets.
  - Live countdown badges (`on-track` green, `due-soon` amber, `breached` red) in the Queue Inbox and Ticket Workspace.
- **Multilingual AI Reply Drafts (Offline-Safe + Optional Gemini)**:
  - `POST /api/tickets/{ref}/draft-reply` generates polite, context-aware replies **strictly in the customer's detected language & script**, including immediate containment steps for ransomware/security incidents.
  - Works 100% offline using deterministic templates by default; optionally uses Google Gemini (`GEMINI_API_KEY`) when configured.
- **Reports & Analytics Dashboard**:
  - Aggregated counts by queue, language, urgency, and status; overall & per-queue SLA compliance; average first-response & resolution times; and top misclassified language/category pairs.

---

## Demo Credentials

The idempotent database seeder (`python -m backend.seed`) creates 600 multilingual tickets, 6 queues, 16 routing rules, and the following accounts:

| Role  | Email                  | Password             | Name             |
|-------|------------------------|----------------------|------------------|
| Admin | `admin@cehpoint.in`    | `CehpointAdmin#2026` | Rohan Mukherjee  |
| Agent | `agent.en@cehpoint.in` | `AgentPass#2026`     | Priya Nair       |
| Agent | `agent.hi@cehpoint.in` | `AgentPass#2026`     | Ankit Verma      |
| Agent | `agent.bn@cehpoint.in` | `AgentPass#2026`     | Subhankar Sen    |

---

## Local Setup

### Prerequisites
- Python 3.11+ (tested on Python 3.12 / 3.14)
- Node.js 18+ and `npm`

### 1. Windows (PowerShell)

```powershell
# Clone & enter repository
cd D:\Projects\cehpoint-helpdesk

# Create virtual environment & install backend dependencies
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt

# Copy environment template (optional for local SQLite dev)
Copy-Item .env.example .env

# Seed 600 multilingual tickets, queues, rules & demo users
.\.venv\Scripts\python.exe -m backend.seed

# Start FastAPI backend (port 8000)
.\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
```

In a second PowerShell terminal:

```powershell
cd D:\Projects\cehpoint-helpdesk\frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser (Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`).

### 2. Linux / macOS (bash/zsh)

```bash
# Create virtual environment & install backend dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# Copy environment template
cp .env.example .env

# Seed database & start FastAPI backend
python -m backend.seed
uvicorn backend.app.main:app --reload --port 8000
```

In a second terminal:

```bash
npm --prefix frontend install
npm --prefix frontend run dev
```

---

## Deployment on Render

This repository includes a Render Blueprint (`render.yaml`) and root `Dockerfile`:

1. Push the repository to GitHub/GitLab.
2. In the **Render Dashboard**, click **New + -> Blueprint** and select this repository.
3. Render will provision two services from `render.yaml`:
   - **`cehpoint-helpdesk-api`** (Python Web Service): runs `python -m backend.seed && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`, with health check at `/health` and auto-generated `JWT_SECRET`.
   - **`cehpoint-helpdesk-web`** (Static Site): builds `frontend/dist` with `VITE_API_URL` pointing to the backend URL and SPA rewrite `/* -> /index.html`.
4. Update `CORS_ORIGINS` on the backend service if you use a custom domain, and optionally add `GEMINI_API_KEY` to enable live Gemini reply drafting.

### Environment Variables

See `.env.example` for all supported variables:

- `DATABASE_URL` — SQLite (`sqlite:///./data/helpdesk.db`) or PostgreSQL (`postgresql+psycopg://...`)
- `JWT_SECRET` (or `JWT_SECRET_KEY`) — Secret key for signing JWT tokens
- `CORS_ORIGINS` — Comma-separated allowed origins for CORS
- `GEMINI_API_KEY` — Optional Gemini API key for AI reply drafts (offline templates used when unset)
- `GEMINI_MODEL` — Gemini model ID (default: `gemini-2.5-flash`)
- `VITE_API_URL` — Backend API base URL for production frontend builds

---

## Test Suite

Run the full automated test suite and frontend production build:

```powershell
# Backend pytest suite (28/28 tests passing)
.\.venv\Scripts\pytest.exe -v

# Frontend TypeScript check & Vite production build
npm --prefix frontend run build
```

- `tests/test_day1.py` (12 tests): Health check, 6 queues, multilingual public intake, rate limiting, JSON bulk import & deduplication, filters, 600-ticket seed integrity, JWT login.
- `tests/test_day2.py` (7 tests): Offline language detection >=95%, mixed-script regression, ransomware/hacked escalation, low-confidence triage routing, admin-only rules CRUD & RBAC, reroute audit trail.
- `tests/test_day3.py` (9 tests): SLA calculation & breach flags, agent assign/status/public-reply/internal-note lifecycle, multilingual AI draft reply across all 5 languages/scripts, `/api/reports/summary` aggregation, and 401 auth enforcement.
