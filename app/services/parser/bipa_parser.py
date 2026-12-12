from app.domain.models import Receipt
from app.services.parser.billa_parser import parse_receipt_text


def parse_bipa_receipt_text(
    text: str,
    owner_id: str,
    source_filename: str = "receipt.txt",
    file_sha256: str = "",
) -> Receipt:
    """Parse shared jö fields; BIPA column-specific reassembly remains pending."""
    # TODO: reassemble `STK | Artikel | Preis | Summe` columns before sharing BILLA logic.
    return parse_receipt_text(text, owner_id, source_filename, file_sha256)
