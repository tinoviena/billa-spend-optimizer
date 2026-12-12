from datetime import date
from decimal import Decimal
from uuid import uuid4

from app.domain.models import Receipt, ReceiptLineItem
from app.domain.optimization import analyze_receipts, discounted_brand_price


def item(label: str, total: str, *, clever: bool = False, name: str = "chips") -> ReceiptLineItem:
    return ReceiptLineItem(
        receipt_id=uuid4(),
        line_index=0,
        raw_label=label,
        normalized_name=name,
        line_total=Decimal(total),
        is_clever=clever,
        is_discount_excluded=clever,
    )


def test_clever_opportunity_uses_twenty_percent_threshold() -> None:
    receipt = Receipt(
        owner_id="u",
        source_filename="x",
        file_sha256="h",
        receipt_date=date(2026, 1, 1),
        total_amount=Decimal("4.40"),
        line_items=[item("Clever chips", "2.00", clever=True), item("Brand chips", "2.40")],
    )
    report = analyze_receipts("u", [receipt], date(2026, 1, 1), date(2026, 1, 31))
    assert discounted_brand_price(Decimal("2.40")) == Decimal("1.92")
    assert report.estimated_missed_savings == Decimal("0.08")


def test_oes_tier_progress_is_capped_at_zero() -> None:
    receipt = Receipt(
        owner_id="u",
        source_filename="x",
        file_sha256="h",
        receipt_date=date(2026, 1, 1),
        total_amount=Decimal("1"),
        oes_earned=450,
    )
    report = analyze_receipts("u", [receipt], date(2026, 1, 1), date(2026, 1, 31))
    assert report.oes_progress["tier_20_remaining"] == 0
