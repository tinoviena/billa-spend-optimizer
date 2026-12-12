---
applyTo: "docs/specs/**,**/Dockerfile,**/docker-compose*.yml,.env*"
---
# Spec & Deployment Rules

- Treat the markdown files in `docs/specs/` as binding requirements; if a spec has ambiguities or cross-spec overlaps (such as `ALLOWED_USER_EMAILS` across Web App and Backend), reconcile them consistently and note any assumptions clearly.
- Ensure every container build uses a multi-stage `Dockerfile`, runs as a non-root user, and exposes clear environment variable documentation in `.env.example`.
