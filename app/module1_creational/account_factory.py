"""Factory Method pattern for bank account creation (Module 1 — Member 1).

Decouples account instantiation from client code (Facade / API endpoints) and
ensures that adding a new account product requires only a new AccountFactory
subclass without modifying existing creation logic (Open/Closed Principle).
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any

from app.module1_creational.accounts import (
    Account,
    CreditAccount,
    DebitAccount,
    MultiCurrencyAccount,
)


class AccountFactory(ABC):
    """Abstract Creator defining the Factory Method `create_account`."""

    @abstractmethod
    def create_account(
        self,
        account_id: str,
        owner_name: str,
        initial_balance: float = 0.0,
        currency: str = "USD",
        **kwargs: Any,
    ) -> Account:
        """Factory method overridden by concrete creators to instantiate accounts."""

    def open_account(
        self,
        owner_name: str,
        initial_balance: float = 0.0,
        currency: str = "USD",
        account_id: str | None = None,
        **kwargs: Any,
    ) -> Account:
        """Template workflow that generates a formatted ID and delegates creation."""
        generated_id = account_id or self._generate_account_id()
        return self.create_account(
            account_id=generated_id,
            owner_name=owner_name,
            initial_balance=initial_balance,
            currency=currency,
            **kwargs,
        )

    def _generate_account_id(self) -> str:
        prefix = self._id_prefix()
        return f"{prefix}-{uuid.uuid4().hex[:6].upper()}"

    @abstractmethod
    def _id_prefix(self) -> str:
        """Return account ID prefix for this account family."""


class DebitAccountFactory(AccountFactory):
    """Concrete Creator for standard DebitAccount instances."""

    def _id_prefix(self) -> str:
        return "DEB"

    def create_account(
        self,
        account_id: str,
        owner_name: str,
        initial_balance: float = 0.0,
        currency: str = "USD",
        **kwargs: Any,
    ) -> DebitAccount:
        return DebitAccount(
            account_id=account_id,
            owner_name=owner_name,
            balance=initial_balance,
            currency=currency,
            is_frozen=bool(kwargs.get("is_frozen", False)),
        )


class CreditAccountFactory(AccountFactory):
    """Concrete Creator for CreditAccount instances with configurable overdraft."""

    def _id_prefix(self) -> str:
        return "CRD"

    def create_account(
        self,
        account_id: str,
        owner_name: str,
        initial_balance: float = 0.0,
        currency: str = "USD",
        **kwargs: Any,
    ) -> CreditAccount:
        overdraft_limit = float(kwargs.get("overdraft_limit", 5000.0))
        return CreditAccount(
            account_id=account_id,
            owner_name=owner_name,
            balance=initial_balance,
            currency=currency,
            overdraft_limit=overdraft_limit,
            is_frozen=bool(kwargs.get("is_frozen", False)),
        )


class MultiCurrencyAccountFactory(AccountFactory):
    """Concrete Creator for MultiCurrencyAccount instances."""

    def _id_prefix(self) -> str:
        return "MCY"

    def create_account(
        self,
        account_id: str,
        owner_name: str,
        initial_balance: float = 0.0,
        currency: str = "USD",
        **kwargs: Any,
    ) -> MultiCurrencyAccount:
        supported_currencies = kwargs.get("supported_currencies")
        return MultiCurrencyAccount(
            account_id=account_id,
            owner_name=owner_name,
            balance=initial_balance,
            currency=currency,
            supported_currencies=supported_currencies,
            is_frozen=bool(kwargs.get("is_frozen", False)),
        )


_FACTORY_REGISTRY: dict[str, AccountFactory] = {
    "debit": DebitAccountFactory(),
    "credit": CreditAccountFactory(),
    "multicurrency": MultiCurrencyAccountFactory(),
}


def register_account_factory(account_type: str, factory: AccountFactory) -> None:
    """Register a new AccountFactory implementation at runtime (OCP)."""
    _FACTORY_REGISTRY[account_type.lower().strip()] = factory


def get_account_factory(account_type: str) -> AccountFactory:
    """Resolve the concrete AccountFactory for the requested account type."""
    normalized = account_type.lower().strip()
    factory = _FACTORY_REGISTRY.get(normalized)
    if factory is None:
        supported = ", ".join(sorted(_FACTORY_REGISTRY.keys()))
        raise ValueError(
            f"Unknown account type '{account_type}'. Supported types: {supported}."
        )
    return factory
