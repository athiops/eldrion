# Eldrion Command Center — Checkpoint K Private Staging Activation Report

**Date:** 2027-01-02  
**Base commit:** `945fb362417480b3d03d0a6cd58c5a8dd350de00` (`main` == `origin/main`)  
**Scope:** Private staging preparation, read-only provider verification audit, Cloudflare `OPTIONAL_SETTINGS` pass-through parity, `demarly_preview` migration plan (read-only — **not executed**), and minor desktop/mobile UX polish. No public deployment, no emails sent, no prospects contacted, no paid external actions, and no `.env` files committed.

---

## 1. Staging Activation Status

**Status: `PREPARED & OFFLINE-VERIFIED — AWAITING FOUNDER CREDENTIALS` (not yet live-activated).**

No `.env`, `api/.env`, `web/.env.local`, or `deploy/cloudflare/.dev.vars` files exist, and all 19 checked environment variables are currently `UNSET`. Per policy, zero credentials were invented and no secret values were logged.

### Verified Staging Startup Rules (`Settings.validate_exposure()`)
| Case | Expected | Actual |
|---|---|---|
| `http://staging.example.com` (non-loopback HTTP) | Reject | Rejected (`PUBLIC_API_URL requires HTTPS for non-loopback URLs.`) |
| `AUTH_MODE=local` on public origin | Reject | Rejected (`requires AUTH_MODE=password, OWNER_PASSWORD_HASH and SECRETS_KEY`) |
| Plaintext `OWNER_PASSWORD` on public origin | Reject | Rejected (`Public URLs require OWNER_PASSWORD_HASH. Unset plaintext OWNER_PASSWORD.`) |
| HTTPS `AUTH_MODE=password` + hash + `SECRETS_KEY` + `ALLOW_LOCAL_AGENT_URLS=false` | Accept | Accepted |

---

## 2. Credentials Still Missing (Names Only)

### Required for Private Staging
- `AUTH_MODE` (`password`)
- `OWNER_PASSWORD_HASH` (scrypt hash, single-quoted in `.env`, generated via `uv run --project api python -m demarly.scripts.init_env`)
- `SECRETS_KEY` (Fernet key; back up offline separately from DB dumps)
- `POSTGRES_PASSWORD` (strong URL-safe password before initializing any new DB volume)
- `ELDRION_PUBLIC_URL`, `PUBLIC_API_URL`, `PUBLIC_WEB_URL` (HTTPS origin, no trailing slash)

### Optional Provider Credentials (by Integration)
| Integration | Env Vars | Status |
|---|---|---|
| **OpenAI** | `OPENAI_API_KEY` | `UNSET` (unconfigured) |
| **Anthropic** | `ANTHROPIC_API_KEY` | `UNSET` (unconfigured) |
| **OpenRouter** | `OPENROUTER_API_KEY` | `UNSET` (unconfigured) |
| **OpenAI-compatible router / local Ollama** | `ROUTER_MODEL_BASE_URL`, `ROUTER_MODEL_API_KEY`, `ROUTER_MODEL` | `UNSET` (unconfigured) |
| **Embeddings** | `EMBEDDINGS_BASE_URL`, `EMBEDDINGS_API_KEY`, `EMBEDDINGS_MODEL` | `UNSET` (unconfigured) |
| **Gmail OAuth** | `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` (requires HTTPS callback) | `UNSET` (unconfigured) |
| **Microsoft Graph OAuth** | `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET` (requires HTTPS callback) | `UNSET` (unconfigured) |
| **GitHub** | `GITHUB_TOKEN` | `UNSET` (unconfigured) |
| **Vercel** | `VERCEL_TOKEN` (`trigger_vercel_deployment()` remains unmounted) | `UNSET` (unconfigured) |
| **Composio** | `COMPOSIO_API_KEY` | `UNSET` (offline fake provider fallback) |
| **Cloudflare Tunnel / Browser / R2** | `CLOUDFLARE_TUNNEL_TOKEN`, `DOORBELL_CF_ACCOUNT_ID`, `DOORBELL_CF_API_TOKEN`, `R2_*` | `UNSET` |

---

## 3. Read-Only Provider Verification Evidence

