# Eldrion Phase 3 — AI Executive Office, Departments & OKRs, Bounded DAG Coordination, and Founder Decision Center

**Branch:** `eldrion/evolution`
**Parent commit:** `fa0da6d` (Phase 2 — Scoped Intelligence Core)
**Status:** Accepted — verified against PostgreSQL 17, Ruff, Vitest, ESLint, TypeScript, and Next.js production build.

## 1. Architecture Audit & Reuse Strategy

Phase 3 layers Eldrion's AI Executive Office directly on top of existing Demarly infrastructure without duplicating any runtime, registry, MCP gateway, memory engine, connector manager, or handoff system:

| Capability | Existing Demarly / Eldrion Asset Reused | Phase 3 Extension |
|---|---|---|
| Agent execution & handoffs | `agents`, `handoffs.service.create_handoff()` | `exec_coordination_steps.handoff_id` FK; dispatches with `created_by_type="orchestrator"` and executive metadata in `context`. |
| Approvals & authority | `approvals` (CHECK restricted to `connector_write`/`connector_request`) & `workspace_policies` | `exec_decisions` table with DB-level sensitive-domain lock; `GET /api/executives/decision-center` merges pending `approvals` alongside executive proposals. |
| Scoped intelligence & provenance | `intelligence.service.assemble_context()` | Executive report generation strictly calls `assemble_context(..., include_shared=False)` so Personal data never leaks into company briefings. |
| Tenant isolation | Two-tenant model (`personal` vs `company`) + `home_tenant_id` | Postgres trigger `enforce_company_tenant_only()` blocks executive/department rows inside `personal` tenants even via raw SQL. |
| Audit trail | `activity.log_activity()` | Records revision swaps, department agent assignments, coordination run starts, delegated steps, decision proposals, and founder actions. |
| Feature discovery | `api/demarly/main.py` auto-discovery | Added `api/demarly/features/executives/` — zero edits to `main.py`, `auth.py`, or existing migrations. |

## 2. Database Migration (`db/migrations/1600_eldrion_executives.sql`)

Additive, idempotent migration using composite `(tenant_id, id)` foreign keys and PostgreSQL 15+ column-specific `ON DELETE SET NULL (<col>)`:

- **`enforce_company_tenant_only()` trigger:** Guards `exec_executives` and `dept_departments` so they can only exist inside `tenants.kind = 'company'`.
- **`exec_executives` & `exec_revisions`:** Nine stable executive roles (`ceo`, `coo`, `cto`, `cfo`, `cmo`, `cpo`, `cro`, `cso`, `chro`) with `reports_to_executive_id` hierarchy and versioned revisions (`mandate`, `responsibilities`, `domain_boundaries`, `context_requirements`, `reporting_obligations`, `escalation_conditions`, `conflict_policy`, `policy_domain`, `can_delegate_to`, `bound_agent_id`, `model_profile_ref`) supporting zero-downtime model/agent swapping.
- **`dept_departments` & `dept_agent_assignments`:** Nine corresponding departments owned by executives with M:N agent assignments (`role_label`, `allowed_scopes`, `status`).
- **`dept_objectives` & `dept_key_results`:** Linked to `work_projects` / `work_tasks`. CHECK constraints enforce non-empty `evidence_summary` (objectives) and `evidence_ref` (key results) before `status = 'achieved'`.
- **`exec_coordination_runs` & `exec_coordination_steps`:** Hard bounds on `max_depth` (1–5), `max_steps` (1–30), `max_retries` (0–5), and `delegation_timeout_seconds` (30–86400). Tracks `delegation_path uuid[]` and links to `handoffs`.
- **`exec_decisions`:** Hard DB CHECK constraint `exec_decisions_sensitive_requires_founder` permanently forces `requires_founder_approval = true` for `finance`, `legal`, `hiring`, `external_comms`, `publishing`, and `destructive`.
- **`exec_reports`:** Stores structured briefings separating `verified_facts`, `user_inputs`, `assumptions`, `recommendations`, `approved_decisions`, `risks_blockers`, and `context_snapshot`.

## 3. Backend API (`api/demarly/features/executives/`)

Auto-discovered under `/api/executives` (15 OpenAPI paths, zero route shadowing, zero circular imports):

- `GET /api/executives` — idempotently seeds and lists all 9 executives with active revisions and owned departments.
- `POST /api/executives/{executive_id}/revisions` — creates a new revision and swaps `active_revision_id` without rebuilding the org.
- `GET /api/executives/departments`, `GET/POST /api/executives/departments/{department_id}/agents`
- `GET/POST /api/executives/objectives`, `PATCH /api/executives/objectives/{objective_id}`
- `POST /api/executives/objectives/{objective_id}/key-results`, `PATCH /api/executives/key-results/{kr_id}`
- `GET/POST /api/executives/coordination`, `POST /api/executives/coordination/{run_id}/steps`, `POST /api/executives/coordination/steps/{step_id}/result`
- `GET /api/executives/decision-center`, `POST /api/executives/decisions`, `POST /api/executives/decisions/{decision_id}/decide`
- `GET/POST /api/executives/reports`

### Governance & Safety Controls Verified

