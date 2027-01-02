# Eldrion Command Center — Production Readiness Assessment

**Date:** 2027-01-02  
**Baseline commit:** `525ea8a` (Checkpoint H)  
**Overall release status:** **READY FOR SINGLE-OWNER SELF-HOSTED USE** · **NOT YET READY FOR LIVE EXTERNAL CUSTOMER PRODUCTION**

---

## 1. Readiness Scorecard

| Domain | Status | Evidence / Notes |
|---|---|---|
| Configuration & Env Validation | **Verified** | `Settings.validate_exposure()` refuses non-loopback `http://`, plaintext `OWNER_PASSWORD`, and missing `OWNER_PASSWORD_HASH`/`SECRETS_KEY`. `.env.example` updated with all 8 previously missing external integration vars (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GMAIL_CLIENT_ID/SECRET`, `MICROSOFT_CLIENT_ID/SECRET`, `GITHUB_TOKEN`, `VERCEL_TOKEN`) plus `POSTGRES_USER`/`POSTGRES_DB`. |
| Authentication & Sessions | **Verified (`password` mode)** | Scrypt password hashing, `__Host-demarly_session` cookie (`Secure`, `HttpOnly`, `SameSite=Lax`, 12h TTL), DB-stored SHA-256 session hashes, CSRF `Origin` checks, atomic IP/global login rate limiting. `AUTH_MODE=jwt` intentionally `501` (not required for single-owner self-host). |
| Tenant & Workspace Isolation | **Verified** | PostgreSQL-verified membership & ownership in `auth.py:_apply_active_workspace()`; composite `(tenant_id, id)` FKs; Personal vs Eldrion HQ isolated across Work, Intelligence, Email, Engineering, Growth, Jobs, and Ops Readiness. |
| OAuth & External Adapters | **Code Verified / Live Blocked** | Atomic `DELETE ... RETURNING` single-use CSRF state, user/tenant/provider binding, 600s expiry, JSON callback body, `check_url()` redirect validation, encrypted refresh-token rotation, `safe_client()` SSRF protection. Live checks remain **`unconfigured`** until founder supplies credentials. |
| Database Migrations & Recovery | **Verified** | All `36` migrations (`0001`–`2600`) apply cleanly on fresh DB; `backup.py` supports native & `docker exec` dump/verify/restore with SHA-256 manifest, path-traversal guards, identifier validation, and `--confirm-overwrite` protection. |
| Deployment & Probes | **Verified (Config)** | `docker compose --profile full config --quiet` valid; pinned container digests; non-root `demarly`/`node` users; `/api/live` (liveness), `/api/ready` (`503` if DB unreachable or migrations pending), `/api/health` (full status). |
| Observability & Ops | **Verified** | Request IDs (`X-Request-Id`), safe JSON 500 handler, DB latency, migration status, tenant-scoped failed-job health, standardized provider readiness (`unconfigured`, `configured_unverified`, `verified`, `degraded`, `disabled`). |
| Live External Connectivity | **Blocked (Founder Creds)** | OpenAI, Anthropic, OpenRouter, Gmail, Outlook, GitHub, Vercel, HTTPS `PUBLIC_API_URL`, `OWNER_PASSWORD_HASH`, and `SECRETS_KEY` are currently `UNSET`. |

---

## 2. Explicit Distinction: Verified vs Unverified
- **Verified offline / against real PostgreSQL + mocks:** Schemas (`0001`–`2600`), RBAC & workspace isolation, founder approval gates, atomic OAuth CSRF & refresh rotation, SSRF/secret redaction, backup/verify/restore on throwaway DBs, frontend build (`29/29` routes) & Vitest (`426/426`), Playwright desktop/mobile E2E (`0` errors).
- **Unverified / Blocked (do NOT claim live):** Live vendor HTTP calls to OpenAI/Anthropic/OpenRouter, real Gmail/Microsoft Graph OAuth & sends, real GitHub/Vercel API calls & deploys, public HTTPS tunnel/reverse proxy, `AUTH_MODE=jwt`, `runtime/managed-agent` VM execution (`@earendil-works/pi-ai` not installed locally), `demarly_preview` upgrade past migration `2200`.

---

## 3. Related Guides
- [ELDRION_DEPLOYMENT_RUNBOOK.md](ELDRION_DEPLOYMENT_RUNBOOK.md)
- [ELDRION_ENVIRONMENT_REFERENCE.md](ELDRION_ENVIRONMENT_REFERENCE.md)
- [ELDRION_BACKUP_AND_RECOVERY.md](ELDRION_BACKUP_AND_RECOVERY.md)
- [ELDRION_SECURITY_OPERATIONS.md](ELDRION_SECURITY_OPERATIONS.md)
- [FREE-HOSTING.md](guides/FREE-HOSTING.md)