- **`api/demarly/features/executives/llm_executor.py` (`test_provider_connection`):**
  - Returns `ok: False, status: "unconfigured"` when endpoint/model are unset (zero fabricated success).
  - Supports OpenAI-compatible (`/chat/completions`), OpenRouter (`X-Title: Eldrion Command Center`), and Anthropic-compatible (`/messages`, `x-api-key`, `anthropic-version: 2023-06-01`).
  - Minimal read-only probe payload (`max_tokens: 8`, `"ping"`), `timeout_seconds=15.0` (default executor timeout `45.0s`), routed through `demarly.net.safe_client()`.
  - Handles HTTP `429` (`rate_limited`), timeouts (`timeout`), invalid envelopes (`invalid_response`), and persists `record_provider_verification()` fingerprint against `(base_url, model, api_key)`.
  - `_redact_secret_text()` verified: `"Bearer sk-test-secret-123 failed"` → `"Bearer [REDACTED] failed"`.
  - Cost/usage extracted strictly from provider response (`cost`, `total_cost`, `cost_usd`, headers); otherwise marked `cost_source: "unavailable"`.
- **Live provider execution:** **NOT run** (all credentials `UNSET`).

---

## 4. Cloudflare `worker.ts` Integration Pass-Through Update

Inspected the 8 missing integration bindings in `deploy/cloudflare/worker.ts`:
- **Added to `OPTIONAL_SETTINGS`:** `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `GITHUB_TOKEN`, `VERCEL_TOKEN`.
- **Kept in `BOAT_SETTINGS`:** `OPENROUTER_API_KEY` (preserving the existing credential-isolation invariant tested in `worker.test.mjs`, so Boat credentials only enter the API container when `DEMARLY_MANAGED_AGENTS_PROVIDER=boat`).
- **Added regression test** in `deploy/cloudflare/worker.test.mjs` verifying all 8 optional settings are forwarded **only when configured** and remain `undefined` when unset.
- **Verified:** `npm run deploy:check` exited **`0`** (**`7/7` worker tests**, `tsc --noEmit`, `wrangler deploy --dry-run` `58.64 KiB / gzip 14.76 KiB`).

---

## 5. `demarly_preview` Migration Plan (`2200` → `2600`, **NOT Executed**)

**Current state (verified untouched):**
- `demarly_preview`: **32 migrations** applied (latest: `2200_eldrion_phase6_revenue.sql`).
- Repo `db/migrations/`: **36 SQL files**.
- Volume `demarly-v2_demarly_v2_pgdata` intact and healthy.

**Pending migrations (4 — ALL strictly additive; zero `DROP TABLE` / `DROP COLUMN`):**
1. `2300_eldrion_phase7_commercial.sql` — Additive `ALTER TABLE` on `growth_offers` and `growth_revenue_ledger`.
2. `2400_eldrion_phase7_prospect_intel.sql` — Additive `ALTER TABLE` on `growth_companies` & `growth_pipeline_items`; new tables `growth_prospect_claims`, `growth_prospect_research_runs`, `growth_qualification_history` + 3 indexes.
3. `2500_eldrion_phase7_sales_execution.sql` — New tables `growth_proposals`, `growth_quotations`, `growth_sales_events`, `growth_approval_history` + 3 indexes; additive `ALTER TABLE` on `growth_outreach_drafts` & `growth_pipeline_items`.
4. `2600_eldrion_phase7_external_agents.sql` — New tables `external_agent_policies`, `external_agent_events` + 1 index.

**Execution procedure (run only after explicit founder approval):**
1. Take verified snapshot:
   `uv run --project api python -m demarly.scripts.backup backup --out <dir> --database-url postgresql://demarly:demarly@127.0.0.1:5433/demarly_preview --docker-container eldrion-db --db-user demarly --db-name demarly_preview`
2. Verify SHA-256 manifest: `backup.py verify --dir <dir>`.
3. Test restore against a **throwaway** DB first (`backup.py restore --dir <dir> --target-url ...`).
4. Apply pending migrations: `DATABASE_URL=.../demarly_preview uv run --project api python -m demarly.scripts.migrate`.
5. Confirm `36` migrations applied and `/api/ready` returns `200`.

---

## 6. Security & Operational Status

