import re
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from app.domain.models import Receipt, ReceiptLineItem, VatBreakdown
from app.services.parser.verifier import (
    verify_line_sum,
    verify_oes_balance,
    verify_vat_reconciliation,
)
from app.services.parser.zones import clean_text

MONEY = r"(-?\d+(?:[.,]\d{1,2}))"


def decimal(value: str) -> Decimal:
    return Decimal(value.replace(",", "."))


def parse_receipt_text(
    text: str,
    owner_id: str,
    source_filename: str = "receipt.txt",
    file_sha256: str = "",
) -> Receipt:
    text = clean_text(text)
    lines = text.splitlines()
    total_matches = list(re.finditer(r"^\s*Summe\b.*?" + MONEY + r"\s*$", text, re.I | re.M))
    total_match = total_matches[-1] if total_matches else re.search(
        r"^\s*Gesamt\b.*?" + MONEY + r"\s*$", text, re.I | re.M
    )
    total = decimal(total_match.group(1)) if total_match else Decimal("0")
    final_sum_index = _line_index(lines, r"^\s*Summe\b")
    subtotal_index = _line_index(lines, r"^\s*Zwischensumme\b")
    item_end = subtotal_index if subtotal_index is not None else final_sum_index
    if item_end is None:
        item_end = len(lines)
    date_match = re.search(r"Datum:\s*(\d{2})[./](\d{2})[./](\d{4})", text, re.I)
    receipt_date = datetime.strptime(".".join(date_match.groups()), "%d.%m.%Y").date() if date_match else None
    store = "BIPA" if re.search(r"\bBIPA\b", text, re.I) else "BILLA"
    earned_match = re.search(r"(?:Jetzt gesammelt|Ös gesammelt|oes gesammelt)\s*:?\s*(\d+)", text, re.I)
    redeemed_match = re.search(
        r"(?:Jetzt eingelöst|Gegeben jö Bonus).*?(-?\d+)\s*(?:Ös|EUR)?", text, re.I
    )
    tier_match = re.search(r"Rabattsammler\s*(\d+)\s*%", text, re.I)
    oes_bisher = _integer(text, r"(?:Ös bisher|oes bisher)\s*:?\s*(\d+)")
    oes_total = _integer(text, r"(?:Ös gesamt|oes gesamt)\s*:?\s*(\d+)")
    vat_breakdown = _parse_vat_breakdown(lines)
    receipt_level_discounts = _parse_receipt_level_discounts(
        lines,
        subtotal_index,
        final_sum_index,
    )
    items: list[ReceiptLineItem] = []
    for line in lines[:item_end]:
        if re.search(
            r"BILLA BON.*0[.,]00|Zwischensumme|Summe|MwSt|Gegeben|Ös bisher|Ös gesamt|"
            r"Rabattsammler|Rabatt|Gutschein|Bon\b|^[BCDGH]\s*:|"
            r"^\s*-?\d+(?:[.,]\d+)?\s*x\s+\d+(?:[.,]\d+)?\s*$|"
            r"^\s*\d+\s*%",
            line,
            re.I,
        ):
            continue
        discount = re.search(
            r"(?:Preiskorrektur|GRATIS AKTION|NIMM MEHR|EINWEGPFAND).*?" + MONEY,
            line,
            re.I,
        )
        if discount and re.search(r"EINWEGPFAND|PFANDARTIKEL", line, re.I):
            amount = decimal(discount.group(1))
            items.append(ReceiptLineItem(
                receipt_id=uuid4(),
                line_index=len(items),
                raw_label=line[: discount.start()].strip(),
                is_discount_excluded=True,
                is_deposit=True,
                line_total=amount,
                tax_code="D",
            ))
            continue
        if discount and items:
            amount = decimal(discount.group(1))
            items[-1].is_promo_or_sticker = True
            items[-1].is_discount_excluded = True
            items[-1].discount_applied += amount
            continue
        amount_match = re.search(MONEY + r"\s*([BCDGH])?\s*$", line, re.I)
        if not amount_match:
            continue
        label = line[: amount_match.start()].strip(" |")
        if not label or re.fullmatch(r"[-\d.,\s]+", label):
            continue
        line_total = decimal(amount_match.group(1))
        quantity = Decimal("1")
        unit_price: Decimal | None = None
        quantity_match = re.search(r"(\d+(?:[.,]\d+)?)\s*x\s*" + MONEY, label, re.I)
        weight_match = re.search(r"(\d+(?:[.,]\d+)?)\s*kg.*?x\s*" + MONEY, line, re.I)
        if quantity_match:
            quantity, unit_price = decimal(quantity_match.group(1)), decimal(quantity_match.group(2))
        elif weight_match:
            quantity, unit_price = decimal(weight_match.group(1)), decimal(weight_match.group(2))
        clever = bool(re.search(r"\bClever\b|\bCV\b", label, re.I))
        deposit = bool(re.search(r"PFAND|EINWEGPFAND", label, re.I)) or amount_match.group(2) == "D"
        excluded = clever or deposit or bool(re.search(r"GUTSCHEIN|LADEBON|PRESSE|BUCH", label, re.I))
        items.append(ReceiptLineItem(
            receipt_id=uuid4(),
            line_index=len(items),
            raw_label=label,
            is_clever=clever,
            is_immer_clever_price=bool(re.search(r"\bIC\b", label, re.I)),
            is_discount_excluded=excluded,
            is_deposit=deposit,
            quantity=quantity,
            unit_price=unit_price,
            line_total=line_total,
            tax_code=amount_match.group(2),
        ))
    receipt = Receipt(
        owner_id=owner_id,
        source_filename=source_filename,
        file_sha256=file_sha256,
        store_chain=store,
        receipt_date=receipt_date,
        total_amount=total,
        oes_earned=int(earned_match.group(1)) if earned_match else None,
        oes_redeemed=abs(int(redeemed_match.group(1))) if redeemed_match else None,
        rabattsammler_pct=int(tier_match.group(1)) if tier_match else None,
        raw_text=text,
        receipt_level_discounts=receipt_level_discounts,
        vat_breakdown=vat_breakdown,
        line_items=items,
    )
    if not verify_line_sum(receipt):
        receipt.parse_status = "needs_ai_repair"
        receipt.warnings.append("Deterministic line-item sum check failed")
    if not verify_vat_reconciliation(receipt):
        receipt.parse_status = "needs_ai_repair"
        receipt.warnings.append(
            "VAT reconciliation check failed"
            if vat_breakdown
            else "VAT breakdown unavailable for deterministic verification"
        )
    if not verify_oes_balance(oes_bisher, receipt.oes_earned, receipt.oes_redeemed, oes_total):
        receipt.warnings.append("Ös balance continuity check failed")
    return receipt


