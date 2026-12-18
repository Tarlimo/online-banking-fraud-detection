"""Module 3: Behavioral Design Patterns (Chain of Responsibility & Observer) — Member 3."""

from app.module3_behavioral.fraud_chain import (
    AmountLimitHandler,
    BalanceCheckHandler,
    DeviceAndTimeHandler,
    FraudContext,
    FraudHandler,
    FraudPipelineResult,
    GeoLocationHandler,
    HandlerStepResult,
    build_default_fraud_pipeline,
)
from app.module3_behavioral.notifications import (
    EmailNotificationObserver,
    Notification,
    NotificationObserver,
    SMSNotificationObserver,
    SecurityTeamObserver,
    TransactionEvent,
    TransactionEventManager,
)

__all__ = [
    "FraudContext",
    "HandlerStepResult",
    "FraudPipelineResult",
    "FraudHandler",
    "BalanceCheckHandler",
    "AmountLimitHandler",
    "GeoLocationHandler",
    "DeviceAndTimeHandler",
    "build_default_fraud_pipeline",
    "TransactionEvent",
    "Notification",
    "NotificationObserver",
    "SMSNotificationObserver",
    "EmailNotificationObserver",
    "SecurityTeamObserver",
    "TransactionEventManager",
]
