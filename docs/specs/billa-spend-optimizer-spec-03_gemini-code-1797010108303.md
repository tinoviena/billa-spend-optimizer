# Spec 03: BILLA & jö Receipt Optimizer — Web App (Microsoft Sign-In + Email Allowlist)

## 1. Goal & Context
Build a clean, responsive web application that talks exclusively to the FastAPI backend (Spec 01). Users sign in via **Microsoft Entra ID ("Sign in with Microsoft")**, and access is strictly restricted to a configured **email allowlist** (`ALLOWED_USER_EMAILS`, containing the owner's email address).

Deployable as an **Azure Container App** (either as a dedicated frontend container or served alongside the backend).

---

## 2. Architecture Choice (Clean & Secure Token Handling)
Choose a clean BFF / SSR or SPA + MSAL architecture:
- **Recommended Stack:** **Next.js (TypeScript, App Router)** with **Auth.js (NextAuth v5) Microsoft Entra ID provider** (or **React + Vite + `@azure/msal-react`**).
  - *Note for Copilot:* Prefer **Next.js + Auth.js (Entra ID provider)** or **MSAL React** so that:
    1. Microsoft Sign-In handles OIDC authorization code flow with PKCE.
    2. An Entra ID access token scoped to the backend API (`api://<backend-client-id>/user_impersonation`) is acquired and forwarded as `Authorization: Bearer <token>` to the FastAPI backend.
    3. Tokens are never logged or exposed unnecessarily.
- **Styling & UI:** Tailwind CSS + clean component primitives (minimalist, data-dense dashboard aesthetic suitable for receipt analytics).

---

## 3. Authentication & Single-User Email Allowlist
Enforce access control at **both** the Web App layer and the Backend API layer:

1. **Web App Gate (`ALLOWED_USER_EMAILS`):**
   - Read comma-separated allowed email addresses from `ALLOWED_USER_EMAILS` (e.g., `martin@example.com`), normalized case-insensitively (`trim().toLowerCase()`).
   - Extract the verified email claim from the Microsoft ID token (`email` or `preferred_username`).
   - If the authenticated Microsoft account's email is **not** in `ALLOWED_USER_EMAILS`:
     - Deny session creation / redirect to an explicit **"Access Denied"** page without leaking internal details.
2. **Backend API Defense-in-Depth (update/align with Spec 01):**
   - Configure the FastAPI backend with the same `ALLOWED_USER_EMAILS` env var so even direct API calls with a valid Entra ID token from another Microsoft account are rejected with `403 Forbidden`.
   - Note: CLI calls using `DefaultAzureCredential` under the user's `az login` session carry the same user identity (`preferred_username` / `upn`), so both CLI and Web App share the exact same `owner_id` (`oid` / `sub`) and data store seamlessly.

---

## 4. Core Web App Pages & Features

### 4.1 Sign-In & Session Header
- Unauthenticated users see a clean landing card with a single **"Sign in with Microsoft"** button.
- Authenticated header displays user display name/email, backend connection status, and **Sign out**.

### 4.2 Dashboard (`/`)
- **Monthly Ös Tracker Card:** Visual progress bar toward `125 Ös (10%)`, `250 Ös (15%)`, and `400 Ös (20%)` for the current calendar month, showing remaining spend needed (at 1 Ö / 2 €) vs. needed with a 10x multiplier coupon.
- **Monthly Spend & Savings KPI Cards:**
  - Total spend (current month / selected period)
  - 20% Rabattsammler eligible vs. excluded spend (`Clever`, `Promo/Sticker`, `Pfand/Excluded`)
  - Estimated missed savings from unbundled purchases or Clever-vs.-Brand threshold breaches.
- **GPA Voucher Helper Widget:** Interactive calculator showing effective net cost when combining GPA voucher discount (~6%) + 20% jö Rabattsammler.

### 4.3 Receipt Upload & History (`/receipts`)
- **Drag-and-Drop PDF Uploader:** Multi-file upload zone sending `multipart/form-data` to `POST /api/v1/receipts/upload`, showing per-file status (`Parsed`, `Duplicate`, `Error`).
- **Receipt Table & Detail Drawer/Page (`/receipts/[id]`):**
  - Filter by month/date range.
  - Line-item table with badges (`Clever`, `20% Eligible`, `Excluded`, `Promo`), quantities, unit prices, and applied discounts.

### 4.4 Optimization & Purchase Planner (`/optimize`)
- Run analysis (`POST /api/v1/optimizations/analyze`) for a chosen month or custom range.
- **Clever vs. Brand Switch List:** Table showing purchased Clever items where a branded equivalent with 20% Rabattsammler beats the Clever price ($p_{\text{clever}} > 0.8 \cdot p_{\text{brand}}$), plus target price ceiling.
- **Shopping Basket Split Planner:** Actionable split recommendation:
  - *Basket A (1× Monthly 20% Großeinkauf):* High-margin / brand items eligible for 20% Rabattsammler.
  - *Basket B (Weekly Staples):* Clever basics, fresh produce, and excluded items (best paired with 10x Ös multiplier coupons).

---

## 5. Configuration & Deployment (Azure Container Apps)
- **Containerization:** Production multi-stage `Dockerfile` running on port `3000` (non-root user).
- **Environment Variables (`.env.example`):**
  - `NEXT_PUBLIC_API_BASE_URL` / `API_BASE_URL`
  - `AZURE_AD_CLIENT_ID`
  - `AZURE_AD_CLIENT_SECRET` (if confidential client / BFF)
  - `AZURE_AD_TENANT_ID` (supports single-tenant or `common` / `consumers` depending on personal vs. work Microsoft account)
  - `API_SCOPE`
  - `ALLOWED_USER_EMAILS`
  - `AUTH_SECRET`
- **Deliverables expected from Copilot:**
  - Complete project structure, `Dockerfile`, `.env.example`, Entra ID App Registration checklist (redirect URIs, exposed API scope, token claims), and unit/component tests.