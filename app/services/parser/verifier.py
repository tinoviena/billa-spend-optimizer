from decimal import Decimal

from app.domain.models import Receipt


def verify_line_sum(receipt: Receipt, tolerance: Decimal = Decimal("0.02")) -> bool:
    calculated = sum(
        (item.line_total + item.discount_applied for item in receipt.line_items),
        Decimal("0"),
    ) + sum(receipt.receipt_level_discounts, Decimal("0"))
    return abs(calculated - receipt.total_amount) <= tolerance


def verify_vat_reconciliation(receipt: Receipt, tolerance: Decimal = Decimal("0.05")) -> bool:
    if not receipt.vat_breakdown:
        return True
    gross_total = sum(
        (entry.gross_amount for entry in receipt.vat_breakdown),
        Decimal("0"),
    )
    return abs(gross_total - receipt.total_amount) <= tolerance


def verify_oes_balance(
    oes_bisher: int | None,
    oes_earned: int | None,
    oes_redeemed: int | None,
    oes_total: int | None,
) -> bool:
    if None in (oes_bisher, oes_earned, oes_redeemed, oes_total):
        return True
    return oes_bisher + oes_earned - oes_redeemed == oes_total
