"""Day 3 test suite: SLA timers, agent workspace lifecycle, multilingual AI reply drafts, and reporting."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import Base, get_db
from backend.app.main import app, limiter
from backend.app.models import Ticket
from backend.seed import DATA_PATH, seed_database

DEVANAGARI_RE = re.compile(r"[\u0900-\u0963\u0966-\u097F]")
BENGALI_RE = re.compile(r"[\u0980-\u09FF]")


@pytest.fixture()
def test_env(tmp_path: Path):
    db_file = tmp_path / "test_day3.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        future=True,
    )
    Base.metadata.create_all(bind=test_engine)
    limiter._storage.reset()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestingSessionLocal() as db:
        seed_database(db, dataset_path=DATA_PATH, regenerate=False)

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def _login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_sla_calculation_and_breach_flags(test_env):
    client, SessionLocal = test_env

    # Verify canonical queue SLA minutes
    queues_res = client.get("/api/queues")
    assert queues_res.status_code == 200
    sla_by_name = {q["name"]: q["sla_minutes"] for q in queues_res.json()}
    assert sla_by_name == {
        "security": 30,
        "triage": 60,
        "technical": 120,
        "account": 180,
        "billing": 240,
        "other": 480,
    }

    # Create a fresh ticket -> should not be breached
    create_res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Neha Kulkarni",
            "customer_email": "neha@example.in",
            "subject": "Need copy of GST invoice",
            "body": "Please share the PDF invoice for last month when convenient.",
        },
    )
    assert create_res.status_code == 201, create_res.text
    tn = create_res.json()["ticket_number"]
    ticket_data = create_res.json()["ticket"]
    assert ticket_data["sla_breached"] is False
    assert ticket_data["sla_remaining_seconds"] > 0

    # Force sla_due_at into the past and verify detail + list reflect breach
    with SessionLocal() as db:
        t = db.scalar(select(Ticket).where(Ticket.ticket_number == tn))
        assert t is not None
        t.sla_due_at = datetime.now(timezone.utc) - timedelta(minutes=15)
        db.commit()

    detail_res = client.get(f"/api/tickets/{tn}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["sla_breached"] is True
    assert detail["sla_remaining_seconds"] < 0

    list_res = client.get(f"/api/tickets?q={tn}")
    assert list_res.status_code == 200
    listed = list_res.json()["items"][0]
    assert listed["sla_breached"] is True
    assert listed["sla_remaining_seconds"] < 0


def test_agent_workspace_assign_status_and_replies(test_env):
    client, _ = test_env
    agent_headers = _login_headers(client, "agent.en@cehpoint.in", "AgentPass#2026")

    # Create fresh ticket
    create_res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Vikram Rao",
            "customer_email": "vikram@example.in",
            "subject": "API returning 500 error",
            "body": "Our webhook endpoint is failing with HTTP 500 errors since morning.",
        },
    )
    assert create_res.status_code == 201
    tn = create_res.json()["ticket_number"]

    # 1. Assign to self
    assign_res = client.post(
        f"/api/tickets/{tn}/assign",
        headers=agent_headers,
        json={},
    )
    assert assign_res.status_code == 200, assign_res.text
    assigned = assign_res.json()
    assert assigned["assigned_agent"]["email"] == "agent.en@cehpoint.in"
    assert any(
        m["sender_type"] == "system" and "Assigned to" in m["body"]
        for m in assigned["messages"]
    )

    # 2. Internal note must NOT set first_responded_at
    note_res = client.post(
        f"/api/tickets/{tn}/reply",
        headers=agent_headers,
        json={
            "body": "Checking backend worker logs before replying to customer.",
            "is_internal_note": True,
        },
    )
    assert note_res.status_code == 200, note_res.text
    after_note = note_res.json()
    assert after_note["first_responded_at"] is None
    assert any(
        m["sender_type"] == "agent"
        and m["is_internal_note"] is True
        and "Checking backend worker logs" in m["body"]
        for m in after_note["messages"]
    )

    # 3. Public reply MUST set first_responded_at
    reply_res = client.post(
        f"/api/tickets/{tn}/reply",
        headers=agent_headers,
        json={
            "body": "Hello Vikram, we are investigating the HTTP 500 errors and will update you shortly.",
            "is_internal_note": False,
        },
    )
    assert reply_res.status_code == 200, reply_res.text
    after_reply = reply_res.json()
    assert after_reply["first_responded_at"] is not None
    assert any(
        m["sender_type"] == "agent"
        and m["is_internal_note"] is False
        and "investigating the HTTP 500" in m["body"]
        for m in after_reply["messages"]
    )

    # 4. Status transitions: open -> in_progress -> resolved
    prog_res = client.patch(
        f"/api/tickets/{tn}/status",
        headers=agent_headers,
        json={"status": "in_progress"},
    )
    assert prog_res.status_code == 200
    assert prog_res.json()["status"] == "in_progress"
    assert prog_res.json()["resolved_at"] is None

    res_res = client.patch(
        f"/api/tickets/{tn}/status",
        headers=agent_headers,
        json={"status": "resolved"},
    )
    assert res_res.status_code == 200
    resolved_ticket = res_res.json()
    assert resolved_ticket["status"] == "resolved"
    assert resolved_ticket["resolved_at"] is not None
    assert any(
        m["sender_type"] == "system" and "in_progress" in m["body"] and "resolved" in m["body"]
        for m in resolved_ticket["messages"]
    )


@pytest.mark.parametrize(
    ("subject", "body", "expected_lang", "expected_script"),
    [
        (
            "URGENT: Ransomware encrypted files",
            "Ransomware encrypted our office server files demanding Bitcoin.",
            "english",
            "latin",
        ),
        (
            "रैंसमवेयर हमला",
            "हमारे ऑफिस सर्वर की सभी फाइलें रैंसमवेयर ने एन्क्रिप्ट कर दी हैं और फिरौती मांगी जा रही है।",
            "hindi",
            "devanagari",
        ),
        (
            "Ransomware attack help",
            "Hamare office server mein ransomware attack hua hai aur files encrypted ho gayi hain, turant help karo.",
            "hinglish",
            "latin",
        ),
        (
            "র‍্যানসমওয়্যার আক্রমণ",
            "আমাদের অফিস সার্ভারের সব ফাইল এনক্রিপ্ট হয়ে গেছে এবং মুক্তিপণ চাওয়া হচ্ছে।",
            "bangla",
            "bengali",
        ),
        (
            "Server problem",
            "Amader billing dashboard kaj korche na, payment er poreo error dekhache ekhoni check korun.",
            "banglish",
            "latin",
        ),
    ],
)
def test_multilingual_ai_draft_reply_matches_language_and_script(
    test_env,
    subject: str,
    body: str,
    expected_lang: str,
    expected_script: str,
):
    client, _ = test_env
    agent_headers = _login_headers(client, "agent.en@cehpoint.in", "AgentPass#2026")

    create_res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Test Customer",
            "customer_email": "customer@example.in",
            "subject": subject,
            "body": body,
        },
    )
    assert create_res.status_code == 201, create_res.text
    tn = create_res.json()["ticket_number"]
    assert create_res.json()["ticket"]["language"] == expected_lang

    draft_res = client.post(
        f"/api/tickets/{tn}/draft-reply",
        headers=agent_headers,
    )
    assert draft_res.status_code == 200, draft_res.text
    data = draft_res.json()
    assert data["language"] == expected_lang
    assert data["script"] == expected_script
    assert tn in data["draft"]
    assert len(data["draft"]) > 50

    if expected_lang == "hindi":
        assert DEVANAGARI_RE.search(data["draft"])
        assert not BENGALI_RE.search(data["draft"])
    elif expected_lang == "bangla":
        assert BENGALI_RE.search(data["draft"])
        assert not DEVANAGARI_RE.search(data["draft"])
    elif expected_lang == "hinglish":
        assert not DEVANAGARI_RE.search(data["draft"])
        assert not BENGALI_RE.search(data["draft"])
        assert any(w in data["draft"].lower() for w in ("namaste", "aapke", "kripya", "dhanyavaad"))
    elif expected_lang == "banglish":
        assert not DEVANAGARI_RE.search(data["draft"])
        assert not BENGALI_RE.search(data["draft"])
        assert any(w in data["draft"].lower() for w in ("nomoshkar", "apnar", "amra", "dhonnobad"))
    else:
        assert not DEVANAGARI_RE.search(data["draft"])
        assert not BENGALI_RE.search(data["draft"])


def test_reports_summary_aggregation_and_metrics(test_env):
    client, _ = test_env
    agent_headers = _login_headers(client, "agent.en@cehpoint.in", "AgentPass#2026")

    # Perform a reply, resolution, and reroute to populate all report sections
    list_res = client.get("/api/tickets?limit=2")
    assert list_res.status_code == 200
    t1 = list_res.json()["items"][0]["ticket_number"]
    t2 = list_res.json()["items"][1]["ticket_number"]

    assert client.post(
        f"/api/tickets/{t1}/reply",
        headers=agent_headers,
        json={"body": "We are working on your request.", "is_internal_note": False},
    ).status_code == 200
    assert client.patch(
        f"/api/tickets/{t1}/status",
        headers=agent_headers,
        json={"status": "resolved"},
    ).status_code == 200
    assert client.post(
        f"/api/tickets/{t2}/reroute",
        headers=agent_headers,
        json={
            "new_queue": "triage",
            "new_category": "other",
            "reason": "Needs manual triage review",
        },
    ).status_code == 200

    rep_res = client.get("/api/reports/summary", headers=agent_headers)
    assert rep_res.status_code == 200, rep_res.text
    summary = rep_res.json()

    assert summary["total_tickets"] == 600
    assert sum(summary["counts_by_queue"].values()) == 600
    assert sum(summary["counts_by_language"].values()) == 600
    assert sum(summary["counts_by_urgency"].values()) == 600
    assert sum(summary["counts_by_status"].values()) == 600
    assert 0.0 <= summary["sla_compliance_rate"] <= 100.0
    assert len(summary["sla_by_queue"]) == 6
    assert summary["avg_first_response_minutes"] is not None
    assert summary["avg_resolution_minutes"] is not None
    assert summary["total_corrections"] >= 1
    assert len(summary["recent_corrections"]) >= 1
    assert len(summary["top_misclassified_pairs"]) >= 1


def test_day3_endpoints_require_authentication(test_env):
    client, _ = test_env

    assert client.get("/api/agents").status_code == 401
    assert client.get("/api/reports/summary").status_code == 401
    assert client.post("/api/tickets/TKT-2026-0001/assign", json={}).status_code == 401
    assert (
        client.post(
            "/api/tickets/TKT-2026-0001/reply",
            json={"body": "Hello", "is_internal_note": False},
        ).status_code
        == 401
    )
    assert (
        client.patch(
            "/api/tickets/TKT-2026-0001/status",
            json={"status": "in_progress"},
        ).status_code
        == 401
    )
    assert client.post("/api/tickets/TKT-2026-0001/draft-reply").status_code == 401