- **Auth, HTTPS & encryption:** `AUTH_MODE=password` + scrypt `OWNER_PASSWORD_HASH` + MultiFernet `SECRETS_KEY` enforced for all non-loopback origins; `AUTH_MODE=jwt` remains intentionally `501`.
- **Health/readiness & logging:** `/api/live` and `/api/ready` verified; `docker-compose.yml` uses `/api/ready` and forwards all 9 optional integration env vars. Error redaction verified (`[REDACTED]`).
- **Workspace isolation & approvals:** Personal/HQ tenant separation, active-workspace banner, and server-side founder approvals verified in Checkpoint J (`62/62` targeted + `1,418/1,420` full API).
- **Backup & rollback:** Live backup/SHA-256/restore parity previously verified (`36/36` migrations, `105/105` tables). Never run `docker compose down -v`. Store `SECRETS_KEY` separately from database dumps.
- **Open upstream advisory:** `pillow==13.0.0` (`CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9`) remains **OPEN / unpatched** (tracked in [ELDRION_SECURITY_OPERATIONS.md](ELDRION_SECURITY_OPERATIONS.md)).

---

## 7. UX Polish Completed & Verified

1. **`/command` Personal card `Private` badge wrapping (`web/src/features/workspaces/mode-views.tsx`):**
   - Set `PanelHeader` to `flex-nowrap items-start`, wrapped text in `min-w-0`, and added `shrink-0` to `Badge`.
   - Verified in Playwright (`1440×900`): `Eldrion`/`Company` (`topDiffPx: 0, inlineRight: true`) and `Personal`/`Private` (`topDiffPx: 0, inlineRight: true`).
2. **`/growth` mobile tabs (`390px`, `web/src/features/growth/revenue-view.tsx`):**
   - Added `aria-label="Growth sections"`, `snap-x snap-mandatory` scroll snapping (`snap-start` per tab), `pr-8 sm:pr-0`, and a subtle right-edge mobile fade cue (`bg-gradient-to-l from-background to-transparent sm:hidden`).
   - Verified in Playwright (`390×844`): `docOverflow: false`, `listScrollable: true` (`358px` viewport / `794px` scrollable width).

---

## 8. Exact Test Results

| Suite | Result | Exit |
|---|---|---|
| `deploy/cloudflare` `npm run deploy:check` | **7/7 worker tests**, `tsc --noEmit`, `wrangler deploy --dry-run` (`58.64 KiB / gzip 14.76 KiB`) | `0` |
| `web/` `npm run typecheck` | Passed | `0` |
| `web/` `npm run lint` | Passed | `0` |
| `web/` `npm test` (Vitest) | **56/56 files, 426/426 tests** (14.90s) | `0` |
| `web/` `npm run build` (`NEXT_DIST_DIR=.next-cpk`) | **29/29 routes** (`Next.js 16.5.3`, Turbopack) | `0` |
| `Settings.validate_exposure()` | **4/4** staging validation checks matched | `0` |
| `llm_executor` redaction & timeout check | `45.0s` default timeout; secret redacted to `[REDACTED]` | `0` |
| Targeted Playwright re-verification (`eldrion_cpk_e2e`) | `CPK_UX_OK=1` (`/command` badges aligned `0px`; `/growth` `390px` `docOverflow: false`) | `0` |

*Previous unchanged suites (from `c8a1d59` / `438526c`): `api/` Ruff `0`, `62/62` targeted + `1,418 passed, 2 skipped` full pytest, `bridge/` `6/6`, `runtime/managed-agent/` `37/37`, `tools/fake_agents/` `10/10`, Node `npm audit` `0` across all 4 workspaces.*

---

## 9. Remaining Blockers & Next Action

1. Founder runs `uv run --project api python -m demarly.scripts.init_env` (and populates one live LLM key + HTTPS `ELDRION_PUBLIC_URL`) to activate private staging.
2. Execute the live read-only provider smoke check in `/settings` once credentials are set.
3. Explicitly approve backup + migration of `demarly_preview` from `2200` → `2600` when ready.
4. Track upstream `pillow > 13.0.0` (`CVE-2026-137940`) and `miniflare` `ws >= 8.23.4`.
