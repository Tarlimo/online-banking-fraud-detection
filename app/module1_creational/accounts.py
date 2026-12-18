"""Domain account abstractions and concrete account types (Module 1 — Member 1).

Demonstrates OOP pillars (Abstraction, Encapsulation, Inheritance, Polymorphism)
and SOLID principles (SRP, OCP, LSP, ISP).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class AccountInterface(ABC):
    """Common contract shared by real Account objects and AccountAccessProxy.

    Having a narrow, well-defined interface satisfies the Interface Segregation
    Principle (ISP) and Liskov Substitution Principle (LSP) so that clients can
    interact with either a real Account or a Proxy transparently.
    """

    @property
    @abstractmethod
    def account_id(self) -> str:
        """Return unique account identifier."""

    @property
    @abstractmethod
    def owner_name(self) -> str:
        """Return account holder full name."""

    @property
    @abstractmethod
    def balance(self) -> float:
        """Return current account balance."""

    @property
    @abstractmethod
    def currency(self) -> str:
        """Return primary ISO currency code (e.g., USD, EUR, KZT)."""

    @property
    @abstractmethod
    def is_frozen(self) -> bool:
        """Return True if the account is currently frozen/blocked."""

    @property
    @abstractmethod
    def account_type(self) -> str:
        """Return human-readable account type identifier."""

    @abstractmethod
    def can_withdraw(self, amount: float, target_currency: str | None = None) -> bool:
        """Return True if the requested amount (plus applicable fees) can be withdrawn."""

    @abstractmethod
    def calculate_fee(self, amount: float, target_currency: str | None = None) -> float:
        """Calculate transaction fee for a withdrawal of the given amount."""

    @abstractmethod
    def withdraw(self, amount: float, target_currency: str | None = None) -> float:
        """Withdraw funds plus applicable fees and return the total deducted amount."""

    @abstractmethod
    def deposit(self, amount: float) -> float:
        """Deposit funds into the account and return the updated balance."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Serialize account state to a JSON-friendly dictionary."""


class Account(AccountInterface, ABC):
    """Abstract base class for all concrete bank accounts."""

    def __init__(
        self,
        account_id: str,
        owner_name: str,
        balance: float = 0.0,
        currency: str = "USD",
        is_frozen: bool = False,
    ) -> None:
        if not account_id or not account_id.strip():
            raise ValueError("Account ID must be a non-empty string.")
        if not owner_name or not owner_name.strip():
            raise ValueError("Owner name must be a non-empty string.")
        if balance < 0 and not self._allows_negative_initial_balance():
            raise ValueError("Initial balance cannot be negative.")

        self._account_id = account_id.strip()
        self._owner_name = owner_name.strip()
        self._balance = round(float(balance), 2)
        self._currency = currency.upper().strip()
        self._is_frozen = bool(is_frozen)

    @staticmethod
    def _allows_negative_initial_balance() -> bool:
        return False

    @property
    def account_id(self) -> str:
        return self._account_id

    @property
    def owner_name(self) -> str:
        return self._owner_name

    @property
    def balance(self) -> float:
        return self._balance

    @property
    def currency(self) -> str:
        return self._currency

    @property
    def is_frozen(self) -> bool:
        return self._is_frozen

    def set_frozen(self, frozen: bool) -> None:
        """Freeze or unfreeze the account."""
        self._is_frozen = bool(frozen)

    def deposit(self, amount: float) -> float:
        if amount <= 0:
            raise ValueError("Deposit amount must be positive.")
        self._balance = round(self._balance + float(amount), 2)
        return self._balance

    def withdraw(self, amount: float, target_currency: str | None = None) -> float:
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive.")
        fee = self.calculate_fee(amount, target_currency)
        total_deduction = round(float(amount) + fee, 2)
        if not self.can_withdraw(amount, target_currency):
            raise ValueError(
                f"Insufficient funds in account {self._account_id} for total deduction ${total_deduction:,.2f}."
            )
        self._balance = round(self._balance - total_deduction, 2)
        return total_deduction

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_id": self._account_id,
            "owner_name": self._owner_name,
            "account_type": self.account_type,
            "balance": self._balance,
            "currency": self._currency,
            "is_frozen": self._is_frozen,
            "status": "FROZEN" if self._is_frozen else "ACTIVE",
        }


