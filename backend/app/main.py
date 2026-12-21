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
from backend.app.models import Message, Queue, Ticket, User
from backend.app.routing import (
    compute_sla_due_at,
    ensure_default_queues,
    get_next_sequence,
    route_ticket,
)
from backend.app.schemas import (
    EmailImportItem,
    HealthResponse,
    ImportEnvelope,
    ImportTicketsResponse,
    LoginRequest,
    PublicTicketCreate,
    PublicTicketResponse,
    QueueOut,
    QueueSummary,
    TicketDetailOut,
    TicketListResponse,
    TicketOut,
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
    """Fetch a single ticket with its message thread by ID or ticket number."""
    stmt = select(Ticket).options(joinedload(Ticket.queue), joinedload(Ticket.messages))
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
