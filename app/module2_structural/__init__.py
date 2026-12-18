"""Module 2: Structural Design Patterns (Facade & Proxy) — Member 2."""

from app.module2_structural.account_proxy import (
    AccountAccessDeniedError,
    AccountAccessProxy,
    AuditLogEntry,
    AuditLogger,
)
from app.module2_structural.banking_facade import BankingFacade, TransferOutcome
from app.module2_structural.repository import AccountRepository, TransactionRepository

__all__ = [
    "AccountAccessDeniedError",
    "AccountAccessProxy",
    "AuditLogEntry",
    "AuditLogger",
    "AccountRepository",
    "TransactionRepository",
    "BankingFacade",
    "TransferOutcome",
]
