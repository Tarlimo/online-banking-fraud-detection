"""FastAPI application serving the Online Banking & Fraud Detection API and Dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.module2_structural.account_proxy import AccountAccessDeniedError
from app.module2_structural.banking_facade import BankingFacade
from app.schemas import CreateAccountRequest, ToggleFreezeRequest, TransferRequest

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_INDEX = BASE_DIR / "static" / "index.html"


def create_app(facade: BankingFacade | None = None) -> FastAPI:
    """Application factory enabling clean dependency injection for tests."""
    app = FastAPI(
        title="Online Banking & Fraud Detection System",
        description="SFT6212 Software Design Patterns Final Project — 6 GoF Patterns Demo",
        version="1.0.0",
    )
    banking_facade = facade or BankingFacade(seed_demo_data=True)

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        if not STATIC_INDEX.exists():
            raise HTTPException(status_code=404, detail="Dashboard UI not found.")
        return FileResponse(STATIC_INDEX)

    @app.get("/api/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "Online Banking and Fraud Detection System"}

    @app.get("/api/accounts")
    def get_accounts() -> list[dict[str, Any]]:
        return banking_facade.list_accounts()

    @app.post("/api/accounts", status_code=201)
    def create_account(payload: CreateAccountRequest) -> dict[str, Any]:
        try:
            account = banking_facade.create_account(
                account_type=payload.account_type,
                owner_name=payload.owner_name,
                initial_balance=payload.initial_balance,
                currency=payload.currency,
                overdraft_limit=payload.overdraft_limit,
            )
            return account.to_dict()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.patch("/api/accounts/{account_id}/freeze")
    def toggle_freeze(account_id: str, payload: ToggleFreezeRequest) -> dict[str, Any]:
        try:
            account = banking_facade.set_account_frozen(
                account_id=account_id,
                frozen=payload.frozen,
                actor_role=payload.actor_role,
            )
            return account.to_dict()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AccountAccessDeniedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/api/transfers")
    def execute_transfer(payload: TransferRequest) -> dict[str, Any]:
        try:
            outcome = banking_facade.execute_transfer(
                sender_id=payload.sender_id,
                receiver_id=payload.receiver_id,
                amount=payload.amount,
                currency=payload.currency,
                ip_address=payload.ip_address,
                geolocation=payload.geolocation,
                is_new_device=payload.is_new_device,
                is_night_time=payload.is_night_time,
                actor_role=payload.actor_role,
                description=payload.description,
            )
            return outcome.to_dict()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/transactions")
    def get_transactions() -> list[dict[str, Any]]:
        return banking_facade.list_transactions()

    @app.get("/api/notifications")
    def get_notifications() -> list[dict[str, Any]]:
        return banking_facade.list_notifications()

    @app.get("/api/audit-logs")
    def get_audit_logs() -> list[dict[str, Any]]:
        return banking_facade.list_audit_logs()

    return app


app = create_app()
