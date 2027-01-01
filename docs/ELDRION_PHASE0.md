# Eldrion Command Center — Phase 0 Evolution Notes & Verification Record

## Foundation & Rollback Baseline

- **Decision:** Evolve the existing **Demarly** codebase directly into **Eldrion Command Center** (no clean-room rewrite).
- **Previous scaffold:** Archived safely outside the workspace at `C:\Users\saath\Backups\eldrion-command-center-archive-2027-01-01`.
- **Offline backup:** `C:\Users\saath\Backups\demarly-baseline-2027-01-01.zip` (846 files, 4,480,749 bytes, verified `CORRUPT=None`).
- **Git rollback baseline:** `baseline/demarly` branch + tag `v0-demarly-baseline` (`59bc17b`). Active development occurs on branch `eldrion/evolution`.
- **Licence boundary:** Private internal use for Eldrion under `FSL-1.1-ALv2`. Do not distribute externally or offer as a competing commercial SaaS without legal review. Retain all required Demarly copyright/license notices.

## Evaluation of Two-Tenant Design Against Demarly's Auth & Schema

1. **`tenants` table:** Allows multiple rows per `owner_user_id` (`tenants_owner_idx` is non-unique). Every product table (`agents`, `kb_*`, `threads`, `handoffs`, `approvals`, `secrets`, `activity_log`) enforces `tenant_id` with composite foreign keys `(tenant_id, parent_id)`.
2. **`owner_sessions` table:** Keyed by `(tenant_id, token_hash)`. Adding nullable `active_tenant_id` keeps all existing Demarly password-auth queries intact while persisting the user's selected workspace.
3. **`ensure_local_owner()` (`api/demarly/auth.py`):** Existing single-owner routes continue resolving the founder's primary company tenant without breaking any existing tests or MCP links.
4. **Result:** Mapping **Eldrion HQ** to the founder's existing primary `tenants` row (`kind = 'company'`) and **Personal** to a second `tenants` row (`kind = 'personal'`) under one shared `organizations` row delivers **native PostgreSQL isolation** across 93 existing `tenant_id`-scoped modules with **zero edits** to `main.py`, `auth.py`, `password_auth.py`, or migrations `0001–1220`.

## Phase 0 Additions (on `eldrion/evolution`)

- **Migration:** `db/migrations/1300_eldrion_workspaces.sql` (`organizations`, `tenants.organization_id`, `tenants.kind`, `owner_sessions.active_tenant_id`, `workspace_permissions`, `workspace_roles`, `workspace_role_permissions`, `workspace_memberships`, `workspace_policies` with DB-level CHECK constraints locking `locked_approval = true` AND `requires_human_approval = true` on `finance`, `legal`, `hiring`, `external_comms`, `publishing`, and `destructive` domains).
- **Backend package:** `api/demarly/features/workspaces/` (auto-discovered under `/api/workspaces/*`):
  - `GET /api/workspaces`
  - `GET /api/workspaces/active`
  - `GET /api/workspaces/command/summary` (strictly read-only federated per-tenant queries)
  - `POST /api/workspaces/{workspace_id}/activate`
  - `GET /api/workspaces/{workspace_id}`
  - `GET /api/workspaces/{workspace_id}/members`
  - `GET /api/workspaces/{workspace_id}/policies`
  - `PATCH /api/workspaces/{workspace_id}/policies/{policy_id}`
- **Security fixes applied during Phase 0 review:**
  1. Restricted `ensure_founder_workspaces()` strictly to `primary["owner_user_id"] == principal.user_id` so non-owners can never self-bootstrap `founder` role or create organizations.
  2. Added `workspace_policies_sensitive_domains_locked` CHECK constraint preventing even raw SQL from clearing `locked_approval` on sensitive domains.
  3. Added regex validation before ASCII-encoding `SESSION_COOKIE` in `router.py` and handled empty workspace lists with HTTP `403`.
  4. Logged `workspace.policy.lock_denied` in `activity_log` when a locked policy bypass is attempted.
  5. Displayed activation errors inline in `mode-views.tsx` and disabled policy mutation controls for callers lacking `policies:manage`.
