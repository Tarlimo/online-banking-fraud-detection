"""Unit tests for Module 2: Proxy & Facade (Member 2)."""

import pytest

from app.module1_creational.accounts import DebitAccount
from app.module2_structural.account_proxy import (
    AccountAccessDeniedError,
    AccountAccessProxy,
    AuditLogger,
)
from app.module2_structural.banking_facade import BankingFacade


def test_proxy_blocks_frozen_account_and_logs_audit() -> None:
    acc = DebitAccount("DEB-F1", "Frozen User", balance=5000.0, is_frozen=True)
    logger = AuditLogger()
    proxy = AccountAccessProxy(acc, actor_role="CUSTOMER", audit_logger=logger)

    with pytest.raises(AccountAccessDeniedError, match="FROZEN"):
        proxy.withdraw(100.0)

    entries = logger.list_entries()
    assert len(entries) == 1
    assert entries[0].allowed is False
    assert entries[0].operation == "WITHDRAW"
    assert acc.balance == 5000.0


def test_proxy_blocks_unauthorized_role() -> None:
    acc = DebitAccount("DEB-R1", "Regular User", balance=5000.0, is_frozen=False)
    logger = AuditLogger()
    proxy = AccountAccessProxy(acc, actor_role="AUDITOR", audit_logger=logger)

    # Auditor can read balance
    assert proxy.balance == 5000.0

    # Auditor cannot withdraw
    with pytest.raises(AccountAccessDeniedError, match="lacks permission"):
        proxy.withdraw(100.0)

    assert logger.list_entries()[0].allowed is False


def test_facade_executes_normal_transfer_end_to_end() -> None:
    facade = BankingFacade(seed_demo_data=True)
    outcome = facade.execute_transfer(
        sender_id="DEB-1001",
        receiver_id="CRD-2001",
        amount=500.0,
        currency="USD",
        ip_address="192.168.1.10",
        geolocation="Almaty, KZ",
        is_new_device=False,
        is_night_time=False,
    )

    assert outcome.approved is True
    assert outcome.transaction.status == "APPROVED"
    assert len(outcome.fraud_result.steps) == 4
    assert all(s.status == "PASS" for s in outcome.fraud_result.steps)
    # SMS + Email (no SOC ticket on approved transfer)
    assert len(outcome.notifications) == 2
    channels = {n.channel for n in outcome.notifications}
    assert channels == {"SMS", "EMAIL"}


def test_facade_blocks_frozen_account_via_proxy_and_notifies_soc() -> None:
    facade = BankingFacade(seed_demo_data=True)
    outcome = facade.execute_transfer(
        sender_id="DEB-9999",
        receiver_id="DEB-1001",
        amount=200.0,
        currency="USD",
    )

    assert outcome.approved is False
    assert outcome.fraud_result.blocked_by == "AccountAccessProxy"
    assert outcome.transaction.status == "BLOCKED"
    channels = {n.channel for n in outcome.notifications}
    assert channels == {"SMS", "EMAIL", "SECURITY_ALERT"}
