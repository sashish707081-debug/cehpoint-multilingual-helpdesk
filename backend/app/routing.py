"""Queue routing engine, SLA calculation, and ticket number generation."""

from datetime import datetime, timedelta, timezone
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import Queue, RoutingRule, Ticket

TICKET_NUMBER_RE = re.compile(r"^TKT-(\d{4})-(\d+)$")


def generate_ticket_number(db: Session, year: int | None = None) -> str:
    """Generate the next sequential ticket number like TKT-2026-0001."""
    target_year = year or datetime.now(timezone.utc).year
    prefix = f"TKT-{target_year}-"
    existing = db.scalars(
        select(Ticket.ticket_number).where(Ticket.ticket_number.like(f"{prefix}%"))
    ).all()
    max_seq = 0
    for tn in existing:
        match = TICKET_NUMBER_RE.match(tn)
        if match and int(match.group(1)) == target_year:
            seq = int(match.group(2))
            if seq > max_seq:
                max_seq = seq
    return f"{prefix}{max_seq + 1:04d}"


def route_ticket(
    db: Session,
    *,
    subject: str,
    body: str,
    category: str,
    confidence: float,
    urgency: str,
) -> tuple[Queue, str]:
    """Select the target Queue and explain the matched rule."""
    text = f"{subject} {body}".lower()
    queues_by_name = {
        q.name: q for q in db.scalars(select(Queue)).all()
    }
    queues_by_id = {q.id: q for q in queues_by_name.values()}

    rules = db.scalars(
        select(RoutingRule)
        .where(RoutingRule.is_active.is_(True))
        .order_by(RoutingRule.priority.asc(), RoutingRule.id.asc())
    ).all()

    # Pass 1: evaluate keyword rules first (highest-priority security/escalation matches)
    for rule in rules:
        if rule.keyword and rule.keyword.lower() in text:
            if confidence >= rule.min_confidence or rule.target_queue_id == queues_by_name.get("security", Queue(id=-1)).id:
                if rule.category is None or rule.category == category:
                    queue = queues_by_id.get(rule.target_queue_id)
                    if queue:
                        return queue, f"keyword rule '{rule.name}'"

    # Pass 2: evaluate category-level rules respecting min_confidence
    for rule in rules:
        if not rule.keyword and rule.category and rule.category == category:
            if confidence >= rule.min_confidence:
                queue = queues_by_id.get(rule.target_queue_id)
                if queue:
                    return queue, f"category rule '{rule.name}'"

    # Security urgent safeguard even if custom rules are minimal
    if category == "security incident" and urgency == "urgent" and "security" in queues_by_name:
        return queues_by_name["security"], "urgent security safeguard"

    # Low-confidence fallback goes to triage queue
    if confidence < 0.5 and "triage" in queues_by_name:
        return queues_by_name["triage"], "low-confidence triage fallback"

    # Direct mapping fallback by category
    category_to_queue = {
        "billing": "billing",
        "technical": "technical",
        "security incident": "security",
        "account": "account",
        "other": "other",
    }
    mapped_name = category_to_queue.get(category, "triage")
    if mapped_name in queues_by_name:
        return queues_by_name[mapped_name], f"default '{mapped_name}' mapping"

    # Absolute fallback
    fallback = next(iter(queues_by_name.values()), None)
    if fallback is None:
        raise RuntimeError("No queues exist in the database. Run backend/seed.py first.")
    return fallback, "first available queue"


def compute_sla_due_at(queue: Queue, created_at: datetime, urgency: str) -> datetime:
    """Compute SLA deadline, tightening SLA windows for urgent tickets."""
    minutes = queue.sla_minutes
    if urgency == "urgent":
        minutes = min(minutes, 30)
    elif urgency == "high":
        minutes = min(minutes, max(30, queue.sla_minutes // 2))
    base_time = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
    return base_time + timedelta(minutes=minutes)


def ensure_default_queues(db: Session) -> dict[str, Queue]:
    """Ensure the 6 canonical queues exist and return them keyed by name."""
    defaults = [
        ("billing", 240),
        ("technical", 120),
        ("security", 30),
        ("account", 180),
        ("triage", 60),
        ("other", 480),
    ]
    existing = {q.name: q for q in db.scalars(select(Queue)).all()}
    for name, sla_minutes in defaults:
        if name not in existing:
            queue = Queue(name=name, sla_minutes=sla_minutes)
            db.add(queue)
            db.flush()
            existing[name] = queue
    return existing


def get_next_sequence(db: Session, year: int) -> int:
    """Helper returning integer next sequence number for bulk imports."""
    prefix = f"TKT-{year}-"
    existing = db.scalars(
        select(Ticket.ticket_number).where(Ticket.ticket_number.like(f"{prefix}%"))
    ).all()
    max_seq = 0
    for tn in existing:
        match = TICKET_NUMBER_RE.match(tn)
        if match and int(match.group(1)) == year:
            seq = int(match.group(2))
            if seq > max_seq:
                max_seq = seq
    return max_seq + 1