- **Frontend:** `/command`, `/personal`, `/hq` (`web/src/features/workspaces/`) + navigation updates (`web/src/lib/nav.ts`), Eldrion branding (`web/src/lib/brand.ts`), monochrome charcoal + crisp slate accent tokens (`web/src/app/globals.css`).

## Verified Test & Build Results (PostgreSQL 17 + pgvector)

- **API Lint:** `uv run ruff check` — **Passed** (`All checks passed!`)
- **API Targeted Auth/Security/Migration Baseline (`task-233`):** `86 passed in 180.18s` (exit `0`)
- **API Workspaces Suite (`task-319`, after test fix):** `11 passed in 37.38s` (exit `0`); verified idempotent migration `1300`, Personal/HQ isolation, RBAC deny, non-owner bootstrap block, raw-SQL lock enforcement, audit logging, and acyclic imports.
- **API Full Regression Suite (`task-384`, after Playwright Chromium install):** **`1367 passed, 2 skipped in 709.87s (0:11:49)`** (exit `0`, **0 failures**)
  - **Doorbell Playwright Tests (`tests/doorbell/`):** **`12 passed in 46.48s`** (all 7 previously blocked Chromium tests passed after `uv run playwright install chromium`).
  - **Workspace Isolation & Policy Suite (`tests/workspaces/test_workspaces.py`):** **11/11 passed** (included in the 1,367 total above and verified independently in `task-319`).
  - **2 skipped (Expected):** `test_provider_boat_live.py` (requires live Boat account), `test_r2_storage.py` (optional `minio` not installed).
- **Web Verification (`task-273` + post-fix `task-295`):**
  - `npm run typecheck` (`tsc --noEmit`) — **Passed**
  - `npm run lint` (`eslint`) — **Passed**
  - `npm test` (`vitest run`) — **52/52 files, 417/417 tests passed** (re-ran `workspaces.test.tsx`: **2/2 passed**)
  - `npm run build` (`next build`) — **Passed** (all 26 routes including `/command`, `/personal`, `/hq`)
  - `npm audit --omit=dev` — **0 vulnerabilities** (`npm audit` reports 3 dev-only advisories: `js-yaml` high, `minimatch` moderate, `@isaacs/nonrecursive-glob-match` moderate)

## Known Limitations & Remaining Risks

- **Active workspace propagation:** Existing Demarly routes (`/api/agents`, `/api/desk`, `/api/knowledge`, `/api/connectors`) remain pinned to the primary company tenant in Phase 0; switching them to honor `active_tenant_id` (while keeping MCP links pinned to their link's `tenant_id`) is Step 1 of Phase 1.
- **Dev-only npm audit advisories:** 3 devDependency advisories (`js-yaml`, `minimatch`, `@isaacs/nonrecursive-glob-match`) remain tracked from upstream Demarly.
- **Single-owner password mode:** Local dev uses `AUTH_MODE=local` by default in Demarly unless `.env` configures `AUTH_MODE=password`. Set `AUTH_MODE=password` with `SECRETS_KEY` before exposing to any network.
- **Phase 0 status:** **ACCEPTED** — 1,367 passed, 0 failed across the complete API suite (including Playwright Chromium doorbell tests, auth, security, migrations, and all 11 workspace isolation/RBAC/policy tests), Ruff clean, and Web `typecheck` / `lint` / `417 tests` / `build` all green.

## Planned Phase 1 Seam

1. Wire `active_tenant_id` into `current_principal` for UI routes (with dedicated tests ensuring MCP links stay pinned to their link's `tenant_id`).
2. Add `db/migrations/1400_work.sql` and `api/demarly/features/work/` (`projects`, `milestones`, `tasks`, `task_dependencies`, `my_day_items`, `learning_items`) strictly scoped by `tenant_id`.
3. Follow the approved reuse-first executive & agent architecture in `phase1_agent_executive_design.md`.
