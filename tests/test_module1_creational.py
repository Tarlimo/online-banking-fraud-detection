"""Unit tests for Module 1: Factory Method & Builder (Member 1)."""

import pytest

from app.module1_creational.account_factory import (
    CreditAccountFactory,
    DebitAccountFactory,
    MultiCurrencyAccountFactory,
    get_account_factory,
)
from app.module1_creational.accounts import (
    CreditAccount,
    DebitAccount,
    MultiCurrencyAccount,
)
from app.module1_creational.transaction_builder import TransactionBuilder


def test_debit_account_factory_and_rules() -> None:
    factory = get_account_factory("debit")
    assert isinstance(factory, DebitAccountFactory)

    acc = factory.open_account(owner_name="Alice", initial_balance=1000.0, currency="USD")
    assert isinstance(acc, DebitAccount)
    assert acc.account_id.startswith("DEB-")
    assert acc.calculate_fee(500.0) == 0.0
    assert acc.can_withdraw(1000.0) is True
    assert acc.can_withdraw(1000.01) is False

    deducted = acc.withdraw(400.0)
    assert deducted == 400.0
    assert acc.balance == 600.0


def test_credit_account_factory_overdraft_and_fee() -> None:
    factory = get_account_factory("credit")
    assert isinstance(factory, CreditAccountFactory)

    acc = factory.open_account(
        owner_name="Bob",
        initial_balance=500.0,
        currency="USD",
        overdraft_limit=2000.0,
    )
    assert isinstance(acc, CreditAccount)
    assert acc.account_id.startswith("CRD-")
    assert acc.calculate_fee(500.0) == 0.0
    # Overdrawing by 1000 -> 1% fee = 10.00
    assert acc.calculate_fee(1500.0) == 10.0
    assert acc.can_withdraw(1500.0) is True
    assert acc.can_withdraw(2600.0) is False

    deducted = acc.withdraw(1500.0)
    assert deducted == 1510.0
    assert acc.balance == -1010.0


def test_multicurrency_account_factory_fx_fee() -> None:
    factory = get_account_factory("multicurrency")
    assert isinstance(factory, MultiCurrencyAccountFactory)

    acc = factory.open_account(owner_name="Elena", initial_balance=2000.0, currency="EUR")
    assert isinstance(acc, MultiCurrencyAccount)
    assert acc.account_id.startswith("MCY-")
    assert acc.calculate_fee(1000.0, target_currency="EUR") == 0.0
    assert acc.calculate_fee(1000.0, target_currency="USD") == 15.0

    deducted = acc.withdraw(1000.0, target_currency="USD")
    assert deducted == 1015.0
    assert acc.balance == 985.0


def test_unknown_account_type_raises() -> None:
    with pytest.raises(ValueError, match="Unknown account type"):
        get_account_factory("crypto")


def test_transaction_builder_valid_and_invalid() -> None:
    tx = (
        TransactionBuilder()
        .with_accounts("DEB-1001", "CRD-2001")
        .with_amount(750.0, "USD")
        .with_network_context("192.168.1.5", "Almaty, KZ")
        .with_device_context(is_new_device=True, is_night_time=True)
        .with_description("Rent payment")
        .build()
    )
    assert tx.transaction_id.startswith("TXN-")
    assert tx.amount == 750.0
    assert tx.is_new_device is True
    assert tx.is_night_time is True
    assert tx.device_fingerprint.startswith("DEV-UNRECOGNIZED-")
    assert tx.status == "PENDING"

    with pytest.raises(ValueError, match="must be different"):
        TransactionBuilder().with_accounts("DEB-1", "DEB-1").with_amount(100).build()

    with pytest.raises(ValueError, match="strictly greater than zero"):
        TransactionBuilder().with_accounts("DEB-1", "DEB-2").with_amount(-50).build()
