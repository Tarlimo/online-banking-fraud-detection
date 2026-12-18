"""LEGACY IMPLEMENTATION ('BEFORE' REFACTORING SHOWCASE).

WARNING: This module intentionally demonstrates poor architectural design
(God Function, tight coupling, nested if/elif/else chains, and violations of
SRP, OCP, DIP, and ISP) for side-by-side comparison against the refactored
6-pattern architecture in `app/`.

Anti-patterns demonstrated here:
1. Single Responsibility Principle (SRP) violation:
   `process_transfer()` handles account lookup, access control, fee calculation,
   balance validation, AML limit checks, geo-IP inspection, device/time fraud
   rules, balance mutation, audit logging, SMS sending, email dispatch, and
   SOC ticket creation inside one monolithic function.
2. Open/Closed Principle (OCP) violation:
   Adding a new account type (e.g., SavingsAccount), a new fraud rule (e.g.,
   VelocityCheck), or a new notification channel (e.g., Push/Webhook) requires
   editing the core `if/elif/else` branches of `process_transfer()`.
3. Dependency Inversion Principle (DIP) violation:
   Directly mutates raw dictionaries and hardcodes notification formatting
   with no abstractions or dependency injection.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def process_transfer(
    accounts_db: dict[str, dict[str, Any]],
    sender_id: str,
    receiver_id: str,
    amount: float,
    currency: str,
    ip_address: str,
    geolocation: str,
    is_new_device: bool,
    is_night_time: bool,
    actor_role: str = "CUSTOMER",
    notifications_log: list[str] | None = None,
    audit_log: list[str] | None = None,
) -> dict[str, Any]:
    """Monolithic, tightly coupled transfer processor ('Before' refactoring)."""
    if notifications_log is None:
        notifications_log = []
    if audit_log is None:
        audit_log = []

    now = datetime.now(timezone.utc).isoformat()

    # 1. Hardcoded dictionary lookup
    if sender_id not in accounts_db or receiver_id not in accounts_db:
        return {"status": "ERROR", "reason": "Account not found"}

    sender = accounts_db[sender_id]
    receiver = accounts_db[receiver_id]

    if sender_id == receiver_id:
        return {"status": "ERROR", "reason": "Sender and receiver must be different"}
    if amount <= 0:
        return {"status": "ERROR", "reason": "Amount must be positive"}

    # 2. Inline access control & freeze checks (should be Proxy)
    if actor_role not in ("CUSTOMER", "ADMIN", "SYSTEM"):
        audit_log.append(f"[{now}] DENIED role={actor_role} on {sender_id}")
        notifications_log.append(f"[SOC] Unauthorized role {actor_role} tried transfer")
        return {"status": "BLOCKED", "reason": f"Unauthorized role: {actor_role}"}

    if sender.get("is_frozen", False):
        audit_log.append(f"[{now}] DENIED frozen sender {sender_id}")
        notifications_log.append(f"[SMS] Account {sender_id} is frozen")
        notifications_log.append(f"[EMAIL] Transfer blocked: sender account frozen")
        notifications_log.append(f"[SOC] Attempted transfer from frozen account {sender_id}")
        return {"status": "BLOCKED", "reason": "Sender account is frozen"}

    if receiver.get("is_frozen", False):
        audit_log.append(f"[{now}] DENIED frozen receiver {receiver_id}")
        notifications_log.append(f"[SOC] Attempted transfer to frozen account {receiver_id}")
        return {"status": "BLOCKED", "reason": "Receiver account is frozen"}

    # 3. Hardcoded account-type fee and balance branching (should be Factory Method + Polymorphism)
    acc_type = sender.get("type", "debit")
    fee = 0.0
    if acc_type == "debit":
        fee = 0.0
        if sender["balance"] < amount:
            notifications_log.append(f"[SMS] Insufficient funds on {sender_id}")
            notifications_log.append(f"[EMAIL] Transfer failed: insufficient funds")
            notifications_log.append(f"[SOC] Insufficient funds block on {sender_id}")
            return {"status": "BLOCKED", "reason": "Insufficient funds"}
    elif acc_type == "credit":
        overdraft = sender.get("overdraft_limit", 5000.0)
        if sender["balance"] < amount:
            overdrawn = amount - max(sender["balance"], 0.0)
            fee = round(overdrawn * 0.01, 2)
        if sender["balance"] + overdraft < amount + fee:
            notifications_log.append(f"[SMS] Credit limit exceeded on {sender_id}")
            notifications_log.append(f"[EMAIL] Transfer failed: credit limit exceeded")
            notifications_log.append(f"[SOC] Credit limit block on {sender_id}")
            return {"status": "BLOCKED", "reason": "Credit overdraft limit exceeded"}
    elif acc_type == "multicurrency":
        if sender.get("currency", "USD") != currency:
            fee = round(amount * 0.015, 2)
        if sender["balance"] < amount + fee:
            notifications_log.append(f"[SMS] Insufficient multi-currency funds on {sender_id}")
            notifications_log.append(f"[EMAIL] Transfer failed: insufficient funds")
            notifications_log.append(f"[SOC] Multi-currency insufficient funds on {sender_id}")
            return {"status": "BLOCKED", "reason": "Insufficient funds including FX fee"}
    else:
        return {"status": "ERROR", "reason": f"Unsupported account type: {acc_type}"}

    # 4. Deeply nested fraud rules (should be Chain of Responsibility)
    if amount > 10000.0:
        notifications_log.append(f"[SMS] Blocked: amount ${amount:,.2f} exceeds $10,000 limit")
        notifications_log.append(f"[EMAIL] Security alert: AML threshold exceeded")
        notifications_log.append(f"[SOC] High-priority ticket: amount limit exceeded")
        return {"status": "BLOCKED", "reason": "Amount exceeds $10,000 limit"}
    else:
        geo_lower = geolocation.lower()
        if (
            "high-risk" in geo_lower
            or "tor" in geo_lower
            or "unknown" in geo_lower
            or ip_address.startswith("185.220.")
        ):
            notifications_log.append(f"[SMS] Blocked: suspicious location {geolocation}")
            notifications_log.append(f"[EMAIL] Security alert: high-risk IP {ip_address}")
            notifications_log.append(f"[SOC] High-priority ticket: geo/IP anomaly")
            return {"status": "BLOCKED", "reason": "High-risk geolocation or IP"}
        else:
            if is_new_device and is_night_time and amount >= 500.0:
                notifications_log.append(f"[SMS] Blocked: night transfer from new device")
                notifications_log.append(f"[EMAIL] Security alert: unrecognized device at night")
                notifications_log.append(f"[SOC] High-priority ticket: night/new-device fraud")
                return {
                    "status": "BLOCKED",
                    "reason": "High-value night transfer from unrecognized device",
                }

    # 5. Direct state mutation & hardcoded notification dispatch (should be Observer)
    sender["balance"] = round(sender["balance"] - (amount + fee), 2)
    receiver["balance"] = round(receiver["balance"] + amount, 2)
    audit_log.append(f"[{now}] APPROVED {sender_id} -> {receiver_id} ${amount:,.2f} (fee ${fee:,.2f})")
    notifications_log.append(f"[SMS] Transfer of ${amount:,.2f} {currency} approved")
    notifications_log.append(f"[EMAIL] Receipt: sent ${amount:,.2f} {currency} to {receiver_id}")

    return {
        "status": "APPROVED",
        "amount": amount,
        "fee": fee,
        "sender_balance": sender["balance"],
        "receiver_balance": receiver["balance"],
        "notifications": notifications_log,
        "audit_log": audit_log,
    }
