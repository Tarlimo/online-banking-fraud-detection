"""Observer pattern for real-time multi-channel notifications (Module 3 — Member 3).

Decouples the core transaction workflow from independent alerting channels
(SMS, Email, Security Operations Center tickets). New notification channels
can be subscribed without modifying BankingFacade or FraudHandler classes (OCP/DIP).
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.module1_creational.transaction_builder import Transaction


@dataclass
class TransactionEvent:
    """Event published by TransactionEventManager when a transfer finishes."""

    event_type: str  # "TRANSACTION_APPROVED" or "TRANSACTION_BLOCKED"
    transaction: Transaction
    sender_owner: str
    receiver_owner: str
    reason: str
    risk_score: int = 0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Notification:
    """Notification record emitted by an observer and displayed in the UI feed."""

    notification_id: str
    channel: str  # "SMS", "EMAIL", "SECURITY_ALERT"
    recipient: str
    severity: str  # "INFO", "WARNING", "CRITICAL"
    title: str
    message: str
    transaction_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "notification_id": self.notification_id,
            "channel": self.channel,
            "recipient": self.recipient,
            "severity": self.severity,
            "title": self.title,
            "message": self.message,
            "transaction_id": self.transaction_id,
            "timestamp": self.timestamp.isoformat(),
        }


class NotificationObserver(ABC):
    """Abstract Observer subscribed to TransactionEventManager."""

    @abstractmethod
    def update(self, event: TransactionEvent) -> Notification | None:
        """React to a TransactionEvent and optionally return a Notification."""


class SMSNotificationObserver(NotificationObserver):
    """Sends instant SMS alerts to the customer for approved or blocked transfers."""

    def update(self, event: TransactionEvent) -> Notification:
        tx = event.transaction
        if event.event_type == "TRANSACTION_APPROVED":
            return Notification(
                notification_id=f"SMS-{uuid.uuid4().hex[:6].upper()}",
                channel="SMS",
                recipient=f"{event.sender_owner} (Mobile)",
                severity="INFO",
                title="SMS Transfer Confirmation",
                message=(
                    f"Transfer {tx.transaction_id} of ${tx.amount:,.2f} {tx.currency} "
                    f"to {event.receiver_owner} succeeded."
                ),
                transaction_id=tx.transaction_id,
                timestamp=event.timestamp,
            )

        return Notification(
            notification_id=f"SMS-{uuid.uuid4().hex[:6].upper()}",
            channel="SMS",
            recipient=f"{event.sender_owner} (Mobile)",
            severity="WARNING",
            title="SMS Fraud Alert — Transfer Blocked",
            message=(
                f"Suspicious transfer {tx.transaction_id} of ${tx.amount:,.2f} {tx.currency} "
                f"was BLOCKED. Reason: {event.reason}"
            ),
            transaction_id=tx.transaction_id,
            timestamp=event.timestamp,
        )


class EmailNotificationObserver(NotificationObserver):
    """Dispatches detailed email receipts or security warning notices."""

    def update(self, event: TransactionEvent) -> Notification:
        tx = event.transaction
        email_addr = f"{event.sender_owner.lower().replace(' ', '.')}@bankmail.example"

        if event.event_type == "TRANSACTION_APPROVED":
            return Notification(
                notification_id=f"EML-{uuid.uuid4().hex[:6].upper()}",
                channel="EMAIL",
                recipient=email_addr,
                severity="INFO",
                title=f"Digital Receipt: {tx.transaction_id}",
                message=(
                    f"Sent ${tx.amount:,.2f} {tx.currency} (Fee: ${tx.fee:,.2f}) "
                    f"from {tx.sender_account_id} to {tx.receiver_account_id} "
                    f"({event.receiver_owner}) via {tx.geolocation}."
                ),
                transaction_id=tx.transaction_id,
                timestamp=event.timestamp,
            )

        return Notification(
            notification_id=f"EML-{uuid.uuid4().hex[:6].upper()}",
            channel="EMAIL",
            recipient=email_addr,
            severity="WARNING",
            title=f"Security Notice: Blocked Transfer {tx.transaction_id}",
            message=(
                f"We blocked a transfer of ${tx.amount:,.2f} {tx.currency} from "
                f"{tx.sender_account_id} (IP: {tx.ip_address}, Geo: {tx.geolocation}). "
                f"Details: {event.reason}"
            ),
            transaction_id=tx.transaction_id,
            timestamp=event.timestamp,
        )


class SecurityTeamObserver(NotificationObserver):
    """Creates high-priority SOC fraud tickets exclusively when a transfer is blocked."""

    def update(self, event: TransactionEvent) -> Notification | None:
        if event.event_type != "TRANSACTION_BLOCKED":
            return None

        tx = event.transaction
        ticket_id = f"SOC-{uuid.uuid4().hex[:6].upper()}"
        return Notification(
            notification_id=ticket_id,
            channel="SECURITY_ALERT",
            recipient="Fraud Operations Center (SOC)",
            severity="CRITICAL",
            title=f"High-Priority Fraud Ticket [{ticket_id}]",
            message=(
                f"Blocked TXN {tx.transaction_id} | Account: {tx.sender_account_id} "
                f"({event.sender_owner}) | Amount: ${tx.amount:,.2f} {tx.currency} | "
                f"Risk Score: {event.risk_score} | IP: {tx.ip_address} | "
                f"Reason: {event.reason}"
            ),
            transaction_id=tx.transaction_id,
            timestamp=event.timestamp,
        )


class TransactionEventManager:
    """Subject / Publisher managing observer subscriptions and event history."""

    def __init__(self) -> None:
        self._observers: list[NotificationObserver] = []
        self._history: list[Notification] = []

    def subscribe(self, observer: NotificationObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: NotificationObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    @property
    def observers(self) -> list[NotificationObserver]:
        return list(self._observers)

    @property
    def history(self) -> list[Notification]:
        return list(self._history)

    def notify(self, event: TransactionEvent) -> list[Notification]:
        """Notify all subscribed observers and record emitted notifications."""
        emitted: list[Notification] = []
        for observer in self._observers:
            notification = observer.update(event)
            if notification is not None:
                emitted.append(notification)
                self._history.insert(0, notification)
        return emitted
