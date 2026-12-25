from datetime import datetime, timezone
from typing import Literal, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base

UserRole = Literal["admin", "agent"]
QueueName = Literal["billing", "technical", "security", "account", "triage", "other"]
TicketCategory = Literal["billing", "technical", "security incident", "account", "other"]
TicketUrgency = Literal["low", "medium", "high", "urgent"]
TicketLanguage = Literal["english", "hindi", "hinglish", "bangla", "banglish"]
TicketScript = Literal["latin", "devanagari", "bengali", "mixed"]
TicketStatus = Literal["open", "in_progress", "pending", "resolved", "closed"]
SenderType = Literal["customer", "agent", "system"]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'agent')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="agent")

    corrections: Mapped[list["Correction"]] = relationship(
        back_populates="agent",
        cascade="all, delete-orphan",
    )
    assigned_tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="assigned_agent",
        foreign_keys="Ticket.assigned_agent_id",
    )


class Queue(Base):
    __tablename__ = "queues"
    __table_args__ = (
        CheckConstraint(
            "name IN ('billing', 'technical', 'security', 'account', 'triage', 'other')",
            name="ck_queues_name",
        ),
        CheckConstraint("sla_minutes > 0", name="ck_queues_sla_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    sla_minutes: Mapped[int] = mapped_column(Integer, nullable=False)

    tickets: Mapped[list["Ticket"]] = relationship(back_populates="queue")
    routing_rules: Mapped[list["RoutingRule"]] = relationship(back_populates="target_queue")


class RoutingRule(Base):
    __tablename__ = "routing_rules"
    __table_args__ = (
        CheckConstraint(
            "min_confidence >= 0.0 AND min_confidence <= 1.0",
            name="ck_routing_rules_min_confidence",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    keyword: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    min_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    target_queue_id: Mapped[int] = mapped_column(
        ForeignKey("queues.id", ondelete="RESTRICT"),
        nullable=False,
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    target_queue: Mapped["Queue"] = relationship(back_populates="routing_rules")


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint(
            "confidence >= 0.0 AND confidence <= 1.0",
            name="ck_tickets_confidence",
        ),
        CheckConstraint(
            "urgency IN ('low', 'medium', 'high', 'urgent')",
            name="ck_tickets_urgency",
        ),
        CheckConstraint(
            "language IN ('english', 'hindi', 'hinglish', 'bangla', 'banglish')",
            name="ck_tickets_language",
        ),
        CheckConstraint(
            "script IN ('latin', 'devanagari', 'bengali', 'mixed')",
            name="ck_tickets_script",
        ),
        CheckConstraint(
            "status IN ('open', 'in_progress', 'pending', 'resolved', 'closed')",
            name="ck_tickets_status",
        ),
        Index("ix_tickets_queue_status", "queue_id", "status"),
        Index("ix_tickets_language_category", "language", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    language: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    script: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    urgency: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open", index=True)
    queue_id: Mapped[int] = mapped_column(
        ForeignKey("queues.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_agent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sla_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    first_responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )

    queue: Mapped["Queue"] = relationship(back_populates="tickets")
    assigned_agent: Mapped[Optional["User"]] = relationship(
        back_populates="assigned_tickets",
        foreign_keys=[assigned_agent_id],
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )
    corrections: Mapped[list["Correction"]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="Correction.created_at",
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(
            "sender_type IN ('customer', 'agent', 'system')",
            name="ck_messages_sender_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_type: Mapped[str] = mapped_column(String(16), nullable=False)
    is_internal_note: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    drafted_by_ai: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    ticket: Mapped["Ticket"] = relationship(back_populates="messages")


class Correction(Base):
    __tablename__ = "corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    old_queue_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("queues.id", ondelete="SET NULL"),
        nullable=True,
    )
    new_queue_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("queues.id", ondelete="SET NULL"),
        nullable=True,
    )
    old_category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    new_category: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    ticket: Mapped["Ticket"] = relationship(back_populates="corrections")
    agent: Mapped["User"] = relationship(back_populates="corrections")
