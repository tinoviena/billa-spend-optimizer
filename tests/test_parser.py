from decimal import Decimal

from app.services.parser.billa_parser import parse_receipt_text
from app.services.parser.verifier import verify_line_sum, verify_vat_reconciliation
from app.domain.models import Receipt, ReceiptLineItem, VatBreakdown
from uuid import uuid4


def test_parser_extracts_clever_weight_and_oes() -> None:
    receipt = parse_receipt_text(
        "BILLA\nDatum: 01.01.2026\nCV Chips 2.00 C\n"
        "0.318 kg (N) x 2.39 EUR/kg 0.76 B\n"
        "Ös bisher: 100\nJetzt gesammelt: 19\nJetzt eingelöst: -0\n"
        "Ös gesamt: 119\nSumme EUR 2.76",
        "owner",
    )
    assert receipt.store_chain == "BILLA"
    assert receipt.oes_earned == 19
    assert receipt.line_items[0].is_clever is True
    assert receipt.line_items[1].quantity == Decimal("0.318")


def test_parser_attaches_promo_and_excludes_deposit() -> None:
    receipt = parse_receipt_text(
        "Datum: 01.01.2026\nMilk 2.00 C\nGRATIS AKTION -0.50\n"
        "EINWEGPFAND -0.25 D\nSumme EUR 1.25",
        "owner",
    )
    assert receipt.line_items[0].is_promo_or_sticker
    assert receipt.line_items[0].discount_applied == Decimal("-0.50")
    assert receipt.line_items[0].is_discount_excluded


def test_decimal_checks_reconcile_negative_discounts_and_vat() -> None:
    receipt = Receipt(
        owner_id="owner",
        source_filename="receipt.txt",
        file_sha256="hash",
        total_amount=Decimal("10.00"),
        receipt_level_discounts=[Decimal("-1.00")],
        line_items=[ReceiptLineItem(
            receipt_id=uuid4(),
            line_index=0,
            raw_label="Brand item",
            line_total=Decimal("11.00"),
        )],
        vat_breakdown=[VatBreakdown(
            tax_code="C",
            rate=Decimal("20.00"),
            net_amount=Decimal("8.3333"),
            tax_amount=Decimal("1.6667"),
            gross_amount=Decimal("10.00"),
        )],
    )
    assert verify_line_sum(receipt)
    assert verify_vat_reconciliation(receipt)


def test_parser_extracts_vat_table_and_marks_mismatch() -> None:
    receipt = parse_receipt_text(
        "BILLA\nDatum: 01.01.2026\nMilk 10.00 C\n"
        "C: 20.00% 8.3333 1.6667 10.00\nSumme EUR 10.00",
        "owner",
    )
    assert receipt.vat_breakdown[0].gross_amount == Decimal("10.00")
    assert receipt.parse_status == "verified"

    invalid = parse_receipt_text(
        "BILLA\nDatum: 01.01.2026\nMilk 10.00 C\n"
        "C: 20.00% 7.50 1.50 9.00\nSumme EUR 10.00",
        "owner",
    )
    assert invalid.parse_status == "needs_ai_repair"
    assert "VAT reconciliation check failed" in invalid.warnings


def test_billa_subtotal_is_not_final_total_and_receipt_discount_is_counted() -> None:
    receipt = parse_receipt_text(
        "BILLA\nDatum: 21.11.2026\n"
        "Item A 4.79 B\nItem B 2.29 H\n"
        "Zwischensumme EUR 7.08\n"
        "Tiefkühl Rabatt 25% -1.00\n"
        "Summe EUR 6.08\n"
        "B: 10.00% 5.00 = 0.50\n"
        "C: 20.00% 4.65 = 0.93",
        "owner",
    )
    assert receipt.total_amount == Decimal("6.08")
    assert receipt.receipt_level_discounts == [Decimal("-1.00")]
    assert receipt.parse_status == "needs_ai_repair"
    assert "Deterministic line-item sum check failed" not in receipt.warnings


def test_bipa_coupon_before_sum_is_receipt_level_discount() -> None:
    receipt = parse_receipt_text(
        "BIPA\nDatum: 14.11.2026\n"
        "1 Shampoo 5.79 5.79 B\n"
        "1 Soap 3.89 3.89 B\n"
        "25% PERSIL -3.75 -3.75\n"
        "Summe EUR 5.93",
        "owner",
    )
    assert receipt.receipt_level_discounts == [Decimal("-3.75")]
    assert receipt.total_amount == Decimal("5.93")


def test_nbsp_action_rows_attach_and_standalone_quantity_rows_are_ignored() -> None:
    receipt = parse_receipt_text(
        "BILLA\nDatum: 01.01.2026\n"
        "Item 3.99 B\nGRATIS\u00a0AKTION\u00a0\u00a0B\u00a0\u00a0-1.33\n"
        "-3 x 0.25\nEINWEGPFAND\u00a0\u00a0D\u00a0\u00a0-0.75\n"
        "Summe EUR 1.91",
        "owner",
    )
    assert len(receipt.line_items) == 2
    assert receipt.line_items[0].discount_applied == Decimal("-1.33")
    assert receipt.line_items[1].is_deposit
    assert receipt.line_items[1].line_total == Decimal("-0.75")
    assert receipt.parse_status == "verified"


def test_percent_in_product_label_is_not_receipt_discount() -> None:
    receipt = parse_receipt_text(
        "BILLA\nDatum: 01.01.2026\n"
        "IC CV Jogh. grie. Art 2% H 3.23\n"
        "Summe EUR 3.23",
        "owner",
    )
    assert receipt.receipt_level_discounts == []
    assert receipt.parse_status == "verified"
