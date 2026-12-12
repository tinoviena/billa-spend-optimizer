# Deferred backend work

- ## November 2026 real-receipt findings
  - [x] [#1](https://github.com/tinoviena/billa-spend-optimizer/issues/1) All 11 November PDFs now pass deterministic line-total reconciliation.
  - [ ] [#2](https://github.com/tinoviena/billa-spend-optimizer/issues/2) Two-page BILLA PDFs repeat/introduce subtotal, payment, and loyalty-summary rows; current item scan counts non-item rows.
  - [ ] [#3](https://github.com/tinoviena/billa-spend-optimizer/issues/3) BILLA product rows use split quantity blocks (`2 x 1.03` followed by the product row) and split `IC`/`CV` prefixes; reassemble statefully before amount parsing.
  - [ ] [#4](https://github.com/tinoviena/billa-spend-optimizer/issues/4) Weighted rows include `(N)`, `(B)`, and `(PT)` tare lines; associate net weight with the following product and ignore gross/tare rows.
  - [ ] [#5](https://github.com/tinoviena/billa-spend-optimizer/issues/5) Action/deposit rows include `Preiskorrektur`, `GRATIS AKTION`, `NIMM MEHR`, and `EINWEGPFAND`; preserve them as separate adjustments/deposit items instead of attaching every negative row to the prior item.
  - [ ] Actual VAT rows use `B: 10.00% ... 34.07 = 3.41` / `C: 20.00% ...`; support the equals separator and distinguish VAT rows from products.
  - [ ] BIPA uses `STK | Artikel | Preis | Summe` columns and a separate coupon row such as `25% ... -3.75`; implement a dedicated column parser.
- [ ] [#6](https://github.com/tinoviena/billa-spend-optimizer/issues/6) Replace the in-memory repository with PostgreSQL/Alembic models and migrations.
- [ ] Add real PDF fixtures for multi-page BILLA/BIPA receipts and test split/wrapped `IC`/`CV` tokens.
- [ ] Implement stateful line reassembly for standalone quantity, `(N)`, `(B)`, `(PT)`, and `EUR/kg` lines.
- [ ] Parse all receipt-level coupon layouts without confusing product labels or payment lines.
- [ ] Complete VAT table parsing for every observed `MwSt` column ordering and tax code `D` (`nicht steuerbar`).
- [ ] Add cross-receipt `Mitglieds-Nr` Ös continuity validation with privacy-safe persistence.
- [ ] Invoke Foundry structured repair only after deterministic checksum failure and cache canonical label normalization.
- [ ] Replace placeholder Foundry adapter transport with the selected Azure AI Foundry SDK/API.
- [ ] Add API pagination, structured error middleware, and production database/config readiness checks.
