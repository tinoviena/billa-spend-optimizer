# Spec 01: BILLA & jö Receipt Optimizer — Backend, API & Auth

## 1. Goal & Context
Build a clean, modular Python backend service running on **Azure Container Apps** that ingests digital BILLA / jö receipt PDFs, extracts line items, discount flags, and Ös earned/redeemed, evaluates optimization rules (e.g., Clever vs. Brand under a 20% jö Rabattsammler threshold, GPA voucher / payment context, multi-purchase bundling), and prepares structured data for downstream **Azure AI Foundry** reasoning/forecasting and a frontend/CLI client.

Keep scope strictly to **Backend, REST API, Auth, Data Model, and Azure AI Foundry integration boundary** in this spec.

---

## 2. Target Runtime & Architecture (Azure Container Apps)
- **Runtime:** Python 3.12+ with **FastAPI** and **Uvicorn** (ASGI).
- **Containerization:** Multi-stage `Dockerfile` (non-root user, slim base image, healthcheck endpoint).
- **Hosting:** **Azure Container Apps** (scale-to-zero or min replicas >= 1 depending on latency needs, environment variables via ACA secrets / Key Vault references, Managed Identity preferred where supported).
- **Layered Architecture (strict separation of concerns):**
  - `app/api/` — HTTP routes, request/response schemas (Pydantic v2), auth dependencies, error handlers.
  - `app/core/` — Config (`pydantic-settings`), logging (structured JSON), security/auth utilities.
  - `app/domain/` — Pure business logic & optimization engine (Clever vs. 20% Rabattsammler math, Ös rules, receipt aggregation).
  - `app/services/` — PDF parsing, Azure AI Foundry client adapter, storage/persistence service.
  - `app/db/` — Database models, migrations (Alembic), repository layer (PostgreSQL / Azure Database for PostgreSQL or SQLite for local dev).

---

## 3. Authentication & Authorization
Design auth to be clean, testable locally, and production-ready on Azure:
- **Primary Auth:** **Microsoft Entra ID (OIDC / OAuth 2.0 JWT Bearer token validation)** for user/client requests (`Authorization: Bearer <token>`), validating `aud`, `iss`, and JWKS signature.
- **Local / Dev / Service Fallback (explicitly gated by environment):**
  - Support a `DEV_AUTH_BYPASS=false` flag (must default to `false`; only usable in local development).
  - Optionally support scoped **API Keys** (`X-API-Key`) for automated ingestion scripts/CLI tools, hashed at rest (`SHA-256` / `passlib` or `hmac`), bound to a `user_id` / tenant.
- **Authorization:** Every stored receipt, optimization run, and analytics query is scoped to the authenticated `owner_id` (no cross-user data access).

---

## 4. Core Domain & Data Model (Pydantic + ORM)

### 4.1 Receipt & Line Item Entities
- `Receipt`:
  - `id` (UUID), `owner_id` (str), `source_filename` (str), `file_sha256` (str, deduplication), `store_chain` (str, default `"BILLA"`), `receipt_date` (date), `total_amount` (Decimal), `currency` (str, default `"EUR"`), `oes_earned` (int | None), `oes_redeemed` (int | None), `rabattsammler_pct` (int | None, e.g., `10`, `15`, `20`, `null`), `raw_text` (str | None), `created_at` (datetime).
- `ReceiptLineItem`:
  - `id` (UUID), `receipt_id` (UUID), `line_index` (int), `raw_label` (str), `normalized_name` (str | None), `brand` (str | None), `is_clever` (bool), `is_promo_or_sticker` (bool), `is_discount_excluded` (bool), `quantity` (Decimal), `unit_price` (Decimal | None), `line_total` (Decimal), `discount_applied` (Decimal), `category` (str | None).

### 4.2 Optimization & Forecasting Entities
- `OptimizationReport`:
  - `id` (UUID), `owner_id` (str), `period_start` (date), `period_end` (date), `total_spend` (Decimal), `eligible_spend_20pct` (Decimal), `actual_20pct_savings` (Decimal), `estimated_missed_savings` (Decimal), `clever_vs_brand_recommendations` (list[dict]), `notes` (list[str]), `created_at` (datetime).

