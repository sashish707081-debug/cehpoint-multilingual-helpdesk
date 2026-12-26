# Changelog

All notable changes to Cehpoint Multilingual Helpdesk will be documented in this file.

## [0.4.0] - 2026-12-26 (Day 4: Deployment Config, Production Polish & Docs)

### Added
- Root `Dockerfile` (Python 3.12-slim) and `render.yaml` Blueprint for deploying both the FastAPI backend and React static frontend on Render.
- Pinned core Python dependencies in `backend/requirements.txt`.
- Support for `JWT_SECRET` (alias for `JWT_SECRET_KEY`) in `backend/app/config.py` and `VITE_API_URL` in `frontend/src/api.ts`.
- Comprehensive `README.md` with architecture, local Windows/Linux setup, demo credentials, Render deployment guide, and test suite summary.

### Fixed
- `ReportsView.tsx`: empty queues with 0 tickets now display `0 tickets · —` with an empty bar instead of a full green `100.0%` SLA bar.
- Updated `.env.example` and `.gitignore` for production hygiene.

## [0.3.0] - 2026-12-25 (Day 3: Agent Workspace, SLA Timers, AI Drafts & Reports)

### Added
- Live SLA deadline metrics (`sla_due_at`, `sla_remaining_seconds`, `sla_breached`) on ticket list and detail responses.
- Agent lifecycle endpoints (`GET /api/agents`, `POST /api/tickets/{ticket_ref}/assign`, `POST /api/tickets/{ticket_ref}/reply`, `PATCH /api/tickets/{ticket_ref}/status`) with `first_responded_at` and `resolved_at` tracking.
- Multilingual AI reply draft service (`backend/app/ai_draft.py` + `POST /api/tickets/{ticket_ref}/draft-reply`) supporting English, Hindi (Devanagari), Hinglish, Bangla (Bengali), and Banglish with deterministic offline templates and optional Gemini API integration.
- Analytics endpoint (`GET /api/reports/summary`) and `ReportsView.tsx` dashboard.
- Upgraded `TicketDrawer.tsx` into a full Agent Workspace with live SLA badges, assignee/status controls, Public Reply vs. Internal Note composer, and Draft AI Reply button.
- Day 3 pytest suite (`tests/test_day3.py`) covering SLA flags, agent actions, all 5 multilingual AI draft languages/scripts, reporting metrics, and auth enforcement.

## [0.2.0] - 2026-12-21 (Day 2: Classification, Routing Rules, Triage & Agent Corrections)

### Added
- Offline classifier evaluation CLI (`backend/evaluate.py`) outputting `data/evaluation_report.json` and `docs/evaluation.md` with per-language language, script, category, urgency accuracy, and critical security recall.
- Admin-only Routing Rules CRUD endpoints (`GET/POST/PATCH/DELETE /api/rules`) plus `POST /api/rules/test` live routing simulator protected by admin JWT role.
- Agent/Admin ticket reroute endpoint (`POST /api/tickets/{ticket_ref}/reroute`) updating queue/category/urgency, recording `Correction` audit rows, and appending system audit messages to the ticket thread.
- Frontend `AuthContext`, `LoginModal` with role indicator (`admin` / `agent`) and logout control, `RoutingRulesView` admin page (create/edit/toggle/reorder priority/test threshold), and reroute form + audit history panel inside `TicketDrawer`.
- Day 2 pytest suite (`tests/test_day2.py`) covering >=95% offline language detection across all 600 tickets, mixed-script regression (`TKT-2026-0601`), security escalation, low-confidence triage, RBAC rule CRUD, and reroute audit logging.

### Fixed
- Mixed-script detection in `backend/app/classifier.py`: prioritizes non-Latin Indic script characters in the body when the subject is English (e.g. English subject + Bangla body -> `bangla` / `bengali`).
- Excluded ambiguous English stopwords (`the`, `main`, `par`, `be`, `mat`, `bar`) from triggering romanised Hinglish/Banglish false positives.
- Expanded romanised Hinglish and Banglish lexicons to bring offline language detection across all 5 languages above 95%.
- Enforced `min_confidence` triage routing in `backend/app/routing.py` for non-security rules while preserving deterministic urgent security escalation.

## [0.1.0] - 2026-12-21 (Day 1: Data & Thin Slice)

### Added
- Project scaffold with `backend/`, `frontend/`, `data/`, `tests/`, Docker Compose, `.env.example`, and documentation.
- SQLAlchemy 2.0 Postgres-compatible models: `User`, `Queue`, `RoutingRule`, `Ticket`, `Message`, and `Correction`.
- Password hashing (`passlib` PBKDF2-SHA256) and JWT utilities (`python-jose`) with `/api/auth/login` and `/api/auth/me`.
- Deterministic 600-ticket dataset generator (`backend/seed.py` -> `data/tickets_600.json`) balanced across 5 languages (120 each), 5 categories (120 each), and 4 urgencies (150 each), including urgent ransomware and hacked-account tickets routed to `security` in every language.
- Idempotent seeding for default queues, multilingual routing rules, sample admin/agent users, and tickets/messages.
- FastAPI Day 1 endpoints: `GET /health`, `POST /api/tickets/public` (rate-limited with `slowapi`), `POST /api/tickets/import`, `GET /api/tickets`, `GET /api/tickets/{ticket_ref}`, and `GET /api/queues`.
- React + TypeScript + Vite + Tailwind CSS + TanStack Query UI with Public Ticket Submission form, Queue Inbox (grouped/filterable by queue and language), slide-over Ticket Detail drawer, and JSON import modal.
- Pytest suite (`tests/test_day1.py`) covering health checks, multilingual public intake, rate limiting, JSON import deduplication, filtering, and 600-ticket seed integrity.
