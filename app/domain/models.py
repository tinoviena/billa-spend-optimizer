from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class ReceiptLineItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    receipt_id: UUID
    line_index: int
    raw_label: str
    normalized_name: str | None = None
    brand: str | None = None
    is_clever: bool = False
    is_immer_clever_price: bool = False
    is_promo_or_sticker: bool = False
    is_discount_excluded: bool = False
    is_deposit: bool = False
    quantity: Decimal = Decimal("1")
    unit_price: Decimal | None = None
    line_total: Decimal
    discount_applied: Decimal = Decimal("0")
    category: str | None = None
    tax_code: str | None = None

    @property
    def eligible_for_20pct(self) -> bool:
        return not self.is_discount_excluded


class VatBreakdown(BaseModel):
    tax_code: str
    rate: Decimal
    net_amount: Decimal
    tax_amount: Decimal
    gross_amount: Decimal


class Receipt(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    owner_id: str
    source_filename: str
    file_sha256: str
    store_chain: str = "BILLA"
    receipt_date: date | None = None
    total_amount: Decimal = Decimal("0")
    currency: str = "EUR"
    oes_earned: int | None = None
    oes_redeemed: int | None = None
    rabattsammler_pct: int | None = None
    raw_text: str | None = None
    receipt_level_discounts: list[Decimal] = Field(default_factory=list)
    vat_breakdown: list[VatBreakdown] = Field(default_factory=list)
    parse_status: str = "verified"
    warnings: list[str] = Field(default_factory=list)
    line_items: list[ReceiptLineItem] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class OptimizationReport(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    owner_id: str
    period_start: date
    period_end: date
    total_spend: Decimal
    eligible_spend_20pct: Decimal
    actual_20pct_savings: Decimal
    estimated_missed_savings: Decimal
    clever_vs_brand_recommendations: list[dict[str, Any]] = Field(default_factory=list)
    oes_progress: dict[str, int | Decimal | None] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
