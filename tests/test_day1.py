"""Day 1 test suite verifying health, public intake, JSON import, and 600-ticket seed integrity."""

from collections import Counter
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import Base, get_db
from backend.app.main import app, limiter
from backend.app.models import Message, Queue, RoutingRule, Ticket, User
from backend.seed import DATA_PATH, seed_database, write_dataset


@pytest.fixture()
def test_env(tmp_path: Path):
    """Provide an isolated SQLite DB and FastAPI TestClient per test."""
    db_file = tmp_path / "test_helpdesk.db"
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

    # Reset slowapi in-memory limiter buckets between tests.
    limiter._storage.reset()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestingSessionLocal() as db:
        seed_database(db, dataset_path=DATA_PATH, regenerate=not DATA_PATH.exists())

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_health_endpoint(test_env):
    client, _ = test_env
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["service"] == "cehpoint-multilingual-helpdesk"
    assert body["ticket_count"] == 600


def test_queues_endpoint_returns_all_six_queues(test_env):
    client, _ = test_env
    res = client.get("/api/queues")
    assert res.status_code == 200
    queues = res.json()
    names = {q["name"] for q in queues}
    assert names == {"billing", "technical", "security", "account", "triage", "other"}
    assert sum(q["ticket_count"] for q in queues) == 600
    sec_queue = next(q for q in queues if q["name"] == "security")
    assert sec_queue["ticket_count"] == 120
    assert sec_queue["urgent_count"] == 30


@pytest.mark.parametrize(
    ("payload", "expected_lang", "expected_script", "expected_queue", "expected_urgency"),
    [
        (
            {
                "customer_name": "Daniel Brooks",
                "customer_email": "daniel@example.com",
                "subject": "URGENT ransomware encrypted our files",
                "body": "All office PDF files were encrypted by ransomware demanding Bitcoin ransom immediately.",
            },
            "english",
            "latin",
            "security",
            "urgent",
        ),
        (
            {
                "customer_name": "पूजा वर्मा",
                "customer_email": "pooja@example.in",
                "subject": "इनवॉइस के लिए दो बार पैसे कट गए",
                "body": "मेरे कार्ड से एक ही बिल के लिए दो बार भुगतान कट गया है। कृपया रिफंड जारी करें।",
            },
            "hindi",
            "devanagari",
            "billing",
            "medium",
        ),
        (
            {
                "customer_name": "Rohit Sharma",
                "customer_email": "rohit@example.in",
                "subject": "Mera admin account hack ho gaya hai",
                "body": "Kisi ne mera password change kar diya aur hacked account se fraud link bhej raha hai. Turant lock karo!",
            },
            "hinglish",
            "latin",
            "security",
            "urgent",
        ),
        (
            {
                "customer_name": "অনির্বাণ ব্যানার্জি",
                "customer_email": "anirban@example.in",
                "subject": "জরুরি: র‍্যানসমওয়্যার সার্ভার ফাইল এনক্রিপ্ট করেছে",
                "body": "আমাদের অফিসে র‍্যানসমওয়্যার আক্রমণ হয়েছে এবং মুক্তিপণ চাওয়া হচ্ছে। এখনই সাহায্য করুন।",
            },
            "bangla",
            "bengali",
            "security",
            "urgent",
        ),
        (
            {
                "customer_name": "Sraboni Chatterjee",
                "customer_email": "sraboni@example.in",
                "subject": "Server error dicche, login hocche na",
                "body": "Amar dashboard khulche na ebong baar baar 502 error dicche. Khub shomossha hocche.",
            },
            "banglish",
            "latin",
            "technical",
            "high",
        ),
    ],
)
def test_public_ticket_intake_multilingual_detection(
    test_env,
    payload,
    expected_lang,
    expected_script,
    expected_queue,
    expected_urgency,
):
    client, _ = test_env
    res = client.post("/api/tickets/public", json=payload)
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["ticket_number"].startswith("TKT-2026-")
    ticket = data["ticket"]
    assert ticket["language"] == expected_lang
    assert ticket["script"] == expected_script
    assert ticket["queue"]["name"] == expected_queue
    assert ticket["urgency"] == expected_urgency
    assert ticket["status"] == "open"
    assert ticket["message_count"] == 2

    # Confirm ticket detail endpoint returns real thread messages
    detail_res = client.get(f"/api/tickets/{data['ticket_number']}")
    assert detail_res.status_code == 200
    assert len(detail_res.json()["messages"]) == 2


def test_public_intake_rate_limit(test_env):
    client, _ = test_env
    limiter._storage.reset()
    base_payload = {
        "customer_name": "Rate Test",
        "customer_email": "rate@example.com",
        "subject": "Need invoice copy",
        "body": "Please send invoice PDF copy for monthly records.",
    }
    statuses = [client.post("/api/tickets/public", json=base_payload).status_code for _ in range(21)]
    assert statuses[:20] == [201] * 20
    assert statuses[20] == 429


