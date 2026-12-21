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
    sla_due_at: datetime
    created_at: datetime
    message_count: int = 0
    preview: str = ""


class TicketDetailOut(TicketOut):
    messages: list[MessageOut] = Field(default_factory=list)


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


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
