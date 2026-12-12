# Spec 02: BILLA & jö Receipt Optimizer — CLI Client (`DefaultAzureCredential`)

## 1. Goal & Context
Build a clean, cross-platform Python CLI tool (`joe-opt` / `billa-opt`) to batch-upload digital BILLA / jö receipt PDFs from a local folder to the FastAPI backend (Spec 01) and optionally trigger or inspect optimization reports directly from the terminal.

Authentication against the backend API MUST use **`azure-identity` (`DefaultAzureCredential`)** so the user can authenticate seamlessly via `az login` locally (or Managed Identity / Workload Identity in CI/automation) without managing static API keys.

---

## 2. Tech Stack & Packaging
- **Language / Runtime:** Python 3.12+
- **CLI Framework:** **Typer** (with **Rich** for clean terminal tables, progress bars, and formatted currency output).
- **HTTP Client:** **httpx** (with retries/timeouts).
- **Azure Auth:** `azure-identity` (`DefaultAzureCredential`).
- **Config:** `pydantic-settings` + optional `~/.config/billa-opt/config.toml` or `.env` overrides.
- **Packaging:** Defined as a console script entry point in `pyproject.toml` (`billa-opt = "billa_opt_cli.main:app"`), installable via `uv tool install .` or `pipx install .`.

---

## 3. Authentication Flow (`DefaultAzureCredential`)
- Acquire an Entra ID access token for the backend API scope configured via `API_SCOPE` (e.g., `api://<backend-app-client-id>/.default` or `api://<backend-app-client-id>/user_impersonation`).
- Token acquisition must:
  - Use `DefaultAzureCredential(exclude_interactive_browser_credential=False)` so `az login` works out of the box, with interactive browser fallback if needed.
  - Cache/refresh tokens cleanly per CLI run.
  - Fail with a clear, actionable message if `az login` / credentials are missing or the audience/scope is misconfigured.
- Attach `Authorization: Bearer <access_token>` to all backend API requests.

---

## 4. CLI Commands & UX

### 4.1 `billa-opt upload <path>`
- Accepts a single `.pdf` file or a directory path (with `--recursive` / `-r` flag, default `false`).
- Client-side pre-checks before upload:
  - Verify `.pdf` extension and non-empty file.
  - Compute local `SHA-256` hash to optionally skip already-uploaded files if `--skip-existing` is passed (or handle `409 Conflict` / duplicate response from backend gracefully).
- Displays a Rich progress bar during batch upload and prints a summary table at the end:
  - Uploaded (`created`), Duplicate (`skipped`), Failed (`error` + reason), Total EUR parsed, Total Ös parsed.
- Flags:
  - `--recursive` / `-r`
  - `--dry-run` (lists matching PDFs and hashes without uploading)
  - `--json` (machine-readable output)

### 4.2 `billa-opt receipts list` & `billa-opt receipts show <receipt_id>`
- Lists recent uploaded receipts (`--from`, `--to`, `--limit`) in a formatted Rich table (Date, Store, Total EUR, Ös Earned, 20% Rabattsammler flag).
- `show <receipt_id>` prints line-item breakdown (highlighting `Clever`, `Promo/Sticker`, `Excluded`, and net discount applied).

### 4.3 `billa-opt analyze`
- Triggers `POST /api/v1/optimizations/analyze` for a given month (`--month 2026-01`) or date range (`--from`, `--to`).
- Renders:
  1. Monthly Ös progress toward `125` (10%), `250` (15%), and `400` (20%) Rabattsammler thresholds.
  2. Eligible vs. non-eligible spend breakdown.
  3. **Clever vs. 20% Brand Opportunity Table:** Items where switching to a comparable brand under a 20% Rabattsammler would beat the Clever price ($p_{\text{clever}} > 0.8 \cdot p_{\text{brand}}$).
  4. AI Foundry summary recommendations (if enabled on backend).

### 4.4 `billa-opt whoami`
- Calls `GET /api/v1/auth/me` to verify Entra ID token acquisition, audience validation, and backend connectivity.

---

## 5. Configuration & Error Handling
- Required environment variables (via `.env` or shell):
  - `API_BASE_URL` (e.g., `https://<aca-backend-url>`)
  - `API_SCOPE` (e.g., `api://<client-id>/user_impersonation`)
- Clean exit codes (`0` success, `1` runtime/API error, `2` auth error, `3` validation/input error).
- Unit tests (`pytest`) mocking `DefaultAzureCredential` and `httpx` responses.