class DebitAccount(Account):
    """Standard debit account with no overdraft facility and zero transfer fee."""

    @property
    def account_type(self) -> str:
        return "debit"

    def calculate_fee(self, amount: float, target_currency: str | None = None) -> float:
        return 0.0

    def can_withdraw(self, amount: float, target_currency: str | None = None) -> bool:
        if amount <= 0:
            return False
        return self._balance >= round(float(amount), 2)

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["details"] = "No overdraft | 0% transfer fee"
        return data


class CreditAccount(Account):
    """Credit account supporting an overdraft limit with a 1.0% fee on overdrawn amounts."""

    OVERDRAFT_FEE_RATE: float = 0.01

    def __init__(
        self,
        account_id: str,
        owner_name: str,
        balance: float = 0.0,
        currency: str = "USD",
        overdraft_limit: float = 5000.0,
        is_frozen: bool = False,
    ) -> None:
        if overdraft_limit < 0:
            raise ValueError("Overdraft limit cannot be negative.")
        self._overdraft_limit = round(float(overdraft_limit), 2)
        super().__init__(
            account_id=account_id,
            owner_name=owner_name,
            balance=balance,
            currency=currency,
            is_frozen=is_frozen,
        )

    @property
    def account_type(self) -> str:
        return "credit"

    @property
    def overdraft_limit(self) -> float:
        return self._overdraft_limit

    @property
    def available_credit(self) -> float:
        return round(self._balance + self._overdraft_limit, 2)

    def calculate_fee(self, amount: float, target_currency: str | None = None) -> float:
        if amount <= 0:
            return 0.0
        if self._balance >= amount:
            return 0.0
        overdrawn_portion = float(amount) - max(self._balance, 0.0)
        return round(overdrawn_portion * self.OVERDRAFT_FEE_RATE, 2)

    def can_withdraw(self, amount: float, target_currency: str | None = None) -> bool:
        if amount <= 0:
            return False
        fee = self.calculate_fee(amount, target_currency)
        return (self._balance + self._overdraft_limit) >= round(float(amount) + fee, 2)

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["overdraft_limit"] = self._overdraft_limit
        data["available_funds"] = self.available_credit
        data["details"] = f"Overdraft limit: ${self._overdraft_limit:,.2f} | 1% overdraft fee"
        return data


class MultiCurrencyAccount(Account):
    """Multi-currency account applying a 1.5% conversion fee on cross-currency transfers."""

    CONVERSION_FEE_RATE: float = 0.015
    SUPPORTED_CURRENCIES: tuple[str, ...] = ("USD", "EUR", "KZT", "GBP")

    def __init__(
        self,
        account_id: str,
        owner_name: str,
        balance: float = 0.0,
        currency: str = "USD",
        supported_currencies: list[str] | None = None,
        is_frozen: bool = False,
    ) -> None:
        normalized_currency = currency.upper().strip()
        if normalized_currency not in self.SUPPORTED_CURRENCIES:
            raise ValueError(
                f"Unsupported currency '{normalized_currency}'. "
                f"Supported: {', '.join(self.SUPPORTED_CURRENCIES)}"
            )
        self._supported_currencies = (
            [c.upper() for c in supported_currencies]
            if supported_currencies
            else list(self.SUPPORTED_CURRENCIES)
        )
        super().__init__(
            account_id=account_id,
            owner_name=owner_name,
            balance=balance,
            currency=normalized_currency,
            is_frozen=is_frozen,
        )

    @property
    def account_type(self) -> str:
        return "multicurrency"

    @property
    def supported_currencies(self) -> list[str]:
        return list(self._supported_currencies)

    def calculate_fee(self, amount: float, target_currency: str | None = None) -> float:
        if amount <= 0:
            return 0.0
        if target_currency and target_currency.upper().strip() != self._currency:
            return round(float(amount) * self.CONVERSION_FEE_RATE, 2)
        return 0.0

    def can_withdraw(self, amount: float, target_currency: str | None = None) -> bool:
        if amount <= 0:
            return False
        fee = self.calculate_fee(amount, target_currency)
        return self._balance >= round(float(amount) + fee, 2)

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["supported_currencies"] = self._supported_currencies
        data["details"] = (
            f"Currencies: {', '.join(self._supported_currencies)} | 1.5% FX fee"
        )
        return data
