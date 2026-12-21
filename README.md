# Cehpoint Multilingual Helpdesk

A clean, installable full-stack support helpdesk built for **English**, **Hindi (Devanagari)**, **Hinglish (romanised)**, **Bangla (Bengali script)**, and **Banglish (romanised)** tickets.

Day 1 delivers the core data model, deterministic 600-ticket multilingual dataset, idempotent seed pipeline, thin-slice FastAPI backend with script/language auto-detection and queue routing, React + Vite + Tailwind CSS + TanStack Query frontend, Docker Compose packaging, and automated pytest coverage.

---

## Project Structure

```text
cehpoint-helpdesk/
├── backend/
│   ├── app/
│   │   ├── classifier.py     # Script/language detection + category/urgency scorer
│   │   ├── config.py         # Pydantic v2 settings from env / .env
│   │   ├── database.py       # SQLAlchemy 2.0 engine (SQLite default, Postgres-ready)
│   │   ├── main.py           # FastAPI endpoints, CORS, slowapi rate limiting
│   │   ├── models.py         # User, Queue, RoutingRule, Ticket, Message, Correction
│   │   ├── routing.py        # Rule-based queue router, SLA calc, ticket numbering
│   │   ├── schemas.py        # Pydantic v2 request/response schemas
│   │   └── security.py       # passlib password hashing & python-jose JWT helpers
│   ├── Dockerfile
│   ├── requirements.txt
│   └── seed.py               # Generates data/tickets_600.json & seeds DB idempotently
├── data/
│   └── tickets_600.json      # 600 balanced synthetic multilingual tickets
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ImportModal.tsx
│   │   │   ├── PublicSubmitView.tsx
│   │   │   ├── QueueInboxView.tsx
│   │   │   └── TicketDrawer.tsx
│   │   ├── lib/format.ts
│   │   ├── api.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.ts
├── tests/
│   └── test_day1.py          # Pytest suite for API, routing, import & seed integrity
├── .env.example
├── CHANGELOG.md
├── docker-compose.yml
└── README.md
```

---

## Quick Start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- **Frontend UI:** http://localhost:3000
- **Backend API & Docs:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

The backend container automatically runs `python -m backend.seed` idempotently before starting Uvicorn, so the 6 queues, routing rules, sample accounts, and 600 tickets are ready on first boot without duplicating records on restarts.

---

## Local Development Setup

### 1. Backend

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r backend/requirements.txt
cp .env.example .env

# Generate data/tickets_600.json and seed SQLite idempotently
python -m backend.seed

# Start FastAPI server
uvicorn backend.app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 — Vite automatically proxies `/api` and `/health` to `http://127.0.0.1:8000`.

### 3. Run Tests

```bash
pytest -v
```

---

## Sample Seeded Accounts

All passwords are stored using `passlib` (`pbkdf2_sha256`).

| Email | Password | Role | Name |
| --- | --- | --- | --- |
| `admin@cehpoint.in` | `CehpointAdmin#2026` | `admin` | Rohan Mukherjee |
| `agent.en@cehpoint.in` | `AgentPass#2026` | `agent` | Priya Nair |
| `agent.hi@cehpoint.in` | `AgentPass#2026` | `agent` | Ankit Verma |
| `agent.bn@cehpoint.in` | `AgentPass#2026` | `agent` | Subhankar Sen |

Test login via `POST /api/auth/login` with JSON `{ "email": "...", "password": "..." }`.

---

## Default Queues & SLAs

| Queue | SLA Target | Purpose |
| --- | --- | --- |
| `security` | 30 min | Ransomware, hacked accounts, phishing, data breaches |
| `triage` | 60 min | Low-confidence or ambiguous tickets pending manual review |
| `technical` | 120 min | API errors, outages, uploads, crashes, integrations |
| `account` | 180 min | Login, OTP/MFA, password resets, lockouts, KYC |
| `billing` | 240 min | Invoices, double charges, refunds, GST, subscriptions |
| `other` | 480 min | Demos, partnerships, feedback, docs, general inquiries |

Urgent tickets tighten `sla_due_at` to at most 30 minutes from creation regardless of queue default.

---

## Day 1 API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service status, database ping, and live ticket count |
| `POST` | `/api/tickets/public` | Rate-limited public intake (`slowapi`); auto-detects script/language, generates `TKT-YYYY-XXXX`, routes to queue |
| `POST` | `/api/tickets/import` | Email-style JSON import (single object, array, or `{"tickets": [...]}`), idempotent by `ticket_number` |
| `GET` | `/api/tickets` | Query tickets with `queue`, `language`, `status`, `urgency`, `category`, and `q` filters |
| `GET` | `/api/tickets/{ticket_ref}` | Ticket detail and message thread by numeric ID or `ticket_number` |
| `GET` | `/api/queues` | Queues with SLA minutes, total ticket count, and urgent count |
| `POST` | `/api/auth/login` | Authenticate seeded admin/agent and receive JWT bearer token |
| `GET` | `/api/auth/me` | Inspect currently authenticated user |

---

## 600-Ticket Dataset Breakdown (`data/tickets_600.json`)

- **Total:** 600 labelled tickets (deterministic seed `42`)
- **By Language (120 each):** `english`, `hindi` (Devanagari), `hinglish` (romanised), `bangla` (Bengali script), `banglish` (romanised)
- **By Category (120 each):** `billing`, `technical`, `security incident`, `account`, `other`
- **By Urgency (150 each):** `low`, `medium`, `high`, `urgent`
- **Exact grid:** 6 tickets per `(language, category, urgency)` cell
- **Urgent Security Coverage:** Every language includes explicit **ransomware** (2) and **hacked-account** (2) plus phishing/data-breach (2) tickets marked `urgent`, `security incident`, and routed to `security`.

---

## PostgreSQL Compatibility

To switch from SQLite to PostgreSQL without code changes, set:

```bash
DATABASE_URL=postgresql+psycopg://user:password@host:5432/helpdesk
```
