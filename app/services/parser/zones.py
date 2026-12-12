import re

NOISE = re.compile(r"(QR|www\.billa\.at/umfrage|GROSSE KUND|Playmobil Treuepunkte)", re.I)


def clean_text(text: str) -> str:
    return "\n".join(
        line.replace("\xa0", " ").strip()
        for line in text.splitlines()
        if line.strip() and not NOISE.search(line)
    )


def split_zones(text: str) -> dict[str, str]:
    cleaned = clean_text(text)
    lines = cleaned.splitlines()
    subtotal = next(
        (i for i, line in enumerate(lines) if re.search(r"Zwischensumme|Summe EUR", line, re.I)),
        len(lines),
    )
    payment = next(
        (i for i, line in enumerate(lines[subtotal + 1:], subtotal + 1)
         if re.search(r"Gegeben|MwSt|Re-Nr", line, re.I)),
        len(lines),
    )
    header_end = next((i for i, line in enumerate(lines) if "Datum" in line), 0)
    return {
        "header": "\n".join(lines[:header_end]),
        "items": "\n".join(lines[:subtotal]),
        "discounts": "\n".join(lines[subtotal:payment]),
        "payment": "\n".join(lines[payment:]),
        "footer": cleaned,
    }
