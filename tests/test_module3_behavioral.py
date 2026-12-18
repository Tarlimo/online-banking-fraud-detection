"""Unit tests for Module 3: Chain of Responsibility & Observer (Member 3)."""

from app.module1_creational.accounts import DebitAccount
from app.module1_creational.transaction_builder import TransactionBuilder
from app.module3_behavioral.fraud_chain import (
    FraudContext,
    build_default_fraud_pipeline,
)
from app.module3_behavioral.notifications import (
    EmailNotificationObserver,
    SMSNotificationObserver,
    SecurityTeamObserver,
    TransactionEvent,
    TransactionEventManager,
)


def _make_context(
    balance: float = 20000.0,
    amount: float = 1000.0,
    ip: str = "192.168.1.10",
    geo: str = "Almaty, KZ",
    new_device: bool = False,
    night: bool = False,
) -> FraudContext:
    sender = DebitAccount("DEB-A", "Sender", balance=balance)
    receiver = DebitAccount("DEB-B", "Receiver", balance=1000.0)
    tx = (
        TransactionBuilder()
        .with_accounts(sender.account_id, receiver.account_id)
        .with_amount(amount, "USD")
        .with_network_context(ip, geo)
        .with_device_context(new_device, night)
        .build()
    )
    return FraudContext(sender_account=sender, receiver_account=receiver, transaction=tx)


def test_chain_blocks_insufficient_balance_at_step_1() -> None:
    chain = build_default_fraud_pipeline()
    result = chain.handle(_make_context(balance=100.0, amount=500.0))

    assert result.approved is False
    assert result.blocked_by == "BalanceCheckHandler"
    assert len(result.steps) == 1
    assert result.steps[0].status == "BLOCKED"


def test_chain_blocks_amount_limit_at_step_2() -> None:
    chain = build_default_fraud_pipeline(max_single_transfer=10000.0)
    result = chain.handle(_make_context(balance=50000.0, amount=12500.0))

    assert result.approved is False
    assert result.blocked_by == "AmountLimitHandler"
    assert len(result.steps) == 2
    assert result.steps[0].status == "PASS"
    assert result.steps[1].status == "BLOCKED"


def test_chain_blocks_high_risk_geo_at_step_3() -> None:
    chain = build_default_fraud_pipeline()
    result = chain.handle(
        _make_context(ip="185.220.101.45", geo="High-Risk Foreign IP (Tor Exit Node)")
    )

    assert result.approved is False
    assert result.blocked_by == "GeoLocationHandler"
    assert len(result.steps) == 3
    assert result.steps[2].status == "BLOCKED"


def test_chain_blocks_night_new_device_at_step_4() -> None:
    chain = build_default_fraud_pipeline()
    result = chain.handle(_make_context(amount=1200.0, new_device=True, night=True))

    assert result.approved is False
    assert result.blocked_by == "DeviceAndTimeHandler"
    assert len(result.steps) == 4
    assert result.steps[3].status == "BLOCKED"


def test_chain_passes_all_four_handlers_for_clean_transfer() -> None:
    chain = build_default_fraud_pipeline()
    result = chain.handle(_make_context(amount=600.0, new_device=False, night=False))

    assert result.approved is True
    assert result.blocked_by is None
    assert len(result.steps) == 4
    assert all(step.status == "PASS" for step in result.steps)


def test_observer_manager_subscribe_notify_unsubscribe() -> None:
    manager = TransactionEventManager()
    sms = SMSNotificationObserver()
    email = EmailNotificationObserver()
    soc = SecurityTeamObserver()

    manager.subscribe(sms)
    manager.subscribe(email)
    manager.subscribe(soc)

    ctx = _make_context(amount=1500.0)
    blocked_event = TransactionEvent(
        event_type="TRANSACTION_BLOCKED",
        transaction=ctx.transaction,
        sender_owner="Alice",
        receiver_owner="Bob",
        reason="High-risk geolocation",
        risk_score=85,
    )
    notifs = manager.notify(blocked_event)
    assert len(notifs) == 3
    assert {n.channel for n in notifs} == {"SMS", "EMAIL", "SECURITY_ALERT"}

    manager.unsubscribe(email)
    approved_event = TransactionEvent(
        event_type="TRANSACTION_APPROVED",
        transaction=ctx.transaction,
        sender_owner="Alice",
        receiver_owner="Bob",
        reason="Passed",
        risk_score=0,
    )
    notifs_after = manager.notify(approved_event)
    assert len(notifs_after) == 1
    assert notifs_after[0].channel == "SMS"
