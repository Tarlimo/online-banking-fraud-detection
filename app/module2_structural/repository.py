"""In-memory repositories for accounts and transactions (Module 2 — Member 2)."""

from __future__ import annotations

from app.module1_creational.accounts import Account
from app.module1_creational.transaction_builder import Transaction


class AccountRepository:
    """Clean in-memory persistence store for bank accounts."""

    def __init__(self) -> None:
        self._accounts: dict[str, Account] = {}

    def save(self, account: Account) -> Account:
        self._accounts[account.account_id] = account
        return account

    def get(self, account_id: str) -> Account | None:
        return self._accounts.get(account_id)

    def get_required(self, account_id: str) -> Account:
        account = self._accounts.get(account_id)
        if account is None:
            raise KeyError(f"Account '{account_id}' not found.")
        return account

    def list_all(self) -> list[Account]:
        return list(self._accounts.values())


class TransactionRepository:
    """Clean in-memory persistence store for processed transactions."""

    def __init__(self) -> None:
        self._transactions: list[Transaction] = []

    def save(self, transaction: Transaction) -> Transaction:
        self._transactions.insert(0, transaction)
        return transaction

    def list_all(self) -> list[Transaction]:
        return list(self._transactions)
