# AGENTS.md — BILLA & jö Spend Optimizer

## Mission & Source of Truth
This repository implements a receipt-ingestion, Ös-loyalty, and Clever-vs.-20%-Rabattsammler optimization system for Austrian BILLA, BIPA, and jö receipts running on **Azure Container Apps** with **Azure AI Foundry** integration.

Always treat `docs/specs/` as the authoritative specification:
- **Spec 01 (`docs/specs/billa-spend-optimizer-spec-01 gemini-code-1797010037121.md`):** FastAPI backend, REST API, Microsoft Entra ID auth, domain rules, and Foundry integration boundary.
- **Spec 02 (`docs/specs/billa-spend-optimizer-spec-02 gemini-code-1797010116816.md`):** Python CLI using `azure-identity` (`DefaultAzureCredential`) for PDF upload, receipt inspection, and optimization runs.
- **Spec 03 (`docs/specs/billa-spend-optimizer-spec-03 gemini-code-1797010108303.md`):** Web application with "Sign in with Microsoft" and strict `ALLOWED_USER_EMAILS` allowlist enforcement.
- **Spec 04 (`docs/specs/billa-spend-optimizer-spec-04 gemini-code-1797012256190.md`):** Deterministic BILLA/BIPA PDF parser, VAT/Ös checksum verification, canonical product normalization, and Foundry repair/enrichment fallback.

## Working Rules for Agents
1. **Plan before editing:** When asked to implement a spec or feature, inspect existing files first, outline the target file tree and contracts, and implement cleanly in vertical slices.
2. **Stay within requested scope:** Do not refactor unrelated modules or invent unrequested infrastructure unless needed for tests or container builds.
3. **Deterministic math over LLM math:** All monetary totals, VAT checks, Ös thresholds (`125`, `250`, `400`), Clever-vs.-20%-brand comparisons (`p_clever > 0.8 * p_brand`), and bundling calculations must be deterministic Python/TypeScript code—never delegated to an LLM.
4. **Fail-safe secrets & auth:** Never hardcode credentials, tenant IDs, client IDs, API keys, or personal emails. Gate any local dev auth bypass strictly behind explicit `false`-by-default settings.
5. **Verify changes:** Add or update unit/integration tests alongside code changes and run the relevant test suite (`pytest`, linters, type checks, or frontend checks) before finishing.
6. **Reuse receipt corpus checks:** Run `PYTHONPATH=. python scripts/inspect_receipts.py <pdf-directory> --details` for local PDF parser investigations. The utility reports parser/checksum aggregates and sanitized per-file metadata without printing receipt text; do not replace it with ad hoc scripts.
7. **Persistence workflow:** Use SQLite for local/tests and PostgreSQL in deployed environments. Apply production schema changes with `alembic upgrade head`; do not rely on application startup table creation in production.

## Recommended Implementation Order
1. Spec 01 + Spec 04 (Backend API, Entra ID auth + email allowlist, domain optimization engine, and BILLA/BIPA PDF parser + fixtures)
2. Spec 02 (CLI with `DefaultAzureCredential` against the backend API)
3. Spec 03 (Web app with Microsoft Sign-In + `ALLOWED_USER_EMAILS` against the same backend API)
