from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from app.domain.models import OptimizationReport, Receipt, ReceiptLineItem

CENT = Decimal("0.01")
TIERS: tuple[tuple[int, int], ...] = ((125, 10), (250, 15), (400, 20))


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def discounted_brand_price(brand_price: Decimal, discount_pct: int = 20) -> Decimal:
    return money(brand_price * (Decimal(100 - discount_pct) / Decimal(100)))


def clever_opportunity(
    clever_items: Iterable[ReceiptLineItem],
    brand_items: Iterable[ReceiptLineItem],
) -> list[dict[str, object]]:
    brands = list(brand_items)
    recommendations: list[dict[str, object]] = []
    for clever in clever_items:
        for brand in brands:
            if clever.normalized_name and brand.normalized_name != clever.normalized_name:
                continue
            brand_unit = brand.line_total / max(brand.quantity, Decimal("1"))
            clever_unit = clever.line_total / max(clever.quantity, Decimal("1"))
            ceiling = discounted_brand_price(brand_unit)
            if clever_unit > ceiling:
                recommendations.append({
                    "clever_item": clever.raw_label,
                    "clever_unit_price": money(clever_unit),
                    "brand_item": brand.raw_label,
                    "brand_unit_price": money(brand_unit),
                    "discounted_brand_unit_price": ceiling,
                    "estimated_saving": money(clever_unit - ceiling),
                })
                break
    return recommendations


def oes_progress(earned: int | None) -> dict[str, int | None]:
    value = earned or 0
    result: dict[str, int | None] = {"earned": value}
    for threshold, pct in TIERS:
        result[f"tier_{pct}_threshold"] = threshold
        result[f"tier_{pct}_remaining"] = max(0, threshold - value)
    return result


def analyze_receipts(
    owner_id: str,
    receipts: Iterable[Receipt],
    period_start: date,
    period_end: date,
) -> OptimizationReport:
    selected = [
        receipt for receipt in receipts
        if receipt.receipt_date is not None and period_start <= receipt.receipt_date <= period_end
    ]
    items = [item for receipt in selected for item in receipt.line_items]
    eligible = [item for item in items if item.eligible_for_20pct]
    total = money(sum((r.total_amount for r in selected), Decimal("0")))
    eligible_spend = money(sum((i.line_total for i in eligible), Decimal("0")))
    actual_savings = money(sum((i.discount_applied for i in items), Decimal("0")))
    clever = [item for item in items if item.is_clever]
    brands = [item for item in items if not item.is_clever and not item.is_discount_excluded]
    recommendations = clever_opportunity(clever, brands)
    missed = money(sum(
        (Decimal(str(item["estimated_saving"])) for item in recommendations),
        Decimal("0"),
    ))
    by_month: dict[tuple[int, int], int] = defaultdict(int)
    for receipt in selected:
        if receipt.receipt_date and receipt.oes_earned:
            by_month[(receipt.receipt_date.year, receipt.receipt_date.month)] += receipt.oes_earned
    earned = sum(by_month.values()) if by_month else None
    return OptimizationReport(
        owner_id=owner_id,
        period_start=period_start,
        period_end=period_end,
        total_spend=total,
        eligible_spend_20pct=eligible_spend,
        actual_20pct_savings=actual_savings,
        estimated_missed_savings=missed,
        clever_vs_brand_recommendations=recommendations,
        oes_progress=oes_progress(earned),
    )
