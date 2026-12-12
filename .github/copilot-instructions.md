# Global Copilot Instructions

- **Language & Typing:** Use Python 3.12+ with full type annotations, Pydantic v2 models, and `Decimal` for all currency/weight/discount math (never `float` for money).
- **Architecture:** Keep HTTP/UI layers thin; place domain rules and invariants in pure, testable modules.
- **Azure Defaults:** Target **Azure Container Apps** (non-root Dockerfiles, `/healthz` probes, env/secret config via `pydantic-settings`) and **Azure AI Foundry** (clean interface/protocol, structured outputs, graceful fallback when unconfigured or unreachable).
- **Security & Privacy:** Enforce user ownership (`owner_id`) and `ALLOWED_USER_EMAILS` checks on protected routes; never log bearer tokens, secrets, or raw PII unnecessarily.
- **Documentation:** Keep `.env.example` updated whenever new environment variables are introduced, and mark tenant-specific Azure/Entra ID placeholders clearly with `TODO`.
