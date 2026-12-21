from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional, Union

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, joinedload

from backend.app.classifier import classify_ticket
from backend.app.config import settings
from backend.app.database import Base, engine, get_db
from backend.app.models import Correction, Message, Queue, RoutingRule, Ticket, User
from backend.app.routing import (
    compute_sla_due_at,
    ensure_default_queues,
    get_next_sequence,
    route_ticket,
)
from backend.app.schemas import (
    CorrectionOut,
    EmailImportItem,
    HealthResponse,
    ImportEnvelope,
    ImportTicketsResponse,
    LoginRequest,
    PublicTicketCreate,
    PublicTicketResponse,
    QueueOut,
    QueueSummary,
    RoutingRuleCreate,
    RoutingRuleOut,
    RoutingRuleUpdate,
    RoutingTestRequest,
    RoutingTestResponse,
    TicketDetailOut,
    TicketListResponse,
    TicketOut,
    TicketRerouteRequest,
    TokenResponse,
    UserOut,
)
from backend.app.security import (
    create_access_token,
    decode_access_token,
    verify_password,
)

QUEUE_DISPLAY_ORDER = ["security", "triage", "technical", "billing", "account", "other"]

limiter = Limiter(key_func=get_remote_address)
bearer_scheme = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Multilingual customer support helpdesk for English, Hindi (Devanagari), "
        "Hinglish (romanised), Bangla (Bengali script), and Banglish (romanised)."
    ),
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_ticket(ticket: Ticket, messages: Optional[list[Message]] = None) -> TicketOut:
    msgs = messages if messages is not None else ticket.messages
    customer_msg = next((m for m in msgs if m.sender_type == "customer"), None)
    raw_preview = customer_msg.body if customer_msg else (msgs[0].body if msgs else "")
    preview = raw_preview[:160] + ("..." if len(raw_preview) > 160 else "")
    return TicketOut(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        customer_name=ticket.customer_name,
        customer_email=ticket.customer_email,
        subject=ticket.subject,
        language=ticket.language,
        script=ticket.script,
        category=ticket.category,
        urgency=ticket.urgency,
        confidence=ticket.confidence,
        status=ticket.status,
        queue_id=ticket.queue_id,
        queue=QueueSummary(
            id=ticket.queue.id,
            name=ticket.queue.name,
            sla_minutes=ticket.queue.sla_minutes,
        ),
        sla_due_at=ticket.sla_due_at,
        created_at=ticket.created_at,
        message_count=len(msgs),
        preview=preview,
    )


def _get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
        )
    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
        )
    user = db.scalar(select(User).where(User.email == payload["sub"]))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
        )
    return user


