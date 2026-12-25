from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

QueueName = Literal["billing", "technical", "security", "account", "triage", "other"]
TicketCategory = Literal["billing", "technical", "security incident", "account", "other"]
TicketUrgency = Literal["low", "medium", "high", "urgent"]
TicketLanguage = Literal["english", "hindi", "hinglish", "bangla", "banglish"]
TicketScript = Literal["latin", "devanagari", "bengali", "mixed"]
TicketStatus = Literal["open", "in_progress", "pending", "resolved", "closed"]


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    database: str
    ticket_count: int


class QueueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sla_minutes: int
    ticket_count: int = 0
    urgent_count: int = 0


class QueueSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sla_minutes: int


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    sender_type: str
    is_internal_note: bool
    body: str
    drafted_by_ai: bool
    created_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_number: str
    customer_name: str
    customer_email: str
    subject: str
    language: str
    script: str
    category: str
    urgency: str
    confidence: float
    status: str
    queue_id: int
    queue: QueueSummary
    assigned_agent_id: Optional[int] = None
    assigned_agent: Optional[UserOut] = None
    sla_due_at: datetime
    sla_remaining_seconds: int = 0
    sla_breached: bool = False
    first_responded_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime
    message_count: int = 0
    preview: str = ""


class CorrectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    agent_id: int
    agent_name: str
    agent_email: str
    old_queue_id: Optional[int] = None
    old_queue_name: Optional[str] = None
    new_queue_id: Optional[int] = None
    new_queue_name: Optional[str] = None
    old_category: Optional[str] = None
    new_category: Optional[str] = None
    reason: str
    created_at: datetime


class TicketDetailOut(TicketOut):
    messages: list[MessageOut] = Field(default_factory=list)
    corrections: list[CorrectionOut] = Field(default_factory=list)


class TicketRerouteRequest(BaseModel):
    new_queue: Optional[QueueName] = None
    new_category: Optional[TicketCategory] = None
    new_urgency: Optional[TicketUrgency] = None
    reason: str = Field(..., min_length=3, max_length=1000)


class RoutingRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: Optional[str] = None
    keyword: Optional[str] = None
    min_confidence: float
    target_queue_id: int
    target_queue: QueueSummary
    priority: int
    is_active: bool


class RoutingRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: Optional[TicketCategory] = None
    keyword: Optional[str] = Field(default=None, max_length=120)
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    target_queue_id: Optional[int] = None
    target_queue: Optional[QueueName] = None
    priority: int = Field(default=50, ge=1, le=1000)
    is_active: bool = True


class RoutingRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[TicketCategory] = None
    clear_category: bool = False
    keyword: Optional[str] = Field(default=None, max_length=120)
    clear_keyword: bool = False
    min_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    target_queue_id: Optional[int] = None
    target_queue: Optional[QueueName] = None
    priority: Optional[int] = Field(default=None, ge=1, le=1000)
    is_active: Optional[bool] = None


class RoutingTestRequest(BaseModel):
    subject: str = Field(..., min_length=2, max_length=300)
    body: str = Field(..., min_length=2, max_length=8000)
    confidence_override: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class RoutingTestResponse(BaseModel):
    language: str
    script: str
    category: str
    urgency: str
    confidence: float
    target_queue: str
    routing_reason: str
    matched_keywords: list[str] = Field(default_factory=list)


class TicketListResponse(BaseModel):
    items: list[TicketOut]
    total: int
    counts_by_queue: dict[str, int]
    counts_by_language: dict[str, int]


class PublicTicketCreate(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=150)
    customer_email: EmailStr
    subject: str = Field(..., min_length=3, max_length=300)
    body: str = Field(..., min_length=5, max_length=8000)
    language: Optional[TicketLanguage] = None
    category: Optional[TicketCategory] = None
    urgency: Optional[TicketUrgency] = None


class PublicTicketResponse(BaseModel):
    ticket_number: str
    ticket: TicketOut
    routing_reason: str
    detected_keywords: list[str] = Field(default_factory=list)


class EmailImportItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ticket_number: Optional[str] = Field(default=None, max_length=32)
    customer_name: Optional[str] = Field(default=None, max_length=150)
    from_name: Optional[str] = Field(default=None, max_length=150)
    customer_email: Optional[EmailStr] = None
    from_email: Optional[EmailStr] = None
    subject: str = Field(..., min_length=2, max_length=300)
    body: Optional[str] = Field(default=None, max_length=12000)
    message: Optional[str] = Field(default=None, max_length=12000)
    text: Optional[str] = Field(default=None, max_length=12000)
    language: Optional[TicketLanguage] = None
    script: Optional[TicketScript] = None
    category: Optional[TicketCategory] = None
    urgency: Optional[TicketUrgency] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    status: Optional[TicketStatus] = None
    queue: Optional[QueueName] = None
    created_at: Optional[datetime] = None


class ImportEnvelope(BaseModel):
    tickets: list[EmailImportItem]


class ImportTicketsResponse(BaseModel):
    imported: int
    skipped: int
    tickets: list[TicketOut]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class TicketAssignRequest(BaseModel):
    agent_id: Optional[int] = None


class TicketReplyRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=12000)
    is_internal_note: bool = False
    drafted_by_ai: bool = False


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatus


class DraftReplyResponse(BaseModel):
    draft: str
    language: str
    script: str
    source: Literal["offline_template", "gemini"]


class QueueSlaMetric(BaseModel):
    queue: str
    total: int
    within_sla: int
    breached: int
    compliance_rate: float


class MisclassifiedPair(BaseModel):
    language: str
    old_category: Optional[str] = None
    new_category: Optional[str] = None
    old_queue: Optional[str] = None
    new_queue: Optional[str] = None
    count: int


class ReportsSummaryOut(BaseModel):
    total_tickets: int
    counts_by_queue: dict[str, int]
    counts_by_language: dict[str, int]
    counts_by_urgency: dict[str, int]
    counts_by_status: dict[str, int]
    sla_compliance_rate: float
    total_breached: int
    sla_by_queue: list[QueueSlaMetric]
    avg_first_response_minutes: Optional[float] = None
    avg_resolution_minutes: Optional[float] = None
    total_corrections: int
    recent_corrections: list[CorrectionOut]
    top_misclassified_pairs: list[MisclassifiedPair]