---

## 5. REST API Endpoints
Prefix all routes under `/api/v1` (except `/healthz`).

- `GET /healthz` — Liveness/readiness check (no auth required; returns status + DB/config sanity).
- `POST /api/v1/auth/me` or `GET /api/v1/auth/me` — Returns current authenticated principal info & quotas/settings.
- `POST /api/v1/receipts/upload` — Accepts multipart PDF file(s) (`application/pdf`), enforces size limits & MIME/magic-byte check, deduplicates by `file_sha256`, extracts text/structured items, persists receipt, and returns parsed receipt + warnings.
- `GET /api/v1/receipts` — Paginated list of receipts for the current user (filterable by date range).
- `GET /api/v1/receipts/{receipt_id}` — Full receipt details including all parsed line items.
- `DELETE /api/v1/receipts/{receipt_id}` — Deletes a receipt and its line items (owner-checked).
- `POST /api/v1/optimizations/analyze` — Runs deterministic optimization rules + optional Azure AI Foundry enrichment across a selected period or set of receipt IDs; returns actionable findings (e.g., Clever items where brand with 20% Rabattsammler would be cheaper, unbundled purchases reducing 20% impact, Ös monthly threshold progress).
- `GET /api/v1/optimizations/{report_id}` — Retrieves a previously generated optimization report.

---

## 6. Deterministic Optimization Rules (`app/domain/`)
Keep core financial math **deterministic in Python** (never rely on an LLM to do arithmetic):
- **Clever vs. 20% Rabattsammler rule:** If a Clever item costs $p_{\text{clever}}$ and a comparable branded alternative costs $p_{\text{brand}}$, applying a $20\%$ discount yields $0.8 \cdot p_{\text{brand}}$. Flag when $p_{\text{clever}} > 0.8 \cdot p_{\text{brand}}$ (assuming the branded item is eligible for the 20% discount).
- **Ös monthly accumulator:** Track Ös earned per calendar month against Rabattsammler tiers (`125`, `250`, `400` Ös) and highlight how much spend/multiplier gap remains.
- **Bundling impact:** Compare actual single-receipt 20% savings against hypothetical bundled spend on eligible items.

---

## 7. Azure AI Foundry Integration (`app/services/foundry_client.py`)
- Abstract behind a clean interface/protocol (`ReceiptAnalyzerClient`) so tests can mock it without network calls.
- Configure via environment variables:
  - `FOUNDRY_PROJECT_ENDPOINT`
  - `FOUNDRY_MODEL_DEPLOYMENT`
  - `FOUNDRY_API_KEY` (optional if using `DefaultAzureCredential` / Managed Identity)
- Use cases:
  1. Normalize messy/abbreviated BILLA receipt line items (`normalized_name`, `brand`, `category`, `is_clever` / `is_promo_or_sticker` hints) when rule-based/regex parsing is ambiguous.
  2. Generate concise, structured natural-language optimization recommendations and purchase-timing suggestions grounded in the deterministic calculation output.
- Enforce **strict JSON schema output** (Structured Outputs / Pydantic validation) and graceful fallback if Foundry is unreachable or unconfigured.

---

## 8. Configuration, Error Handling & Testing
- **Config:** Centralized `Settings` class using `pydantic-settings`; fail fast on missing critical production secrets.
- **Errors:** Consistent JSON error responses (`{"error": {"code": "...", "message": "...", "details": ...}}`) with proper HTTP status codes (`400`, `401`, `403`, `404`, `409`, `413`, `422`, `502`).
- **Tests (`pytest`):**
  - Unit tests for domain math (Clever vs. 20% threshold, Ös tiers, bundling).
  - Unit tests for PDF parser with sample BILLA/jö text fixtures.
  - API integration tests using `httpx.AsyncClient` / `TestClient` with mocked auth and mocked Foundry client.
- **Deliverables expected from Copilot:**
  - Folder tree (`pyproject.toml`, `Dockerfile`, `app/...`, `tests/...`, `.env.example`).
  - Clean, typed Python code with docstrings and clear `TODO` markers only where tenant-specific Entra ID / Foundry values are plugged in.