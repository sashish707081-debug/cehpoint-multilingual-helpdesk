"""Day 2 test suite: mixed-script accuracy, evaluation, admin rules CRUD, triage, and reroute audit."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.classifier import classify_ticket
from backend.app.database import Base, get_db
from backend.app.main import app, limiter
from backend.app.models import Correction, Message, Ticket
from backend.evaluate import evaluate_dataset
from backend.seed import DATA_PATH, seed_database


@pytest.fixture()
def test_env(tmp_path: Path):
    db_file = tmp_path / "test_day2.db"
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


def test_offline_language_detection_ge_95_percent():
    report = evaluate_dataset(DATA_PATH)
    assert report["total_tickets"] == 600
    assert report["overall"]["language_accuracy"] >= 0.95
    assert report["overall"]["critical_security_recall"] == 1.0
    for lang in ("english", "hindi", "hinglish", "bangla", "banglish"):
        assert report["per_language"][lang]["language_accuracy"] >= 0.95, (
            f"{lang} language accuracy dropped below 95%: {report['per_language'][lang]}"
        )


def test_mixed_script_english_subject_bangla_and_hindi_body_regression(test_env):
    """Regression for TKT-2026-0601: English subject + Bangla/Hindi body must detect Indic language."""
    client, _ = test_env

    # English subject + Bangla body (TKT-2026-0601 scenario)
    bn_res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Debanjan Kar",
            "customer_email": "debanjan@example.in",
            "subject": "Ransomware attack",
            "body": "আমাদের অফিস সার্ভারে সব ফাইল এনক্রিপ্ট হয়ে গেছে এবং মুক্তিপণ চাওয়া হচ্ছে। এখনই সাহায্য করুন।",
        },
    )
    assert bn_res.status_code == 201, bn_res.text
    bn_ticket = bn_res.json()["ticket"]
    assert bn_ticket["language"] == "bangla"
    assert bn_ticket["script"] == "bengali"
    assert bn_ticket["category"] == "security incident"
    assert bn_ticket["urgency"] == "urgent"
    assert bn_ticket["queue"]["name"] == "security"

    # English subject + Hindi body
    hi_res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Rahul Sharma",
            "customer_email": "rahul@example.in",
            "subject": "Account hacked",
            "body": "मेरा एडमिन खाता किसी ने हैक कर लिया है और मेरे ग्राहकों को नकली लिंक भेज रहा है। तुरंत लॉक करें।",
        },
    )
    assert hi_res.status_code == 201, hi_res.text
    hi_ticket = hi_res.json()["ticket"]
    assert hi_ticket["language"] == "hindi"
    assert hi_ticket["script"] == "devanagari"
    assert hi_ticket["category"] == "security incident"
    assert hi_ticket["urgency"] == "urgent"
    assert hi_ticket["queue"]["name"] == "security"


def test_ransomware_and_hacked_account_escalation(test_env):
    client, _ = test_env
    cases = [
        ("Ransomware on file server", "All documents encrypted demanding bitcoin."),
        ("URGENT: Hacked admin", "My account was hacked and password changed by attacker."),
        ("Server locked", "Hamare office mein ransomware attack hua hai, turant madad karo."),
        ("Account issue", "আমার অ্যাকাউন্ট হ্যাক হয়েছে, সব সেশন বন্ধ করুন।"),
    ]
    for subject, body in cases:
        res = client.post(
            "/api/tickets/public",
            json={
                "customer_name": "Security Reporter",
                "customer_email": "sec@example.in",
                "subject": subject,
                "body": body,
            },
        )
        assert res.status_code == 201, res.text
        t = res.json()["ticket"]
        assert t["category"] == "security incident"
        assert t["urgency"] == "urgent"
        assert t["queue"]["name"] == "security"


def test_low_confidence_routes_to_triage(test_env):
    client, _ = test_env

    # Ambiguous ticket with no strong domain keywords -> low confidence -> triage
    res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Aarav Mehta",
            "customer_email": "aarav@example.in",
            "subject": "Quick check",
            "body": "Hello team, checking in about something we briefly discussed yesterday morning.",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["ticket"]["confidence"] < 0.5
    assert data["ticket"]["queue"]["name"] == "triage"
    assert "triage" in data["routing_reason"].lower()

    # Raising billing rule min_confidence should divert medium-confidence billing ticket to triage
    admin_headers = _login_headers(client, "admin@cehpoint.in", "CehpointAdmin#2026")
    rules = client.get("/api/rules", headers=admin_headers).json()
    billing_rule = next(r for r in rules if r["name"] == "Billing Category Rule")
    patch_res = client.patch(
        f"/api/rules/{billing_rule['id']}",
        headers=admin_headers,
        json={"min_confidence": 0.99},
    )
    assert patch_res.status_code == 200

    bill_res = client.post(
        "/api/tickets/public",
        json={
            "customer_name": "Neha Patel",
            "customer_email": "neha@example.in",
            "subject": "Need copy of invoice",
            "body": "Please share the PDF invoice when convenient.",
        },
    )
    assert bill_res.status_code == 201
    assert bill_res.json()["ticket"]["queue"]["name"] == "triage"
    assert "min_confidence" in bill_res.json()["routing_reason"]


def test_admin_only_rules_crud_and_authorization(test_env):
    client, _ = test_env

    # Unauthenticated -> 401
    assert client.get("/api/rules").status_code == 401

    # Non-admin (agent) -> 403 on all rule endpoints
    agent_headers = _login_headers(client, "agent.en@cehpoint.in", "AgentPass#2026")
    assert client.get("/api/rules", headers=agent_headers).status_code == 403
    assert client.post(
        "/api/rules",
        headers=agent_headers,
        json={"name": "Unauthorized Rule", "target_queue": "triage", "min_confidence": 0.5, "priority": 10},
    ).status_code == 403

    # Admin full CRUD
    admin_headers = _login_headers(client, "admin@cehpoint.in", "CehpointAdmin#2026")
    list_res = client.get("/api/rules", headers=admin_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 15

    create_res = client.post(
        "/api/rules",
        headers=admin_headers,
        json={
            "name": "Custom VIP Keyword",
            "keyword": "vip-escalate",
            "target_queue": "security",
            "min_confidence": 0.2,
            "priority": 5,
            "is_active": True,
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    rule_id = created["id"]
    assert created["target_queue"]["name"] == "security"

    # Update priority, active toggle, and min_confidence
    patch_res = client.patch(
        f"/api/rules/{rule_id}",
        headers=admin_headers,
        json={"priority": 12, "is_active": False, "min_confidence": 0.75, "keyword": "vip-hold"},
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["priority"] == 12
    assert patched["is_active"] is False
    assert patched["min_confidence"] == 0.75
    assert patched["keyword"] == "vip-hold"

    # Agent still forbidden on PATCH & DELETE
    assert client.patch(f"/api/rules/{rule_id}", headers=agent_headers, json={"is_active": True}).status_code == 403
    assert client.delete(f"/api/rules/{rule_id}", headers=agent_headers).status_code == 403

    # Test routing simulator (admin only)
    test_res = client.post(
        "/api/rules/test",
        headers=admin_headers,
        json={
            "subject": "Ransomware attack",
            "body": "আমাদের সার্ভারে ফাইল এনক্রিপ্ট হয়ে গেছে।",
            "confidence_override": 0.4,
        },
    )
    assert test_res.status_code == 200
    sim = test_res.json()
    assert sim["language"] == "bangla"
    assert sim["target_queue"] == "security"

    # Delete rule
    del_res = client.delete(f"/api/rules/{rule_id}", headers=admin_headers)
    assert del_res.status_code == 204


def test_agent_reroute_creates_correction_and_audit_message(test_env):
    client, SessionLocal = test_env

    # Pick an existing seeded ticket
    ticket = client.get("/api/tickets?queue=other&limit=1").json()["items"][0]
    ticket_number = ticket["ticket_number"]
    old_queue = ticket["queue"]["name"]
    old_category = ticket["category"]

    # Unauthenticated reroute -> 401
    unauth = client.post(
        f"/api/tickets/{ticket_number}/reroute",
        json={"new_queue": "billing", "reason": "Should fail unauthenticated"},
    )
    assert unauth.status_code == 401

    # Logged-in agent reroutes ticket
    agent_headers = _login_headers(client, "agent.en@cehpoint.in", "AgentPass#2026")
    reroute_res = client.post(
        f"/api/tickets/{ticket_number}/reroute",
        headers=agent_headers,
        json={
            "new_queue": "billing",
            "new_category": "billing",
            "new_urgency": "high",
            "reason": "Customer actually requested GST invoice adjustment.",
        },
    )
    assert reroute_res.status_code == 200, reroute_res.text
    updated = reroute_res.json()
    assert updated["queue"]["name"] == "billing"
    assert updated["category"] == "billing"
    assert updated["urgency"] == "high"
    assert len(updated["corrections"]) == 1
    corr = updated["corrections"][0]
    assert corr["old_queue_name"] == old_queue
    assert corr["new_queue_name"] == "billing"
    assert corr["old_category"] == old_category
    assert corr["new_category"] == "billing"
    assert corr["agent_email"] == "agent.en@cehpoint.in"
    assert corr["reason"] == "Customer actually requested GST invoice adjustment."

    # Verify system audit message exists in thread
    audit_msgs = [
        m for m in updated["messages"]
        if m["sender_type"] == "system" and "Rerouted by" in m["body"]
    ]
    assert len(audit_msgs) == 1
    assert "billing" in audit_msgs[0]["body"]
    assert "GST invoice adjustment" in audit_msgs[0]["body"]

    # Verify persisted DB rows directly
    with SessionLocal() as db:
        t_row = db.scalar(select(Ticket).where(Ticket.ticket_number == ticket_number))
        assert t_row is not None
        assert db.scalar(select(func.count(Correction.id)).where(Correction.ticket_id == t_row.id)) == 1
        assert db.scalar(
            select(func.count(Message.id)).where(
                Message.ticket_id == t_row.id,
                Message.sender_type == "system",
                Message.body.like("%Rerouted by%"),
            )
        ) == 1


def test_classifier_direct_unit_banglish_hinglish():
    r_hi = classify_ticket("Double paisa kat gaya", "Mera refund abhi tak nahi aaya hai, kripya jaldi dekho.")
    assert r_hi.language == "hinglish"
    assert r_hi.script == "latin"

    r_bn = classify_ticket("Taka kete niyeche", "Amar bill e dui bar taka kete niyeche, taratari ferot din.")
    assert r_bn.language == "banglish"
    assert r_bn.script == "latin"