def _require_admin(current_user: User = Depends(_get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return current_user


def _require_agent_or_admin(current_user: User = Depends(_get_current_user)) -> User:
    if current_user.role not in {"admin", "agent"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agent or admin privileges required.",
        )
    return current_user


def _serialize_corrections(
    db: Session,
    corrections: list[Correction],
) -> list[CorrectionOut]:
    if not corrections:
        return []
    queues_by_id = {q.id: q.name for q in db.scalars(select(Queue)).all()}
    result: list[CorrectionOut] = []
    for corr in sorted(corrections, key=lambda c: (c.created_at, c.id)):
        result.append(
            CorrectionOut(
                id=corr.id,
                ticket_id=corr.ticket_id,
                agent_id=corr.agent_id,
                agent_name=corr.agent.full_name,
                agent_email=corr.agent.email,
                old_queue_id=corr.old_queue_id,
                old_queue_name=queues_by_id.get(corr.old_queue_id) if corr.old_queue_id else None,
                new_queue_id=corr.new_queue_id,
                new_queue_name=queues_by_id.get(corr.new_queue_id) if corr.new_queue_id else None,
                old_category=corr.old_category,
                new_category=corr.new_category,
                reason=corr.reason,
                created_at=corr.created_at,
            )
        )
    return result


def _serialize_rule(rule: RoutingRule) -> RoutingRuleOut:
    return RoutingRuleOut(
        id=rule.id,
        name=rule.name,
        category=rule.category,
        keyword=rule.keyword,
        min_confidence=rule.min_confidence,
        target_queue_id=rule.target_queue_id,
        target_queue=QueueSummary(
            id=rule.target_queue.id,
            name=rule.target_queue.name,
            sla_minutes=rule.target_queue.sla_minutes,
        ),
        priority=rule.priority,
        is_active=rule.is_active,
    )


def _resolve_target_queue(
    db: Session,
    target_queue_id: Optional[int],
    target_queue_name: Optional[str],
) -> Queue:
    if target_queue_id is not None:
        q = db.get(Queue, target_queue_id)
        if q is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Queue id {target_queue_id} not found.",
            )
        return q
    if target_queue_name:
        q = db.scalar(select(Queue).where(Queue.name == target_queue_name.lower()))
        if q is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Queue '{target_queue_name}' not found.",
            )
        return q
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Provide target_queue_id or target_queue.",
    )


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API and database connectivity."""
    db.execute(text("SELECT 1"))
    ticket_count = db.scalar(select(func.count(Ticket.id))) or 0
    return HealthResponse(
        status="ok",
        service="cehpoint-multilingual-helpdesk",
        version=settings.app_version,
        database="ok",
        ticket_count=ticket_count,
    )


@app.post("/api/auth/login", response_model=TokenResponse, tags=["auth"])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an agent or admin and return a signed JWT access token."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )
    token = create_access_token(subject=user.email, role=user.role)
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
    )


@app.get("/api/auth/me", response_model=UserOut, tags=["auth"])
def get_me(current_user: User = Depends(_get_current_user)) -> UserOut:
    """Return the authenticated user profile."""
    return UserOut.model_validate(current_user)


@app.get("/api/queues", response_model=list[QueueOut], tags=["queues"])
def list_queues(db: Session = Depends(get_db)) -> list[QueueOut]:
    """List support queues with SLA targets and live ticket counts."""
    ensure_default_queues(db)
    db.commit()

    queues = db.scalars(select(Queue)).all()
    counts_rows = db.execute(
        select(Ticket.queue_id, func.count(Ticket.id))
        .group_by(Ticket.queue_id)
    ).all()
    urgent_rows = db.execute(
        select(Ticket.queue_id, func.count(Ticket.id))
        .where(Ticket.urgency == "urgent")
        .group_by(Ticket.queue_id)
    ).all()
    counts_map = {qid: cnt for qid, cnt in counts_rows}
    urgent_map = {qid: cnt for qid, cnt in urgent_rows}

    order_index = {name: idx for idx, name in enumerate(QUEUE_DISPLAY_ORDER)}
    sorted_queues = sorted(queues, key=lambda q: order_index.get(q.name, 99))

    return [
        QueueOut(
            id=q.id,
            name=q.name,
            sla_minutes=q.sla_minutes,
            ticket_count=counts_map.get(q.id, 0),
            urgent_count=urgent_map.get(q.id, 0),
        )
        for q in sorted_queues
    ]


@app.get("/api/tickets", response_model=TicketListResponse, tags=["tickets"])
def list_tickets(
    queue: Optional[str] = Query(default=None, description="Queue name or numeric ID"),
    language: Optional[str] = Query(default=None, description="Filter by language"),
    status_filter: Optional[str] = Query(default=None, alias="status", description="Filter by status"),
    urgency: Optional[str] = Query(default=None, description="Filter by urgency"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    q: Optional[str] = Query(default=None, description="Search ticket number, subject, customer"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> TicketListResponse:
    """Query tickets with queue, language, status, urgency, category, and search filters."""
    stmt = select(Ticket).options(joinedload(Ticket.queue), joinedload(Ticket.messages))
    count_stmt = select(func.count(Ticket.id))

    if queue and queue.lower() != "all":
        if queue.isdigit():
            q_cond = Ticket.queue_id == int(queue)
        else:
            q_row = db.scalar(select(Queue).where(Queue.name == queue.lower()))
            if q_row is None:
                return TicketListResponse(
                    items=[],
                    total=0,
                    counts_by_queue={},
                    counts_by_language={},
                )
            q_cond = Ticket.queue_id == q_row.id
        stmt = stmt.where(q_cond)
        count_stmt = count_stmt.where(q_cond)

    if language and language.lower() != "all":
        l_cond = Ticket.language == language.lower()
        stmt = stmt.where(l_cond)
        count_stmt = count_stmt.where(l_cond)

    if status_filter and status_filter.lower() != "all":
        s_cond = Ticket.status == status_filter.lower()
        stmt = stmt.where(s_cond)
        count_stmt = count_stmt.where(s_cond)

    if urgency and urgency.lower() != "all":
        u_cond = Ticket.urgency == urgency.lower()
        stmt = stmt.where(u_cond)
        count_stmt = count_stmt.where(u_cond)

    if category and category.lower() != "all":
        c_cond = Ticket.category == category.lower()
        stmt = stmt.where(c_cond)
        count_stmt = count_stmt.where(c_cond)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        search_cond = or_(
            Ticket.ticket_number.ilike(pattern),
            Ticket.subject.ilike(pattern),
            Ticket.customer_name.ilike(pattern),
            Ticket.customer_email.ilike(pattern),
        )
        stmt = stmt.where(search_cond)
        count_stmt = count_stmt.where(search_cond)

    total = db.scalar(count_stmt) or 0
    tickets = (
        db.scalars(
            stmt.order_by(Ticket.created_at.desc(), Ticket.id.desc())
            .offset(offset)
            .limit(limit)
        )
        .unique()
        .all()
    )

    queue_counts_rows = db.execute(
        select(Queue.name, func.count(Ticket.id))
        .outerjoin(Ticket, Ticket.queue_id == Queue.id)
        .group_by(Queue.name)
    ).all()
    lang_counts_rows = db.execute(
        select(Ticket.language, func.count(Ticket.id)).group_by(Ticket.language)
    ).all()

    return TicketListResponse(
        items=[_serialize_ticket(t) for t in tickets],
        total=total,
        counts_by_queue={name: cnt for name, cnt in queue_counts_rows},
        counts_by_language={lang: cnt for lang, cnt in lang_counts_rows},
    )


@app.get("/api/tickets/{ticket_ref}", response_model=TicketDetailOut, tags=["tickets"])
def get_ticket_detail(ticket_ref: str, db: Session = Depends(get_db)) -> TicketDetailOut:
    """Fetch a single ticket with its message thread and reroute audit history."""
    stmt = select(Ticket).options(
        joinedload(Ticket.queue),
        joinedload(Ticket.messages),
        joinedload(Ticket.corrections).joinedload(Correction.agent),
    )
    if ticket_ref.isdigit():
        stmt = stmt.where(Ticket.id == int(ticket_ref))
    else:
        stmt = stmt.where(Ticket.ticket_number == ticket_ref.upper())

    ticket = db.scalars(stmt).unique().first()
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_ref}' not found.",
        )

    base = _serialize_ticket(ticket)
    return TicketDetailOut(
        **base.model_dump(),
        messages=sorted(ticket.messages, key=lambda m: (m.created_at, m.id)),
        corrections=_serialize_corrections(db, ticket.corrections),
    )


@app.post(
    "/api/tickets/{ticket_ref}/reroute",
    response_model=TicketDetailOut,
    tags=["tickets"],
)
def reroute_ticket(
    ticket_ref: str,
    payload: TicketRerouteRequest,
    current_user: User = Depends(_require_agent_or_admin),
    db: Session = Depends(get_db),
) -> TicketDetailOut:
    """Allow an authenticated agent or admin to reroute a ticket with full audit logging."""
    stmt = select(Ticket).options(
        joinedload(Ticket.queue),
        joinedload(Ticket.messages),
        joinedload(Ticket.corrections).joinedload(Correction.agent),
    )
    if ticket_ref.isdigit():
        stmt = stmt.where(Ticket.id == int(ticket_ref))
    else:
        stmt = stmt.where(Ticket.ticket_number == ticket_ref.upper())

    ticket = db.scalars(stmt).unique().first()
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_ref}' not found.",
        )

    old_queue = ticket.queue
    old_category = ticket.category
    old_urgency = ticket.urgency

    new_queue = old_queue
    if payload.new_queue and payload.new_queue != old_queue.name:
        target = db.scalar(select(Queue).where(Queue.name == payload.new_queue))
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Queue '{payload.new_queue}' not found.",
            )
        new_queue = target

    new_category = payload.new_category or old_category
    new_urgency = payload.new_urgency or old_urgency

    if (
        new_queue.id == old_queue.id
        and new_category == old_category
        and new_urgency == old_urgency
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No changes requested: specify a different queue, category, or urgency.",
        )

    now = datetime.now(timezone.utc)
    reason = payload.reason.strip()

    ticket.queue_id = new_queue.id
    ticket.category = new_category
    ticket.urgency = new_urgency
    ticket.sla_due_at = compute_sla_due_at(new_queue, ticket.created_at, new_urgency)

    correction = Correction(
        ticket_id=ticket.id,
        agent_id=current_user.id,
        old_queue_id=old_queue.id,
        new_queue_id=new_queue.id,
        old_category=old_category,
        new_category=new_category,
        reason=reason,
        created_at=now,
    )
    db.add(correction)

    changes: list[str] = []
    if new_queue.id != old_queue.id:
        changes.append(f"queue '{old_queue.name}' -> '{new_queue.name}'")
    if new_category != old_category:
        changes.append(f"category '{old_category}' -> '{new_category}'")
    if new_urgency != old_urgency:
        changes.append(f"urgency '{old_urgency}' -> '{new_urgency}'")

    audit_msg = Message(
        ticket_id=ticket.id,
        sender_type="system",
        is_internal_note=True,
        body=(
            f"Rerouted by {current_user.full_name} ({current_user.role}): "
            f"{', '.join(changes)}. Reason: {reason}"
        ),
        drafted_by_ai=False,
        created_at=now,
    )
    db.add(audit_msg)
    db.commit()

    refreshed = db.scalars(
        select(Ticket)
        .options(
            joinedload(Ticket.queue),
            joinedload(Ticket.messages),
            joinedload(Ticket.corrections).joinedload(Correction.agent),
        )
        .where(Ticket.id == ticket.id)
    ).unique().one()

    base = _serialize_ticket(refreshed)
    return TicketDetailOut(
        **base.model_dump(),
        messages=sorted(refreshed.messages, key=lambda m: (m.created_at, m.id)),
        corrections=_serialize_corrections(db, refreshed.corrections),
    )


@app.get("/api/rules", response_model=list[RoutingRuleOut], tags=["rules"])
def list_routing_rules(
    _admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> list[RoutingRuleOut]:
    """List all routing rules ordered by priority (admin only)."""
    ensure_default_queues(db)
    rules = (
        db.scalars(
            select(RoutingRule)
            .options(joinedload(RoutingRule.target_queue))
            .order_by(RoutingRule.priority.asc(), RoutingRule.id.asc())
        )
        .unique()
        .all()
    )
    return [_serialize_rule(r) for r in rules]


@app.post(
    "/api/rules",
    response_model=RoutingRuleOut,
    status_code=status.HTTP_201_CREATED,
    tags=["rules"],
)
def create_routing_rule(
    payload: RoutingRuleCreate,
    _admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> RoutingRuleOut:
    """Create a new editable routing rule (admin only)."""
    ensure_default_queues(db)
    existing = db.scalar(select(RoutingRule).where(RoutingRule.name == payload.name.strip()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Routing rule '{payload.name}' already exists.",
        )

    target_queue = _resolve_target_queue(db, payload.target_queue_id, payload.target_queue)
    rule = RoutingRule(
        name=payload.name.strip(),
        category=payload.category,
        keyword=payload.keyword.strip() if payload.keyword and payload.keyword.strip() else None,
        min_confidence=payload.min_confidence,
        target_queue_id=target_queue.id,
        priority=payload.priority,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.commit()
    loaded = db.scalars(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .where(RoutingRule.id == rule.id)
    ).one()
    return _serialize_rule(loaded)


@app.patch("/api/rules/{rule_id}", response_model=RoutingRuleOut, tags=["rules"])
def update_routing_rule(
    rule_id: int,
    payload: RoutingRuleUpdate,
    _admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> RoutingRuleOut:
    """Update a routing rule's keyword, category, threshold, priority, or status (admin only)."""
    rule = db.get(RoutingRule, rule_id)
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Routing rule {rule_id} not found.",
        )

    if payload.name is not None:
        new_name = payload.name.strip()
        dup = db.scalar(
            select(RoutingRule).where(RoutingRule.name == new_name, RoutingRule.id != rule_id)
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Routing rule '{new_name}' already exists.",
            )
        rule.name = new_name

    if payload.clear_category:
        rule.category = None
    elif payload.category is not None:
        rule.category = payload.category

    if payload.clear_keyword:
        rule.keyword = None
    elif payload.keyword is not None:
        rule.keyword = payload.keyword.strip() or None

    if payload.min_confidence is not None:
        rule.min_confidence = payload.min_confidence

    if payload.target_queue_id is not None or payload.target_queue is not None:
        target_queue = _resolve_target_queue(db, payload.target_queue_id, payload.target_queue)
        rule.target_queue_id = target_queue.id

    if payload.priority is not None:
        rule.priority = payload.priority

    if payload.is_active is not None:
        rule.is_active = payload.is_active

    db.commit()
    loaded = db.scalars(
        select(RoutingRule)
        .options(joinedload(RoutingRule.target_queue))
        .where(RoutingRule.id == rule.id)
    ).one()
    return _serialize_rule(loaded)


