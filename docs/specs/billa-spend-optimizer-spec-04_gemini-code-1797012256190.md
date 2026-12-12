# Spec 04: BILLA & BIPA jö Receipt PDF Parser & Normalization Pipeline

## 1. Goal & Context
Build a deterministic, high-precision PDF extraction and normalization pipeline (`app/services/parser/`) for digital Austrian **REWE / jö Bonus Club receipt PDFs** (primarily **BILLA**, plus **BIPA** and other jö partners) that feeds the domain model defined in Spec 01.

Because digital jö receipts contain embedded QR code graphics, multi-column text flow, wrapped `IC`/`CV` brand prefixes, standalone quantity/weight lines, negative discount/deposit lines, and a second-page loyalty summary block, the parser MUST use a **2-stage hybrid pipeline**:
1. **Stage 1 — Deterministic Layout & Rule Parser (`pdfplumber` / `pypdf`):** Extracts text with bounding-box / line-ordering awareness, slices the receipt into structured zones, parses line items, validates arithmetic against VAT (`MwSt`) and receipt totals, and extracts exact Ös balances.
2. **Stage 2 — Targeted Azure AI Foundry Enrichment / Fallback:** Invoked only when deterministic validation fails (e.g., line-item sum mismatch > `0.02 EUR`) or to normalize abbreviated product labels (`"Jog.m.d.Ecke Van."` -> `"Müller Joghurt mit der Ecke Vanille"`, brand, category) into canonical product entities for cross-receipt Clever-vs.-Brand matching.

---

## 2. Anatomy of Real BILLA & BIPA jö PDFs (Observed Layout Rules)

### 2.1 Receipt Zones (Top-to-Bottom)
Slice extracted PDF text into 5 explicit zones before parsing items:
1. **Header Zone:**
   - Store chain (`BILLA`, `BILLA PLUS`, `BIPA`), legal entity (`Billa AG`, `Billa Zivkovic OG`, `BIPA Parfumerien Gesellschaft m.b.H.`), branch code (`Filiale: 02201`, `00134`, `02236`, `00122`), address, `ATU...`, `Datum: DD.MM.YYYY`, `Zeit: HH:MM`.
2. **Line-Item Zone:**
   - Starts immediately after the `Datum:` / `Zeit:` header block (or `STK | Artikel | Preis | Summe` on BIPA).
   - Ends at `Zwischensumme EUR` or `Summe EUR`.
   - *Noise to ignore inside this zone:* Zero-value voucher lines (`BILLA BON B 0.00`).
3. **Subtotal & Receipt-Level Discount Zone:**
   - Lines between first `Zwischensumme EUR` and final `Summe EUR` (e.g., `Tiefkühl Rabatt 25% -4.14`, `MONSTER-Rabatt 20% -1.35`, `Iglo Bon 25% -0.59`, `Finish Bon -8.00`, `Kaffee/Tee Rabatt 25% -3.22`, `jö Rabattsammler 20% ...`).
4. **Payment & VAT (`MwSt`) Zone:**
   - `Gegeben jö Bonus 400 Ös 4.00`, `Gegeben MC ...`, card slip (`Kundenbeleg`, `DEBIT MASTERCARD`), and VAT breakdown table (`B: 10.00%`, `C: 20.00%`, `D: nicht steuerbar`, `G: 13.00%`, `H: 4.90%`), plus `Re-Nr:` (e.g., `2201-20261123-03-6185`).
5. **Loyalty & Footer Zone (often Page 2, flanked by QR codes):**
   - Ignore QR code artifacts and survey blocks (`GROSSE KUND: INNENUMFRAGE`, `www.billa.at/umfrage`, `Meine Playmobil Treuepunkte`).
   - Extract multiplier callouts (`Sie haben bei diesem Einkauf 3-fach ös erhalten!`, `15-fach Ös auf Ja! Natürlich erhalten!`, `15-fach Ös auf BILLA BIO erhalten!`).
   - Extract `Mein Ö Guthaben` block:
     - `Mitglieds-Nr` (mask/hash before persisting if configured)
     - `Ös bisher` (`int`)
     - `Jetzt gesammelt` (`int`)
     - `Jetzt eingelöst` (`int`, normalize sign to non-negative integer)
     - `Ös gesamt` (`int`)

---

## 3. Line-Item Parsing Rules (`app/services/parser/billa_parser.py`)

### 3.1 Token & Line Reassembly
PDF text extraction frequently splits a single logical receipt position across 2–4 lines or reorders column fragments. Implement a stateful token buffer that groups lines into logical `RawItemBlock`s:
- **Tax Class Suffixes:** Single trailing letters `B` (10%), `C` (20%), `D` (0% / deposit), `G` (13%), `H` (4.9% / reduced food rate).
- **Clever / Private Label Markers:**
  - `IC` = *Immer-Clever-Preis Artikel* (note: `IC` also appears on some non-Clever everyday low-price items like `IC Ja! Bio Bananen kg` or `IC Monster Ultra White`!).
  - `CV` = *Clever* brand abbreviation (e.g., `CV Tortel. Prosciu.`, `CV Jamon Serrano`, `CV Riffel Chips Salz`).
  - **Classification rule:** Set `is_clever = True` if label contains `Clever` or standalone token `CV` (case-insensitive word boundary). Set `is_immer_clever_price = True` if token `IC` is present.
- **Quantity & Weight Prefixes (appear *above* or inline with item name):**
  - Discrete quantity: `2 x 0.42`, `3 x 1.99`, `4 x 0.25`, `6 x 1.03` -> extract `quantity` and `unit_price`.
  - Weighted produce/deli: `0.318 kg (N) x 2.39 EUR/kg` (optionally preceded by gross/tare lines `0.362 kg (B)` / `0.004 kg (PT)`) -> extract net weight `quantity` (`0.318`) and `unit_price` (`2.39`).
