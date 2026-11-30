from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AccountType = Literal["checking", "savings", "credit"]


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    institution: str = Field(default="", max_length=120)
    account_type: AccountType = "checking"
    currency: str = Field(default="USD", min_length=3, max_length=3)


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    institution: str
    account_type: str
    currency: str


class TransactionCreate(BaseModel):
    account_id: int
    posted_at: date
    amount: Decimal = Field(max_digits=12, decimal_places=2)
    merchant: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=500)
    external_id: str | None = Field(default=None, max_length=120)


class ImportRowError(BaseModel):
    row: int
    detail: str


class ImportResult(BaseModel):
    inserted: int
    skipped: int
    errors: list[ImportRowError]


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    posted_at: date
    amount: Decimal
    merchant: str
    description: str
    category: str
    category_source: str
    external_id: str | None
