# Eldrion Command Center — Phase 1 Verification & Acceptance Record

## Scope Implemented (on `eldrion/evolution`)

- **Active-workspace propagation (`api/demarly/auth.py`):**
  - Added `home_tenant_id` / `primary_tenant_id` on `Principal` (backward-compatible default `None`).
  - Added `_apply_active_workspace()` validating `owner_sessions.active_tenant_id` or `eldrion_workspace` cookie against `workspace_memberships` and `personal` owner checks on every request. Forged/unauthorized cookies fall back safely to the verified primary tenant.
  - **MCP links remain strictly pinned** to their link's `tenant_id` (MCP bypasses `current_principal`).
  - Updated `api/demarly/features/workspaces/{router,schemas,service}.py` to anchor `owner_sessions` and `ensure_founder_workspaces()` on `primary_tenant_id`, and surfaced live `active_projects` / `open_tasks` rollups in `command/summary`.
- **Additive migration (`db/migrations/1400_eldrion_work.sql`):**
  - `work_projects`, `work_milestones`, `work_tasks` (optional composite FK to existing `handoffs(tenant_id, id)`), `work_task_dependencies` (with self-cycle CHECK), and `work_daily_items` (`focus`, `reminder`, `note`, `research`, `learning`).
  - Column-specific `ON DELETE SET NULL (<col>)` on composite `(tenant_id, <fk_col>)` foreign keys (PostgreSQL 15+ feature) so deleting a parent project/milestone/task/handoff preserves the child row and its `tenant_id NOT NULL` integrity.
- **Acyclic backend package (`api/demarly/features/work/`):**
  - Auto-discovered under `/api/work/*` (`overview`, `projects`, `milestones`, `tasks`, `dependencies` with recursive-CTE cycle detection, `daily` with `http`/`https` URL validation). Zero edits to `main.py`.
- **Frontend UI (`web/src/features/work/` + updated `web/src/features/workspaces/`):**
  - Real API-wired tabs on `/personal` (`My Day`, `Projects & tasks`, `Research & learning`, `Governance`, `Roadmap`), `/hq` (`Products & projects`, `Governance`, `Roadmap`), and live federated counts on `/command`.
  - Editable tabs require the target workspace to be active so users cannot accidentally edit the wrong tenant.

## Bugs Caught & Fixed During Phase 1 Verification

1. **`update_task` timestamp bug (`api/demarly/features/work/service.py`):** PostgreSQL evaluates `CASE WHEN status = 'done'` against the pre-update row value, leaving `completed_at = NULL` when transitioning `'todo' -> 'done'`. Fixed to `COALESCE(completed_at, now())`.
2. **Composite FK `ON DELETE SET NULL` bug (`db/migrations/1400_eldrion_work.sql`):** Plain `ON DELETE SET NULL` on composite `(tenant_id, project_id)` / `(tenant_id, milestone_id)` / `(tenant_id, handoff_id)` / `(tenant_id, task_id)` would have tried to null `tenant_id NOT NULL`. Fixed to column-specific `ON DELETE SET NULL (<column>)` and verified by `test_composite_fk_delete_set_null_preserves_tenant_and_tasks`.

## Verified Acceptance Gate Results (PostgreSQL 17 + pgvector)

- **API Ruff Lint (`task-463`):** `uv run ruff check` → **`All checks passed!` (`RUFF_EXIT=0`)**
- **API Targeted Suite (`task-463`):** `uv run pytest tests/work/ tests/workspaces/ tests/test_owner_password.py tests/test_security.py tests/mcp/ --tb=short` → **`96 passed in 184.40s` (`TARGETED_EXIT=0`)**
- **API Complete Regression Suite (`task-463`):** `uv run pytest --tb=short` → **`1373 passed, 2 skipped in 720.48s (0:12:00)` (`FULL_EXIT=0`, 0 failures)**
  - Skipped (2 expected): `test_provider_boat_live.py` (requires paid live Boat account), `test_r2_storage.py` (optional `minio` package).
- **Web Verification (`task-460`):**
  - `npm run typecheck` (`tsc --noEmit`) — **Passed**
  - `npm run lint` (`eslint`) — **Passed**
  - `npm test` (`vitest run`) — **`52/52 files, 417/417 tests passed`**
  - `npm run build` (`next build`) — **Passed (26/26 routes)**

## Security & Migration 1400 Review

- **Tenant isolation:** Every `work_*` table carries `tenant_id NOT NULL` and composite FKs `(tenant_id, parent_id)`; verified raw SQL cross-tenant insert raises `ForeignKeyViolationError`.
- **Idempotency:** Migration `1400_eldrion_work.sql` verified idempotent on re-execution in real PostgreSQL 17.
- **Circular dependency safety:** Both self-cycles (CHECK constraint + API `409`) and transitive cycles (recursive CTE inside advisory-locked transaction + API `409`) are blocked.
- **URL safety:** `work_daily_items.source_url` rejects non-HTTP(S) schemes (e.g., `javascript:`) on backend and frontend (`safeHref`).
- **Session/MCP isolation:** Verified browser cookie switching never changes MCP `LinkContext.tenant_id`, and forged cookies fall back safely to the verified primary tenant.

## Outstanding Risks & Next Steps

- **Multi-user RBAC on `work` routes:** Currently uses `current_principal` (active tenant membership + Personal owner check) matching existing single-owner Demarly modules. Per-role `projects:read` / `projects:write` enforcement is planned for Phase 6 multi-user rollout.
- **Rollback note:** Because `1400_eldrion_work.sql` is purely additive, rollback drops `work_daily_items`, `work_task_dependencies`, `work_tasks`, `work_milestones`, and `work_projects` without affecting any existing Demarly tables (`0001–1300`).
- **Phase 1 Status:** **ACCEPTED**. Next step: Phase 2 (Scoped Intelligence Core — provenance, explicit Personal↔Company `intel_resource_shares`, and `assemble_context()`).
