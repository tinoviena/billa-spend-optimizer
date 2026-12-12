---
applyTo: "**/app/**/*.py,**/backend/**/*.py,**/tests/**/*.py"
---
# Backend & Receipt Parser Rules

- Structure the backend into `api/`, `core/`, `domain/`, `services/`, and `db/` layers as specified in Spec 01.
- Handle BILLA and BIPA receipt quirks from Spec 04: multi-page PDFs, QR code noise, split/wrapped `IC` and `CV` tokens, `0.00` voucher lines, quantity/weight lines (`x`, `EUR/kg`, `(N)`, `(B)`, `(PT)`), negative discount/deposit lines (`Preiskorrektur`, `GRATIS AKTION`, `NIMM MEHR`, `EINWEGPFAND`, tax code `D`), and `Mein Ö Guthaben` blocks.
- Run deterministic checksum and Ös-balance verification before marking a receipt `verified`, and trigger Azure AI Foundry fallback only when needed or for cached canonical label normalization.
- Write `pytest` tests covering domain math, edge-case receipt fixtures, and API endpoints with mocked auth and Foundry clients.