def _integer(text: str, pattern: str) -> int | None:
    match = re.search(pattern, text, re.I)
    return int(match.group(1)) if match else None


def _line_index(lines: list[str], pattern: str) -> int | None:
    compiled = re.compile(pattern, re.I)
    return next((index for index, line in enumerate(lines) if compiled.search(line)), None)


def _parse_receipt_level_discounts(
    lines: list[str],
    subtotal_index: int | None,
    final_sum_index: int | None,
) -> list[Decimal]:
    start = subtotal_index + 1 if subtotal_index is not None else 0
    end = final_sum_index if final_sum_index is not None else len(lines)
    discounts: list[Decimal] = []
    for line in lines[start:end]:
        if re.search(r"^\s*[BCDGH]\s*:", line, re.I):
            continue
        if re.search(r"Preiskorrektur|GRATIS AKTION|NIMM MEHR|EINWEGPFAND|PFANDARTIKEL", line, re.I):
            continue
        if not re.search(r"Rabatt|Gutschein|Bon\b|^\s*\d+\s*%", line, re.I):
            continue
        match = re.search(MONEY + r"\s*$", line)
        if match:
            discounts.append(decimal(match.group(1)))
    return discounts


def _parse_vat_breakdown(lines: list[str]) -> list[VatBreakdown]:
    result: list[VatBreakdown] = []
    for line in lines:
        match = re.search(
            r"\b([BCDGH])\s*:?\s*(\d+(?:[.,]\d+)?)%\s+"
            r"(-?\d+(?:[.,]\d+))\s+(?:=\s*)?(-?\d+(?:[.,]\d+))"
            r"(?:\s+(-?\d+(?:[.,]\d+)))?\s*$",
            line,
            re.I,
        )
        if not match:
            continue
        code = match.group(1).replace(" ", "").upper()
        net_amount = decimal(match.group(3))
        tax_amount = decimal(match.group(4))
        gross_amount = decimal(match.group(5)) if match.group(5) else net_amount + tax_amount
        result.append(VatBreakdown(
            tax_code=code,
            rate=decimal(match.group(2)),
            net_amount=net_amount,
            tax_amount=tax_amount,
            gross_amount=gross_amount,
        ))
    return result
