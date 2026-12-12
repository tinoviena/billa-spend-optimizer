---
applyTo: "**/cli/**/*.py,**/*cli*.py,**/*foundry*.py"
---
# CLI & Azure AI Foundry Rules

- Acquire Entra ID access tokens in the CLI using `azure-identity` (`DefaultAzureCredential`) scoped to `API_SCOPE`, with clear error messages when `az login` or credentials are missing.
- Keep CLI commands (`upload`, `receipts`, `analyze`, `whoami`) modular, typed, and friendly to both human terminals (`Rich` tables/progress) and scripts (`--json`, `--dry-run`, clean exit codes).
- Abstract Azure AI Foundry behind a protocol/adapter with strict structured JSON output and safe fallback behavior.