def test_json_import_single_bulk_and_deduplication(test_env):
    client, _ = test_env

    single_payload = {
        "ticket_number": "TKT-2026-9001",
        "from_name": "Neha Kulkarni",
        "from_email": "neha.k@example.in",
        "subject": "Double charged on invoice INV-9001",
        "message": "My corporate card was charged twice for invoice INV-9001. Please refund.",
    }
    res_single = client.post("/api/tickets/import", json=single_payload)
    assert res_single.status_code == 201, res_single.text
    assert res_single.json()["imported"] == 1
    assert res_single.json()["skipped"] == 0
    assert res_single.json()["tickets"][0]["queue"]["name"] == "billing"

    bulk_payload = {
        "tickets": [
            single_payload,  # duplicate of existing DB ticket -> skipped
            {
                "ticket_number": "TKT-2026-9002",
                "from_name": "Arjun Bose",
                "from_email": "arjun@example.in",
                "subject": "URGENT: Hacked admin account",
                "text": "Our admin account was hacked from an unknown IP and MFA disabled.",
            },
            {
                "ticket_number": "TKT-2026-9002",  # duplicate within same batch -> skipped
                "from_name": "Arjun Bose",
                "from_email": "arjun@example.in",
                "subject": "URGENT: Hacked admin account",
                "text": "Duplicate entry in same import batch.",
            },
        ]
    }
    res_bulk = client.post("/api/tickets/import", json=bulk_payload)
    assert res_bulk.status_code == 201, res_bulk.text
    body = res_bulk.json()
    assert body["imported"] == 1
    assert body["skipped"] == 2
    assert body["tickets"][0]["queue"]["name"] == "security"
    assert body["tickets"][0]["urgency"] == "urgent"


def test_list_tickets_filters(test_env):
    client, _ = test_env
    res = client.get("/api/tickets?queue=security&language=bangla&status=open&limit=100")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] > 0
    for item in body["items"]:
        assert item["queue"]["name"] == "security"
        assert item["language"] == "bangla"
        assert item["status"] == "open"


def test_seed_dataset_integrity_and_idempotency(test_env, tmp_path: Path):
    _, SessionLocal = test_env

    # Ensure dataset file exists and is fresh JSON
    if not DATA_PATH.exists():
        write_dataset(DATA_PATH)
    records = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    assert len(records) == 600
    assert len({r["ticket_number"] for r in records}) == 600

    lang_counts = Counter(r["language"] for r in records)
    cat_counts = Counter(r["category"] for r in records)
    urg_counts = Counter(r["urgency"] for r in records)

    assert lang_counts == {
        "english": 120,
        "hindi": 120,
        "hinglish": 120,
        "bangla": 120,
        "banglish": 120,
    }
    assert cat_counts == {
        "billing": 120,
        "technical": 120,
        "security incident": 120,
        "account": 120,
        "other": 120,
    }
    assert urg_counts == {
        "low": 150,
        "medium": 150,
        "high": 150,
        "urgent": 150,
    }

    # Explicit ransomware and hacked-account tickets must be urgent & routed to security
    ransomware_tickets = [
        r for r in records
        if any(k in (r["subject"] + " " + r["body"]).lower() for k in ("ransomware", "रैंसमवेयर", "র‍্যানসমওয়্যার"))
    ]
    hacked_tickets = [
        r for r in records
        if any(k in (r["subject"] + " " + r["body"]).lower() for k in ("hacked", "hack ", "हैक", "হ্যাক"))
    ]
    assert len(ransomware_tickets) >= 10  # 2 per language
    assert len(hacked_tickets) >= 10  # 2 per language
    for r in ransomware_tickets + hacked_tickets:
        assert r["category"] == "security incident"
        assert r["urgency"] == "urgent"
        assert r["queue"] == "security"

    # Every language must contain urgent ransomware & hacked tickets
    for lang in ("english", "hindi", "hinglish", "bangla", "banglish"):
        assert any(r["language"] == lang for r in ransomware_tickets)
        assert any(r["language"] == lang for r in hacked_tickets)

    # Verify idempotent re-seeding adds zero duplicates
    with SessionLocal() as db:
        second_summary = seed_database(db, dataset_path=DATA_PATH, regenerate=False)
        assert second_summary["tickets_added"] == 0
        assert second_summary["users_added"] == 0
        assert second_summary["rules_added"] == 0

        assert db.scalar(select(func.count(Ticket.id))) == 600
        assert db.scalar(select(func.count(Queue.id))) == 6
        assert db.scalar(select(func.count(User.id))) == 4
        assert db.scalar(select(func.count(RoutingRule.id))) >= 15
        assert db.scalar(select(func.count(Message.id))) == 1200


def test_seeded_admin_login_jwt(test_env):
    client, _ = test_env
    res = client.post(
        "/api/auth/login",
        json={"email": "admin@cehpoint.in", "password": "CehpointAdmin#2026"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["role"] == "admin"
