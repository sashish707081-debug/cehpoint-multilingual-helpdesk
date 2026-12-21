# Changelog

All notable changes to Cehpoint Multilingual Helpdesk will be documented in this file.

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
