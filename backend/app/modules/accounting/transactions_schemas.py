from datetime import date
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.validation import Money, Month, PositiveMoney, Rate, Year


class BankTxCreate(BaseModel):
    tx_type: str  # penerimaan | pembayaran | transfer_antar_rekening
    bank_account_id: str
    amount: PositiveMoney
    tx_date: date | None = None
    counter_account_id: str | None = None
    description: str | None = None


class BankTxOut(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    tx_date: date
    tx_type: str
    bank_account_id: UUID
    counter_account_id: UUID | None
    amount: float
    description: str | None
    reconciled_at: Any | None = None


class PurchaseBillCreate(BaseModel):
    vendor_name: str = Field(max_length=255)
    expense_account_id: str
    amount: PositiveMoney
    ppn_rate: Rate = 0
    entry_date: date | None = None
    due_date: date | None = None
    bill_number: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=500)


class PurchaseBillOut(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    vendor_name: str
    bill_number: str | None
    amount: float
    ppn_rate: float
    ppn_amount: float
    entry_date: date
    due_date: date | None
    status: str
    notes: str | None


class PayBillIn(BaseModel):
    bank_account_id: str


class PeriodIn(BaseModel):
    year: Year
    month: Month


class DisposeAssetIn(BaseModel):
    proceeds: Money = 0


class FixedAssetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    asset_account_id: str
    funding_account_id: str | None = None
    acquisition_date: date | None = None
    cost: PositiveMoney
    useful_life_months: int = Field(default=48, ge=1, le=1200)
    notes: str | None = Field(default=None, max_length=500)


class FixedAssetOut(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    name: str
    acquisition_date: date
    cost: float
    useful_life_months: int
    accumulated_depreciation: float
    monthly_depreciation: float
    book_value: float
    last_depreciated_ym: str | None
    disposed_at: date | None


class APAgingRow(BaseModel):
    bill_id: UUID
    bill_number: str | None
    vendor_name: str
    total_due: float
    due_date: date
    days_overdue: int
    bucket: str  # "1-30" | "31-60" | ">60"
