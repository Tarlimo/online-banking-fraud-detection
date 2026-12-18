"""Chain of Responsibility pattern for real-time fraud detection (Module 3 — Member 3).

Each FraudHandler evaluates a single fraud/compliance rule (Single Responsibility
Principle) and either forwards the context to the next handler or short-circuits
with a BLOCKED decision. Returns a complete step-by-step trace for UI visualization.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.module1_creational.accounts import AccountInterface
from app.module1_creational.transaction_builder import Transaction


@dataclass
class FraudContext:
    """Payload passed sequentially through the FraudHandler chain."""

    sender_account: AccountInterface
    receiver_account: AccountInterface
    transaction: Transaction


@dataclass
class HandlerStepResult:
    """Audit record produced by a single FraudHandler in the pipeline."""

    handler_name: str
    status: str  # "PASS" or "BLOCKED"
    reason: str
    risk_score: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "handler_name": self.handler_name,
            "status": self.status,
            "reason": self.reason,
            "risk_score": self.risk_score,
        }


@dataclass
class FraudPipelineResult:
    """Aggregated outcome of the full Chain of Responsibility execution."""

    approved: bool
    blocked_by: str | None = None
    block_reason: str | None = None
    total_risk_score: int = 0
    steps: list[HandlerStepResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "approved": self.approved,
            "blocked_by": self.blocked_by,
            "block_reason": self.block_reason,
            "total_risk_score": self.total_risk_score,
            "steps": [step.to_dict() for step in self.steps],
        }


class FraudHandler(ABC):
    """Abstract base handler for the Chain of Responsibility pipeline."""

    def __init__(self) -> None:
        self._next_handler: FraudHandler | None = None

    def set_next(self, handler: FraudHandler) -> FraudHandler:
        """Link the next handler and return it to support fluent chaining."""
        self._next_handler = handler
        return handler

    def handle(
        self,
        context: FraudContext,
        trace: list[HandlerStepResult] | None = None,
    ) -> FraudPipelineResult:
        """Execute this handler's check and delegate to the next handler if passed."""
        steps = trace if trace is not None else []
        step_result = self._evaluate(context)
        steps.append(step_result)

        total_risk = sum(s.risk_score for s in steps)

        if step_result.status == "BLOCKED":
            return FraudPipelineResult(
                approved=False,
                blocked_by=step_result.handler_name,
                block_reason=step_result.reason,
                total_risk_score=total_risk,
                steps=steps,
            )

        if self._next_handler is not None:
            return self._next_handler.handle(context, steps)

        return FraudPipelineResult(
            approved=True,
            blocked_by=None,
            block_reason=None,
            total_risk_score=total_risk,
            steps=steps,
        )

    @abstractmethod
    def _evaluate(self, context: FraudContext) -> HandlerStepResult:
        """Perform this handler's specific fraud/validation check."""


class BalanceCheckHandler(FraudHandler):
    """Step 1: Verifies sufficient funds or overdraft capacity on sender account."""

    def _evaluate(self, context: FraudContext) -> HandlerStepResult:
        sender = context.sender_account
        tx = context.transaction
        fee = sender.calculate_fee(tx.amount, tx.currency)
        total_required = round(tx.amount + fee, 2)

        if sender.can_withdraw(tx.amount, tx.currency):
            return HandlerStepResult(
                handler_name="BalanceCheckHandler",
                status="PASS",
                reason=(
                    f"Sufficient funds verified for ${tx.amount:,.2f} "
                    f"(fee: ${fee:,.2f}, total: ${total_required:,.2f})."
                ),
                risk_score=0,
            )

        return HandlerStepResult(
            handler_name="BalanceCheckHandler",
            status="BLOCKED",
            reason=(
                f"Insufficient funds/overdraft on {sender.account_id}: "
                f"balance ${sender.balance:,.2f}, required ${total_required:,.2f}."
            ),
            risk_score=40,
        )


class AmountLimitHandler(FraudHandler):
    """Step 2: Blocks single transfers exceeding the regulatory/AML threshold."""

    def __init__(self, max_single_transfer: float = 10000.0) -> None:
        super().__init__()
        self._max_single_transfer = float(max_single_transfer)

    @property
    def max_single_transfer(self) -> float:
        return self._max_single_transfer

    def _evaluate(self, context: FraudContext) -> HandlerStepResult:
        amount = context.transaction.amount
        if amount > self._max_single_transfer:
            return HandlerStepResult(
                handler_name="AmountLimitHandler",
                status="BLOCKED",
                reason=(
                    f"Transfer amount ${amount:,.2f} exceeds single-transaction "
                    f"AML limit of ${self._max_single_transfer:,.2f}."
                ),
                risk_score=75,
            )

        risk = 15 if amount >= self._max_single_transfer * 0.7 else 0
        return HandlerStepResult(
            handler_name="AmountLimitHandler",
            status="PASS",
            reason=(
                f"Amount ${amount:,.2f} is within the "
                f"${self._max_single_transfer:,.2f} single-transfer limit."
            ),
            risk_score=risk,
        )


