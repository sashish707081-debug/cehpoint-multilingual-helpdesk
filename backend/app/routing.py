"""Queue routing engine, SLA calculation, and ticket number generation."""

from datetime import datetime, timedelta, timezone
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.classifier import CRITICAL_SECURITY_KEYWORDS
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
    """Select the target Queue and explain the matched rule.

    Priority order:
    1. Active keyword rules ordered by priority (security rules bypass min_confidence).
    2. Deterministic critical security safeguard (ransomware / hacked / active breach).
    3. Active category rules ordered by priority (routing to triage if below rule.min_confidence).
    4. Global triage rule floor (if min_confidence > 0 on a catch-all triage rule).
    5. Default low-confidence fallback (< 0.50) to triage.
    6. Category default mapping fallback.
    """
    text = f"{subject} {body}".lower()
    queues_by_name = {q.name: q for q in db.scalars(select(Queue)).all()}
    queues_by_id = {q.id: q for q in queues_by_name.values()}

    if not queues_by_name:
        raise RuntimeError("No queues exist in the database. Run backend/seed.py first.")

    rules = db.scalars(
        select(RoutingRule)
        .where(RoutingRule.is_active.is_(True))
        .order_by(RoutingRule.priority.asc(), RoutingRule.id.asc())
    ).all()

    security_queue = queues_by_name.get("security")
    triage_queue = queues_by_name.get("triage")

    # 1. Active keyword rules (security escalations fire even on low confidence).
    for rule in rules:
        if rule.keyword and rule.keyword.lower() in text:
            if rule.category is not None and rule.category != category:
                continue
            target = queues_by_id.get(rule.target_queue_id)
            if not target:
                continue
            is_security_rule = security_queue is not None and target.id == security_queue.id
            if is_security_rule or confidence >= rule.min_confidence:
                return target, f"keyword rule '{rule.name}'"
            if triage_queue is not None:
                return (
                    triage_queue,
                    (
                        f"confidence {confidence:.2f} below keyword rule '{rule.name}' "
                        f"threshold {rule.min_confidence:.2f}; routed to triage"
                    ),
                )

    # 2. Hard safeguard for critical security incidents even if rules were edited/deleted.
    if security_queue is not None and (
        any(kw in text for kw in CRITICAL_SECURITY_KEYWORDS)
        or (category == "security incident" and urgency == "urgent")
    ):
        return security_queue, "urgent security escalation safeguard"

    # 3. Active category rules (checking min_confidence -> triage when below threshold).
    for rule in rules:
        if not rule.keyword and rule.category and rule.category == category:
            target = queues_by_id.get(rule.target_queue_id)
            if not target:
                continue
            if confidence >= rule.min_confidence:
                return target, f"category rule '{rule.name}'"
            if triage_queue is not None:
                return (
                    triage_queue,
                    (
                        f"confidence {confidence:.2f} below rule '{rule.name}' "
                        f"min_confidence {rule.min_confidence:.2f}; routed to triage"
                    ),
                )

    # 4. Global triage rule floor (if admin sets min_confidence > 0 on a catch-all triage rule).
    if triage_queue is not None:
        for rule in rules:
            if (
                not rule.keyword
                and not rule.category
                and rule.target_queue_id == triage_queue.id
                and rule.min_confidence > 0
                and confidence < rule.min_confidence
            ):
                return (
                    triage_queue,
                    (
                        f"confidence {confidence:.2f} below triage threshold "
                        f"{rule.min_confidence:.2f} ('{rule.name}')"
                    ),
                )

    # 5. Default low-confidence fallback to triage.
    if confidence < 0.5 and triage_queue is not None:
        return (
            triage_queue,
            f"low-confidence fallback ({confidence:.2f} < 0.50); routed to triage",
        )

    # 6. Direct mapping fallback by category.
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

    return next(iter(queues_by_name.values())), "first available queue"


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