@app.delete("/api/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["rules"])
def delete_routing_rule(
    rule_id: int,
    _admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Delete a routing rule (admin only)."""
    rule = db.get(RoutingRule, rule_id)
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Routing rule {rule_id} not found.",
        )
    db.delete(rule)
    db.commit()


@app.post("/api/rules/test", response_model=RoutingTestResponse, tags=["rules"])
def test_routing_rules(
    payload: RoutingTestRequest,
    _admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> RoutingTestResponse:
    """Simulate classification and active rule routing without persisting a ticket (admin only)."""
    ensure_default_queues(db)
    classified = classify_ticket(subject=payload.subject, body=payload.body)
    effective_conf = (
        payload.confidence_override
        if payload.confidence_override is not None
        else classified.confidence
    )
    target_queue, routing_reason = route_ticket(
        db,
        subject=payload.subject,
        body=payload.body,
        category=classified.category,
        confidence=effective_conf,
        urgency=classified.urgency,
    )
    return RoutingTestResponse(
        language=classified.language,
        script=classified.script,
        category=classified.category,
        urgency=classified.urgency,
        confidence=effective_conf,
        target_queue=target_queue.name,
        routing_reason=routing_reason,
        matched_keywords=classified.matched_keywords,
    )


@app.post(
    "/api/tickets/public",
    response_model=PublicTicketResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["tickets"],
)
@limiter.limit(settings.public_rate_limit)
def create_public_ticket(
    request: Request,  # required by slowapi
    payload: PublicTicketCreate,
    db: Session = Depends(get_db),
) -> PublicTicketResponse:
    """Rate-limited public intake: detects script/language, routes to queue, returns ticket number."""
    del request
    ensure_default_queues(db)

    result = classify_ticket(
        subject=payload.subject,
        body=payload.body,
        language_hint=payload.language,
        category_hint=payload.category,
        urgency_hint=payload.urgency,
    )
    target_queue, routing_reason = route_ticket(
        db,
        subject=payload.subject,
        body=payload.body,
        category=result.category,
        confidence=result.confidence,
        urgency=result.urgency,
    )

    now = datetime.now(timezone.utc)
    year = now.year
    next_seq = get_next_sequence(db, year)
    ticket_number = f"TKT-{year}-{next_seq:04d}"
    sla_due_at = compute_sla_due_at(target_queue, now, result.urgency)

    ticket = Ticket(
        ticket_number=ticket_number,
        customer_name=payload.customer_name.strip(),
        customer_email=payload.customer_email.lower(),
        subject=payload.subject.strip(),
        language=result.language,
        script=result.script,
        category=result.category,
        urgency=result.urgency,
        confidence=result.confidence,
        status="open",
        queue_id=target_queue.id,
        sla_due_at=sla_due_at,
        created_at=now,
    )
    db.add(ticket)
    db.flush()

    customer_msg = Message(
        ticket_id=ticket.id,
        sender_type="customer",
        is_internal_note=False,
        body=payload.body.strip(),
        drafted_by_ai=False,
        created_at=now,
    )
    system_note = Message(
        ticket_id=ticket.id,
        sender_type="system",
        is_internal_note=True,
        body=(
            f"Auto-routed to '{target_queue.name}' ({routing_reason}). "
            f"Detected language={result.language}, script={result.script}, "
            f"category={result.category}, urgency={result.urgency}, "
            f"confidence={result.confidence:.2f}."
        ),
        drafted_by_ai=False,
        created_at=now,
    )
    db.add_all([customer_msg, system_note])
    db.commit()
    db.refresh(ticket)

    ticket_out = _serialize_ticket(ticket, messages=[customer_msg, system_note])
    return PublicTicketResponse(
        ticket_number=ticket.ticket_number,
        ticket=ticket_out,
        routing_reason=routing_reason,
        detected_keywords=result.matched_keywords,
    )


@app.post(
    "/api/tickets/import",
    response_model=ImportTicketsResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["tickets"],
)
def import_tickets(
    payload: Union[EmailImportItem, list[EmailImportItem], ImportEnvelope],
    db: Session = Depends(get_db),
) -> ImportTicketsResponse:
    """Import one or many email-style JSON tickets idempotently."""
    queues_by_name = ensure_default_queues(db)

    if isinstance(payload, ImportEnvelope):
        items = payload.tickets
    elif isinstance(payload, list):
        items = payload
    else:
        items = [payload]

    if not items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No tickets provided in import payload.",
        )

    year = datetime.now(timezone.utc).year
    next_seq = get_next_sequence(db, year)
    imported_tickets: list[tuple[Ticket, list[Message]]] = []
    seen_ticket_numbers: set[str] = set()
    skipped = 0

    for item in items:
        email = item.customer_email or item.from_email
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Ticket '{item.subject}' is missing customer_email / from_email.",
            )
        body = (item.body or item.message or item.text or item.subject).strip()
        customer_name = (
            item.customer_name
            or item.from_name
            or str(email).split("@")[0].replace(".", " ").title()
        ).strip()

        if item.ticket_number:
            normalized_tn = item.ticket_number.upper()
            if normalized_tn in seen_ticket_numbers:
                skipped += 1
                continue
            existing = db.scalar(
                select(Ticket.id).where(Ticket.ticket_number == normalized_tn)
            )
            if existing is not None:
                skipped += 1
                continue
            ticket_number = normalized_tn
        else:
            ticket_number = f"TKT-{year}-{next_seq:04d}"
            next_seq += 1
        seen_ticket_numbers.add(ticket_number)

        classified = classify_ticket(
            subject=item.subject,
            body=body,
            language_hint=item.language,
            category_hint=item.category,
            urgency_hint=item.urgency,
        )
        script = item.script or classified.script
        confidence = item.confidence if item.confidence is not None else classified.confidence

        if item.queue and item.queue in queues_by_name:
            target_queue = queues_by_name[item.queue]
            routing_reason = f"explicit import queue '{item.queue}'"
        else:
            target_queue, routing_reason = route_ticket(
                db,
                subject=item.subject,
                body=body,
                category=classified.category,
                confidence=confidence,
                urgency=classified.urgency,
            )

        created_at = item.created_at or datetime.now(timezone.utc)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        sla_due_at = compute_sla_due_at(target_queue, created_at, classified.urgency)

        ticket = Ticket(
            ticket_number=ticket_number,
            customer_name=customer_name,
            customer_email=str(email).lower(),
            subject=item.subject.strip(),
            language=classified.language,
            script=script,
            category=classified.category,
            urgency=classified.urgency,
            confidence=confidence,
            status=item.status or "open",
            queue_id=target_queue.id,
            sla_due_at=sla_due_at,
            created_at=created_at,
        )
        db.add(ticket)
        db.flush()

        cust_msg = Message(
            ticket_id=ticket.id,
            sender_type="customer",
            is_internal_note=False,
            body=body,
            drafted_by_ai=False,
            created_at=created_at,
        )
        sys_msg = Message(
            ticket_id=ticket.id,
            sender_type="system",
            is_internal_note=True,
            body=f"Imported via JSON intake and routed to '{target_queue.name}' ({routing_reason}).",
            drafted_by_ai=False,
            created_at=created_at,
        )
        db.add_all([cust_msg, sys_msg])
        imported_tickets.append((ticket, [cust_msg, sys_msg]))

    db.commit()

    serialized: list[TicketOut] = []
    for ticket, msgs in imported_tickets:
        db.refresh(ticket)
        serialized.append(_serialize_ticket(ticket, messages=msgs))

    return ImportTicketsResponse(
        imported=len(serialized),
        skipped=skipped,
        tickets=serialized,
    )