class GeoLocationHandler(FraudHandler):
    """Step 3: Blocks transactions originating from high-risk or anomalous locations."""

    HIGH_RISK_LOCATIONS: frozenset[str] = frozenset(
        {
            "high-risk foreign ip",
            "tor exit node",
            "unknown",
            "offshore proxy",
            "sanctioned region",
            "anonymous vpn",
        }
    )

    HIGH_RISK_IP_PREFIXES: tuple[str, ...] = ("185.220.", "45.155.", "198.51.100.", "203.0.113.")

    def _evaluate(self, context: FraudContext) -> HandlerStepResult:
        geo = context.transaction.geolocation.strip()
        ip = context.transaction.ip_address.strip()
        geo_lower = geo.lower()

        is_high_risk_geo = any(risk in geo_lower for risk in self.HIGH_RISK_LOCATIONS)
        is_high_risk_ip = any(ip.startswith(prefix) for prefix in self.HIGH_RISK_IP_PREFIXES)

        if is_high_risk_geo or is_high_risk_ip:
            return HandlerStepResult(
                handler_name="GeoLocationHandler",
                status="BLOCKED",
                reason=(
                    f"Anomalous/high-risk origin detected: geolocation='{geo}', "
                    f"IP='{ip}'. Cross-border fraud rule triggered."
                ),
                risk_score=85,
            )

        return HandlerStepResult(
            handler_name="GeoLocationHandler",
            status="PASS",
            reason=f"Origin geolocation '{geo}' (IP: {ip}) verified as trusted.",
            risk_score=0,
        )


class DeviceAndTimeHandler(FraudHandler):
    """Step 4: Blocks high-value transfers initiated at night from unrecognized devices."""

    def __init__(self, night_new_device_threshold: float = 500.0) -> None:
        super().__init__()
        self._threshold = float(night_new_device_threshold)

    def _evaluate(self, context: FraudContext) -> HandlerStepResult:
        tx = context.transaction

        if tx.is_new_device and tx.is_night_time and tx.amount >= self._threshold:
            return HandlerStepResult(
                handler_name="DeviceAndTimeHandler",
                status="BLOCKED",
                reason=(
                    f"High-value transfer (${tx.amount:,.2f} >= ${self._threshold:,.2f}) "
                    f"at night (02:00 AM) from unrecognized device '{tx.device_fingerprint}'."
                ),
                risk_score=90,
            )

        if tx.is_new_device and tx.is_night_time:
            return HandlerStepResult(
                handler_name="DeviceAndTimeHandler",
                status="PASS",
                reason=(
                    f"New device at night detected, but amount ${tx.amount:,.2f} is below "
                    f"the ${self._threshold:,.2f} block threshold (flagged for monitoring)."
                ),
                risk_score=35,
            )

        if tx.is_new_device:
            return HandlerStepResult(
                handler_name="DeviceAndTimeHandler",
                status="PASS",
                reason=f"Unrecognized device '{tx.device_fingerprint}' during daytime hours (elevated risk).",
                risk_score=20,
            )

        if tx.is_night_time:
            return HandlerStepResult(
                handler_name="DeviceAndTimeHandler",
                status="PASS",
                reason="Night-time transfer from a recognized trusted device.",
                risk_score=10,
            )

        return HandlerStepResult(
            handler_name="DeviceAndTimeHandler",
            status="PASS",
            reason=f"Recognized device '{tx.device_fingerprint}' during normal operating hours.",
            risk_score=0,
        )


def build_default_fraud_pipeline(
    max_single_transfer: float = 10000.0,
    night_new_device_threshold: float = 500.0,
) -> FraudHandler:
    """Assemble and return the head of the standard 4-stage fraud detection chain."""
    balance_handler = BalanceCheckHandler()
    amount_handler = AmountLimitHandler(max_single_transfer=max_single_transfer)
    geo_handler = GeoLocationHandler()
    device_time_handler = DeviceAndTimeHandler(
        night_new_device_threshold=night_new_device_threshold
    )

    balance_handler.set_next(amount_handler).set_next(geo_handler).set_next(
        device_time_handler
    )
    return balance_handler