- **Company-only enforcement:** Both API (`_require_company_tenant`) and DB trigger reject Personal workspaces (`403 company_workspace_required` / `CheckViolationError`).
- **Delegation authorization:** Mandate `can_delegate_to` allowlist enforced (`403 delegation_not_permitted`). Agent delegation requires explicit active assignment to the source executive's department (`403 agent_not_assigned_to_department`).
- **Bounded DAG coordination:** Advisory transaction lock per run; enforces `step_limit_exceeded` (`409`), `depth_limit_exceeded` (`409`), and `circular_delegation` (`409`). Empty target fails cleanly with `400`.
- **Conflict & escalation handling:** Non-empty `blocking_objections` forces step to `conflict` and run to `conflict_detected`. `failed`/`timed_out` beyond `max_retries` escalates step and run to `escalated`.
- **Founder authority:** Sensitive categories and locked `workspace_policies` domains force `requires_founder_approval = true` (server-side + DB CHECK). Only `tenants.owner_user_id` can decide executive approvals (`403 founder_authority_required`).
- **Zero cross-workspace leakage:** CEO/executive reports invoke `assemble_context(..., include_shared=False)`. Cross-tenant reads/writes are blocked and tested with a second company tenant.

## 4. Frontend UI (`web/src/features/executives/`)

Added `ExecutiveOfficePanel` integrated as the default `Executive Office` tab on `/hq` (`web/src/features/workspaces/mode-views.tsx`):

- 9-role Executive Office grid showing live mandates, owned departments, and revision versions.
- Departments & OKRs summary table showing owner, assigned agent counts, active OKRs, and pending decisions.
- Founder Decision Center with proposal form, locked-category indicators, and Approve / Revise / Reject actions.
- Bounded DAG Coordination run launcher and status list (`steps`, `max_depth`, `conflict_summary`) plus executive briefing generator.
- Zero raw hex colors (semantic tokens only), real backend hooks (no mock executives or fake metrics).

## 5. Verification Results

All checks executed against real PostgreSQL 17 (`127.0.0.1:5433`, `demarly-v2-db`):

| Check | Result | Exit Code |
|---|---|---|
| `uv run ruff check` (`api/`) | `All checks passed!` | `0` |
| OpenAPI route & import check | `15` `/api/executives*` paths registered; `features=...executives... modules=39` | `0` |
| Targeted pytest (`tests/executives/`) | `8 passed in 30.87s` | `0` |
| Earlier targeted multi-feature pytest (`executives`, `handoffs`, `agents`, `workspaces`, `intelligence`) | `209 passed, 1 failed` (fixed 2-char `"D0"`/`"D1"`/`"D2"` test fixture vs `min_length=3`, then re-ran `tests/executives/` -> `8/8`) | `1` → `0` |
| **Full API regression suite** (`uv run pytest --tb=short`) | **`1387 passed, 2 skipped, 0 failed in 729.08s`** | `0` |
| `npm run typecheck` (`web/`) | Passed (`tsc --noEmit`) | `0` |
| `npm run lint` (`web/`) | Passed (`eslint`) | `0` |
| `npm test` (`web/`) | **`52/52 test files, 417/417 tests passed`** (`13.28s`) | `0` |
| `npm run build` (`web/`) | **`26/26 routes`** built with Next.js `16.4.6` Turbopack | `0` |
| Raw hex color scan (`web/src/features/executives/*`) | `0` matches | `0` |

Two expected skipped API tests (unchanged from baseline):
- `tests/managed_agents/test_provider_boat_live.py:61` (requires live Boat account).
- `tests/test_r2_storage.py:58` (optional `minio` package not installed).

### Defects Caught & Fixed During Verification

1. **Ruff `E501` line wraps (6 total):** Wrapped lines in `catalog.py`, `service.py`, and `test_executives.py`.
2. **Missing target validation (`service.py`):** Added `BadRequest("Specify at least one target executive or agent.")` in `add_coordination_step()` instead of leaking a DB `CheckViolationError`.
3. **Cross-tenant FK error handling (`service.py`):** Wrapped `ForeignKeyViolationError` in `create_decision()` to return HTTP `400`.
4. **Test fixture bug & missing coverage (`test_executives.py`):** Replaced 2-char `"D0"`/`"D1"`/`"D2"` test instructions (`min_length=3`) with `"Depth 0"`/`"Depth 1"`/`"Depth 2"`, asserted `201` on setup steps, and added `test_cross_tenant_executive_isolation`.

## 6. Known Limitations & Next Phase

- **UI management drawers deferred to Phase 4:** The backend APIs for `POST /api/executives/{id}/revisions` (model/agent swapping), OKR/KR creation and editing, department agent assignment, and coordination step creation/result submission are live and tested, while the `/hq` panel currently surfaces overview tables, Decision Center actions, coordination run launching, and CEO brief generation.
- **Connector approval rows in UI:** `GET /api/executives/decision-center` returns merged `connector_approvals` and includes them in `pending_total`, while the panel table currently renders `decisions` rows only.
- **Live LLM-backed executive execution:** Phase 3 establishes the governance, coordination, OKR, delegation, and approval substrate with real Demarly handoff dispatch; automated multi-step LLM execution across connected model providers and full AI Workforce management belong in Phase 4.
- **Licence reminder:** Repository remains under `FSL-1.1-ALv2` (Copyright 2026 Demarly LLC); usage remains private internal use for Eldrion pending legal review before any external distribution.
- **Unrelated file preserved unstaged:** `docs/guides/AGENT-SETUP.md` retains its pre-existing 1-line editor diff and was excluded from this commit.