- **Item-Level Negative Discount Lines (attach to immediately preceding item):**
  - `Preiskorrektur 30% -1.03`
  - `GRATIS AKTION -1.33` / `-0.35` / `-2.10`
  - `NIMM MEHR -0.80`
  - Mark parent item `is_promo_or_sticker = True` and accumulate `discount_applied`.
- **Deposit (`Pfand`) Lines:**
  - `PFANDARTIKEL` (`+1.00`, tax `D`) or `EINWEGPFAND` (`-0.25`, `-0.75`, `-2.25`, tax `D`).
  - Mark `is_deposit = True` and `is_discount_excluded = True` (exclude from Ös earning base and 20% Rabattsammler base).

### 3.2 Exclusion Rules for 20% Rabattsammler Eligibility (`is_discount_excluded`)
Compute `eligible_for_20pct` per line item using Austrian BILLA jö Rabattsammler rules:
- **Excluded (`False`):**
  - `is_clever == True` (`Clever` / `CV` items)
  - `is_deposit == True` (`Pfand`, tax class `D`)
  - `is_promo_or_sticker == True` (items with `-25%` / `-30%` / `-50%` `Preiskorrektur`, `GRATIS AKTION`, `NIMM MEHR`, or receipt-level category/brand coupons)
  - Gift cards, top-up vouchers, press/books (`Gutscheine`, `Ladebon`, `Presse/Buch`).
- **Eligible (`True`):** All remaining regular-priced brand and store-brand (`Ja! Natürlich`, `BILLA BIO`, `BILLA`) food/household items.

---

## 4. Built-In Mathematical Self-Verification (Checksum Gate)
Every parsed receipt MUST pass 3 deterministic invariant checks before being marked `parse_status = "verified"`:
1. **Line-Item Sum Check:**
   $$\left| \sum (\text{line\_total} + \text{line\_discounts}) + \sum \text{receipt\_level\_discounts} - \text{summe\_eur} \right| \le 0.02$$
2. **VAT (`MwSt`) Reconciliation Check:**
   - Sum net + VAT amounts across tax codes `B`, `C`, `D`, `G`, `H` and verify alignment with `summe_eur` (within `0.05 EUR` rounding tolerance).
3. **Ös Balance Continuity Check:**
   - Verify `oes_bisher + oes_jetzt_gesammelt - oes_jetzt_eingeloest == oes_gesamt`.
   - Across chronological receipts for the same `mitglieds_nr`, flag warnings if `prev.oes_gesamt != curr.oes_bisher` (missing intermediate receipt).

If Check #1 fails, flag `parse_status = "needs_ai_repair"` and invoke the Azure AI Foundry structured parser fallback on the raw zone text, re-running Check #1 afterward.

---

## 5. Canonical Product Normalization (for Clever vs. 20% Brand Matching)
To detect when a purchased Clever item is beaten by a branded alternative at `0.8 * brand_price`:
- Maintain a `ProductCatalogEntry` table (`canonical_key`, `display_name`, `category`, `is_clever`, `observed_unit_prices`, `comparable_canonical_key`).
- Use Azure AI Foundry batch normalization (cached by `raw_label` so each unique BILLA label is resolved only once!) to map abbreviated receipt labels into clean product keys and link Clever items to their branded equivalents in the user's purchase history (e.g., `CV Riffel Chips Salz` <-> branded chips, `Clever Orangensaft` <-> branded juice, `CV Jamon Serrano` <-> branded Serrano ham, `Clever Kaffee gem.` <-> `Billa Bio Röstkaffee` / branded coffee).

---

## 6. Test Fixtures (`tests/fixtures/receipts/`)
Include anonymized text fixtures modeled directly on real BILLA and BIPA receipts covering all edge cases:
1. `billa_oes_redemption.txt` — Receipt with `Gegeben jö Bonus 400 Ös 4.00`, `IC`/`CV` split lines, weighted produce (`0.318 kg (N) x 2.39 EUR/kg`), and `Ös bisher: 458 | Jetzt gesammelt: 19 | Jetzt eingelöst: -400 | Ös gesamt: 77`.
2. `billa_multiplier_15x.txt` — Receipt with `15-fach Ös auf Ja! Natürlich` + `15-fach Ös auf BILLA BIO`, `BILLA BON B 0.00` noise lines, and multiple receipt-level coupons (`Kelloggs-Rabatt 20%`, `Kaffee/Tee Rabatt 25%`).
3. `billa_deposit_and_promos.txt` — Receipt with negative `EINWEGPFAND -2.25` (tax `D`), `GRATIS AKTION -1.33`, `NIMM MEHR -0.80`, and `Preiskorrektur 30% -1.03`.
4. `bipa_standard.txt` — BIPA receipt layout (`STK | Artikel | Preis | Summe`, `25% PERSIL -3.75`) verifying cross-partner Ös continuity (`Ös bisher: 363 -> +10 -> 373`).

---

## 7. Deliverables Expected from Copilot
- `app/services/parser/zones.py` — Zone splitter and QR/survey noise filter.
- `app/services/parser/billa_parser.py` & `bipa_parser.py` — Deterministic line-item, discount, deposit, VAT, and Ös extractors.
- `app/services/parser/verifier.py` — Checksum and cross-receipt Ös continuity validator.
- `app/services/parser/normalizer.py` — Cached Azure AI Foundry label normalizer & Clever-to-Brand linker.
- `tests/test_receipt_parser.py` — Full `pytest` suite covering all 4 fixture archetypes and invariant checks.