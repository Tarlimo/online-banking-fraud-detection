"""Facade pattern orchestrating core banking workflows (Module 2 — Member 2).

Provides a single, clean high-level API (`execute_transfer`, `create_account`,
`set_account_frozen`) for the FastAPI layer, hiding the coordination of:
- Factory Method (account instantiation)
- Builder (transaction construction)
- Protection Proxy (RBAC, freeze checks, audit logging)
- Chain of Responsibility (4-stage fraud detection pipeline)
- Observer (multi-channel real-time notifications)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.module1_creational.account_factory import get_account_factory
from app.module1_creational.accounts import Account
from app.module1_creational.transaction_builder import Transaction, TransactionBuilder
from app.module2_structural.account_proxy import (
    AccountAccessDeniedError,
    AccountAccessProxy,
    AuditLogger,
)
from app.module2_structural.repository import AccountRepository, TransactionRepository
from app.module3_behavioral.fraud_chain import (
    FraudContext,
    FraudHandler,
    FraudPipelineResult,
    HandlerStepResult,
    build_default_fraud_pipeline,
)
from app.module3_behavioral.notifications import (
    EmailNotificationObserver,
    Notification,
    SMSNotificationObserver,
    SecurityTeamObserver,
    TransactionEvent,
    TransactionEventManager,
)


@dataclass
class TransferOutcome:
    """Structured result returned by BankingFacade.execute_transfer."""

    approved: bool
    transaction: Transaction
    fraud_result: FraudPipelineResult
    notifications: list[Notification]

    def to_dict(self) -> dict[str, Any]:
        return {
            "approved": self.approved,
            "transaction": self.transaction.to_dict(),
            "fraud_pipeline": self.fraud_result.to_dict(),
            "notifications": [n.to_dict() for n in self.notifications],
        }


class BankingFacade:
    """Unified entry point coordinating all 6 design patterns across the 3 modules."""

    def __init__(
        self,
        account_repo: AccountRepository | None = None,
        transaction_repo: TransactionRepository | None = None,
        audit_logger: AuditLogger | None = None,
        fraud_pipeline: FraudHandler | None = None,
        event_manager: TransactionEventManager | None = None,
        seed_demo_data: bool = True,
    ) -> None:
        self._account_repo = account_repo or AccountRepository()
        self._transaction_repo = transaction_repo or TransactionRepository()
        self._audit_logger = audit_logger or AuditLogger()
        self._fraud_pipeline = fraud_pipeline or build_default_fraud_pipeline()

        if event_manager is not None:
            self._event_manager = event_manager
        else:
            self._event_manager = TransactionEventManager()
            self._event_manager.subscribe(SMSNotificationObserver())
            self._event_manager.subscribe(EmailNotificationObserver())
            self._event_manager.subscribe(SecurityTeamObserver())

        if seed_demo_data:
            self._seed_initial_accounts()

    def _seed_initial_accounts(self) -> None:
        """Populate realistic demo accounts for immediate live demonstration."""
        self.create_account(
            account_type="debit",
            owner_name="Amina Suleimenova",
            initial_balance=15000.0,
            currency="USD",
            account_id="DEB-1001",
        )
        self.create_account(
            account_type="credit",
            owner_name="Daniyar Kassymov",
            initial_balance=2500.0,
            currency="USD",
            overdraft_limit=5000.0,
            account_id="CRD-2001",
        )
        self.create_account(
            account_type="multicurrency",
            owner_name="Elena Petrova",
            initial_balance=18500.0,
            currency="EUR",
            account_id="MCY-3001",
        )
        self.create_account(
            account_type="debit",
            owner_name="Frozen Vault Account",
            initial_balance=9000.0,
            currency="USD",
            is_frozen=True,
            account_id="DEB-9999",
        )

    def create_account(
        self,
        account_type: str,
        owner_name: str,
        initial_balance: float = 0.0,
        currency: str = "USD",
        account_id: str | None = None,
        **kwargs: Any,
    ) -> Account:
        """Create and persist a new account using the Factory Method pattern."""
        factory = get_account_factory(account_type)
        account = factory.open_account(
            owner_name=owner_name,
            initial_balance=initial_balance,
            currency=currency,
            account_id=account_id,
            **kwargs,
        )
        self._account_repo.save(account)
        self._audit_logger.record(
            account_id=account.account_id,
            actor_role="SYSTEM",
            operation="CREATE_ACCOUNT",
            allowed=True,
            reason=f"Created {account.account_type} account for {account.owner_name}.",
            amount=account.balance,
        )
        return account

    def set_account_frozen(
        self,
        account_id: str,
        frozen: bool,
        actor_role: str = "ADMIN",
    ) -> Account:
        """Freeze or unfreeze an account and record an audit log entry."""
        if actor_role.upper().strip() not in {"ADMIN", "SYSTEM"}:
            raise AccountAccessDeniedError(
                f"Role '{actor_role}' is not authorized to change account freeze status."
            )
        account = self._account_repo.get_required(account_id)
        account.set_frozen(frozen)
        action = "FREEZE_ACCOUNT" if frozen else "UNFREEZE_ACCOUNT"
        self._audit_logger.record(
            account_id=account.account_id,
            actor_role=actor_role.upper().strip(),
            operation=action,
            allowed=True,
            reason=f"Account status changed to {'FROZEN' if frozen else 'ACTIVE'}.",
        )
        return account

    def execute_transfer(
        self,
        sender_id: str,
        receiver_id: str,
        amount: float,
        currency: str = "USD",
        ip_address: str = "192.168.1.10",
        geolocation: str = "Almaty, KZ",
        is_new_device: bool = False,
        is_night_time: bool = False,
        actor_role: str = "CUSTOMER",
        description: str = "",
    ) -> TransferOutcome:
        """Execute a complete, fraud-checked, audited, and notified money transfer."""
        sender_real = self._account_repo.get_required(sender_id)
        receiver_real = self._account_repo.get_required(receiver_id)

        sender_proxy = AccountAccessProxy(
            real_account=sender_real,
            actor_role=actor_role,
            audit_logger=self._audit_logger,
        )
        receiver_proxy = AccountAccessProxy(
            real_account=receiver_real,
            actor_role=actor_role,
            audit_logger=self._audit_logger,
        )

        fee = sender_proxy.calculate_fee(amount, currency)

        transaction = (
            TransactionBuilder()
            .with_accounts(sender_id=sender_real.account_id, receiver_id=receiver_real.account_id)
            .with_amount(amount=amount, currency=currency)
            .with_fee(fee)
            .with_network_context(ip_address=ip_address, geolocation=geolocation)
            .with_device_context(is_new_device=is_new_device, is_night_time=is_night_time)
            .with_description(description)
            .build()
        )

        # Step 1: Protection Proxy pre-flight security checks (RBAC & Frozen status)
        try:
            sender_proxy.validate_transfer_access("WITHDRAW", amount)
            receiver_proxy.validate_transfer_access("DEPOSIT", amount)
        except AccountAccessDeniedError as exc:
            transaction.status = "BLOCKED"
            transaction.block_reason = str(exc)
            self._transaction_repo.save(transaction)

            proxy_step = HandlerStepResult(
                handler_name="AccountAccessProxy",
                status="BLOCKED",
                reason=str(exc),
                risk_score=100,
            )
            fraud_result = FraudPipelineResult(
                approved=False,
                blocked_by="AccountAccessProxy",
                block_reason=str(exc),
                total_risk_score=100,
                steps=[proxy_step],
            )
            notifications = self._event_manager.notify(
                TransactionEvent(
                    event_type="TRANSACTION_BLOCKED",
                    transaction=transaction,
                    sender_owner=sender_real.owner_name,
                    receiver_owner=receiver_real.owner_name,
                    reason=str(exc),
                    risk_score=100,
                )
            )
            return TransferOutcome(
                approved=False,
                transaction=transaction,
                fraud_result=fraud_result,
                notifications=notifications,
            )

        # Step 2: Chain of Responsibility Fraud Detection Pipeline
        context = FraudContext(
            sender_account=sender_proxy,
            receiver_account=receiver_proxy,
            transaction=transaction,
        )
        fraud_result = self._fraud_pipeline.handle(context)

        if not fraud_result.approved:
            transaction.status = "BLOCKED"
            transaction.block_reason = fraud_result.block_reason
            self._transaction_repo.save(transaction)

            notifications = self._event_manager.notify(
                TransactionEvent(
                    event_type="TRANSACTION_BLOCKED",
                    transaction=transaction,
                    sender_owner=sender_real.owner_name,
                    receiver_owner=receiver_real.owner_name,
                    reason=fraud_result.block_reason or "Blocked by fraud detection rules.",
                    risk_score=fraud_result.total_risk_score,
                )
            )
            return TransferOutcome(
                approved=False,
                transaction=transaction,
                fraud_result=fraud_result,
                notifications=notifications,
            )

        # Step 3: Execute balance modifications through the Protection Proxy
        sender_proxy.withdraw(amount, target_currency=currency)
        receiver_proxy.deposit(amount)
        transaction.status = "APPROVED"
        self._transaction_repo.save(transaction)

        # Step 4: Notify all Observer subscribers
        notifications = self._event_manager.notify(
            TransactionEvent(
                event_type="TRANSACTION_APPROVED",
                transaction=transaction,
                sender_owner=sender_real.owner_name,
                receiver_owner=receiver_real.owner_name,
                reason="All fraud detection checks passed.",
                risk_score=fraud_result.total_risk_score,
            )
        )
        return TransferOutcome(
            approved=True,
            transaction=transaction,
            fraud_result=fraud_result,
            notifications=notifications,
        )

    def list_accounts(self) -> list[dict[str, Any]]:
        return [acc.to_dict() for acc in self._account_repo.list_all()]

    def list_transactions(self) -> list[dict[str, Any]]:
        return [tx.to_dict() for tx in self._transaction_repo.list_all()]

    def list_notifications(self) -> list[dict[str, Any]]:
        return [n.to_dict() for n in self._event_manager.history]

    def list_audit_logs(self) -> list[dict[str, Any]]:
        return [entry.to_dict() for entry in self._audit_logger.list_entries()]
