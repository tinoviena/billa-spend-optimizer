from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ReceiptRow(Base):
    __tablename__ = "receipts"
    __table_args__ = (UniqueConstraint("owner_id", "file_sha256", name="uq_receipts_owner_hash"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(255), index=True)
    source_filename: Mapped[str] = mapped_column(String(255))
    file_sha256: Mapped[str] = mapped_column(String(64))
    store_chain: Mapped[str] = mapped_column(String(32), default="BILLA")
    receipt_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    oes_earned: Mapped[int | None] = mapped_column(nullable=True)
    oes_redeemed: Mapped[int | None] = mapped_column(nullable=True)
    rabattsammler_pct: Mapped[int | None] = mapped_column(nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    receipt_level_discounts: Mapped[list[str]] = mapped_column(JSON, default=list)
    vat_breakdown: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    parse_status: Mapped[str] = mapped_column(String(32), default="verified")
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    line_items: Mapped[list["ReceiptLineItemRow"]] = relationship(
        back_populates="receipt",
        cascade="all, delete-orphan",
        order_by="ReceiptLineItemRow.line_index",
    )


class ReceiptLineItemRow(Base):
    __tablename__ = "receipt_line_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    receipt_id: Mapped[str] = mapped_column(
        ForeignKey("receipts.id", ondelete="CASCADE"),
        index=True,
    )
    line_index: Mapped[int] = mapped_column()
    raw_label: Mapped[str] = mapped_column(Text)
    normalized_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_clever: Mapped[bool] = mapped_column(default=False)
    is_immer_clever_price: Mapped[bool] = mapped_column(default=False)
    is_promo_or_sticker: Mapped[bool] = mapped_column(default=False)
    is_discount_excluded: Mapped[bool] = mapped_column(default=False)
    is_deposit: Mapped[bool] = mapped_column(default=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_applied: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    category: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tax_code: Mapped[str | None] = mapped_column(String(1), nullable=True)

    receipt: Mapped[ReceiptRow] = relationship(back_populates="line_items")


class OptimizationReportRow(Base):
    __tablename__ = "optimization_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(255), index=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    total_spend: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    eligible_spend_20pct: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    actual_20pct_savings: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    estimated_missed_savings: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    clever_vs_brand_recommendations: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    oes_progress: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
