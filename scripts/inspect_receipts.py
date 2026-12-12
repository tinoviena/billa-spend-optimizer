"""Run deterministic parser/checksum checks over a local PDF corpus.

The default output is aggregate-only so receipt labels and raw text are not emitted.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
from decimal import Decimal

from pypdf import PdfReader

from app.services.parser.billa_parser import parse_receipt_text
from app.services.parser.verifier import verify_line_sum, verify_vat_reconciliation


def inspect_pdf(
    path: Path,
    show_negative_lines: bool = False,
    show_parsed_items: bool = False,
    show_discount_lines: bool = False,
) -> dict[str, object]:
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    receipt = parse_receipt_text(text, "local-inspection", path.name, "")
    if show_negative_lines:
        for line in text.splitlines():
            if re.search(r"-\s*\d+[.,]\d{2}", line):
                print(f"{path.name}: {line.strip()}")
    if show_parsed_items:
        for item in receipt.line_items:
            print(
                f"{path.name}: parsed={item.raw_label!r} "
                f"total={item.line_total} discount={item.discount_applied}"
            )
    if show_discount_lines:
        for line in text.splitlines():
            if re.search(r"Rabatt|Gutschein|Bon\b|\d+\s*%", line, re.I):
                print(f"{path.name}: discount={line.strip()}")
    parsed_total = sum(
        (item.line_total + item.discount_applied for item in receipt.line_items),
        Decimal("0"),
    ) + sum(receipt.receipt_level_discounts, Decimal("0"))
    return {
        "filename": path.name,
        "pages": len(reader.pages),
        "store_chain": receipt.store_chain,
        "parse_status": receipt.parse_status,
        "line_items": len(receipt.line_items),
        "receipt_level_discounts": len(receipt.receipt_level_discounts),
        "vat_entries": len(receipt.vat_breakdown),
        "line_sum_ok": verify_line_sum(receipt),
        "vat_ok": verify_vat_reconciliation(receipt),
        "line_sum_delta": parsed_total - receipt.total_amount,
        "total_amount": receipt.total_amount,
        "receipt_level_discount_values": tuple(receipt.receipt_level_discounts),
        "negative_row_shapes": tuple(
            _shape(line) for line in text.splitlines()
            if re.search(r"-\s*\d+[.,]\d{2}", line)
        ),
        "warnings": tuple(receipt.warnings),
    }


def _shape(line: str) -> str:
    return re.sub(r"[A-Za-zÄÖÜäöüß]+", "X", line).replace("\xa0", " ").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="PDF file or directory containing PDFs")
    parser.add_argument("--pattern", default="*.pdf", help="Directory glob, default: *.pdf")
    parser.add_argument("--details", action="store_true", help="Print one sanitized result per PDF")
    parser.add_argument(
        "--show-negative-lines",
        action="store_true",
        help="Print raw negative adjustment lines for local debugging; do not redirect to committed files",
    )
    parser.add_argument(
        "--show-parsed-items",
        action="store_true",
        help="Print parsed item labels and amounts for local debugging",
    )
    parser.add_argument(
        "--show-discount-lines",
        action="store_true",
        help="Print raw discount-like lines for local debugging",
    )
    args = parser.parse_args()

    paths = [args.path] if args.path.is_file() else sorted(args.path.glob(args.pattern))
    results = [
        inspect_pdf(
            path,
            args.show_negative_lines,
            args.show_parsed_items,
            args.show_discount_lines,
        )
        for path in paths
    ]
    if args.details:
        for result in results:
            print(result)
    print(f"files={len(results)}")
    print(f"statuses={dict(Counter(str(result['parse_status']) for result in results))}")
    print(f"line_sum_ok={sum(bool(result['line_sum_ok']) for result in results)}")
    print(f"vat_ok={sum(bool(result['vat_ok']) for result in results)}")
    print(f"stores={dict(Counter(str(result['store_chain']) for result in results))}")


if __name__ == "__main__":
    main()
