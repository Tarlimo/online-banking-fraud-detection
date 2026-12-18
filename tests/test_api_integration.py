"""FastAPI integration tests and legacy 'Before' implementation parity checks."""

from fastapi.testclient import TestClient

from app.course_demo import create_app
from app.module2_structural.banking_facade import BankingFacade
from legacy.bad_transfer import process_transfer


def test_dashboard_and_api_end_to_end() -> None:
    app = create_app(BankingFacade(seed_demo_data=True))
    client = TestClient(app)

    # Dashboard HTML loads
    res = client.get("/")
    assert res.status_code == 200
    assert "Online Banking" in res.text

    # Initial seeded accounts exist
    accounts = client.get("/api/accounts").json()
    assert len(accounts) == 4

    # Create a new Credit account via Factory Method endpoint
    created = client.post(
        "/api/accounts",
        json={
            "account_type": "credit",
            "owner_name": "Timur Akhmetov",
            "initial_balance": 3000.0,
            "currency": "USD",
            "overdraft_limit": 4000.0,
        },
    )
    assert created.status_code == 201
    new_acc = created.json()
    assert new_acc["account_type"] == "credit"
    assert new_acc["overdraft_limit"] == 4000.0

    # Normal transfer succeeds
    ok_res = client.post(
        "/api/transfers",
        json={
            "sender_id": "DEB-1001",
            "receiver_id": new_acc["account_id"],
            "amount": 500.0,
            "currency": "USD",
            "ip_address": "192.168.1.42",
            "geolocation": "Almaty, KZ",
            "is_new_device": False,
            "is_night_time": False,
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["approved"] is True

    # Fraudulent night + new device transfer is blocked
    fraud_res = client.post(
        "/api/transfers",
        json={
            "sender_id": "DEB-1001",
            "receiver_id": new_acc["account_id"],
            "amount": 1500.0,
            "currency": "USD",
            "ip_address": "192.168.1.42",
            "geolocation": "Almaty, KZ",
            "is_new_device": True,
            "is_night_time": True,
        },
    )
    assert fraud_res.status_code == 200
    fraud_body = fraud_res.json()
    assert fraud_body["approved"] is False
    assert fraud_body["fraud_pipeline"]["blocked_by"] == "DeviceAndTimeHandler"

    # Notifications and audit logs populated
    assert len(client.get("/api/notifications").json()) >= 5
    assert len(client.get("/api/audit-logs").json()) >= 5


def test_legacy_bad_transfer_works_for_before_after_comparison() -> None:
    db = {
        "A1": {"type": "debit", "balance": 5000.0, "currency": "USD", "is_frozen": False},
        "A2": {"type": "debit", "balance": 1000.0, "currency": "USD", "is_frozen": False},
    }
    res_ok = process_transfer(
        accounts_db=db,
        sender_id="A1",
        receiver_id="A2",
        amount=400.0,
        currency="USD",
        ip_address="192.168.1.1",
        geolocation="Almaty, KZ",
        is_new_device=False,
        is_night_time=False,
    )
    assert res_ok["status"] == "APPROVED"
    assert db["A1"]["balance"] == 4600.0

    res_blocked = process_transfer(
        accounts_db=db,
        sender_id="A1",
        receiver_id="A2",
        amount=1200.0,
        currency="USD",
        ip_address="185.220.101.45",
        geolocation="Tor Exit Node",
        is_new_device=False,
        is_night_time=False,
    )
    assert res_blocked["status"] == "BLOCKED"
