"""Pydantic request and response schemas for the FastAPI REST layer."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CreateAccountRequest(BaseModel):
    account_type: str = Field(..., pattern="^(debit|credit|multicurrency)$")
    owner_name: str = Field(..., min_length=2, max_length=100)
    initial_balance: float = Field(default=1000.0, ge=0.0)
    currency: str = Field(default="USD", pattern="^(USD|EUR|KZT|GBP)$")
    overdraft_limit: float = Field(default=5000.0, ge=0.0)


class ToggleFreezeRequest(BaseModel):
    frozen: bool
    actor_role: str = Field(default="ADMIN")


class TransferRequest(BaseModel):
    sender_id: str = Field(..., min_length=1)
    receiver_id: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0.0)
    currency: str = Field(default="USD", pattern="^(USD|EUR|KZT|GBP)$")
    ip_address: str = Field(default="192.168.1.10")
    geolocation: str = Field(default="Almaty, KZ")
    is_new_device: bool = Field(default=False)
    is_night_time: bool = Field(default=False)
    actor_role: str = Field(default="CUSTOMER")
    description: str = Field(default="")
