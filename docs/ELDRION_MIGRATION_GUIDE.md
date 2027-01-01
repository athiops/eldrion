# Eldrion Technical Namespace Migration Guide

**Goal:** Safely migrate internal technical identifiers from the legacy `demarly` namespace to `eldrion` **without breaking** existing PostgreSQL data, migrations, sessions, MCP links, or tests.

> **Do not perform this migration in a single big-bang rename.** Execute each phase independently behind compatibility aliases and full regression tests.

---

## Stage 1 — Product Identity & Env Compatibility *(Completed in Rebranding Pass)*

- User-facing product name set to **Eldrion Command Center** (`web/src/lib/brand.ts`, `README.md`, UI error/status/consent/handoff copy, OpenAPI metadata).
- Config defaults set to `orchestrator_name="Eldrion"`, `local_tenant_name="Eldrion"`, `local_owner_email="owner@eldrion.local"`.
- Zero database or persisted-state breaking changes.
- All historical migrations (`db/migrations/0001–1700`) preserved verbatim.

## Stage 2 — Environment Variable Dual-Read Aliases *(Next Safe Step)*

Introduce `ELDRION_*` env vars while falling back to `DEMARLY_*` with deprecation warnings:

| New Env Var | Legacy Fallback |
|---|---|
| `ELDRION_PUBLIC_URL` | `DEMARLY_PUBLIC_URL` |
| `ELDRION_FEATURES` | `DEMARLY_FEATURES` |
| `ELDRION_NO_ENV_FILE` | `DEMARLY_NO_ENV_FILE` |
| `ELDRION_MANAGED_AGENTS_PROVIDER` | `DEMARLY_MANAGED_AGENTS_PROVIDER` |
| `ELDRION_BOAT_*` | `DEMARLY_BOAT_*` |

Note: `AUTH_MODE`, `OWNER_PASSWORD_HASH`, `SECRETS_KEY`, `DATABASE_URL`, `COMPOSIO_API_KEY`, `ROUTER_MODEL_*`, and `EMBEDDINGS_*` are already brand-neutral!

## Stage 3 — Browser Storage & Cookie Dual-Read

- Read `eldrion_rail` first, fall back to `demarly_rail`; write `eldrion_rail`.
- Read `eldrion-theme` first, fall back to `demarly-theme`; write `eldrion-theme`.
- Replace SVG lockups in `web/public/brand/` with final Eldrion vector marks (`web/src/lib/brand.ts`).

## Stage 4 — Container & Deployment Labels

- Update `docker-compose.yml` service/container names (`eldrion-db`, `eldrion-api`, `eldrion-web`) **with explicit volume preservation** so existing Postgres data volumes are not orphaned.
- Add `eldrion` deploy docs and CI workflows alongside legacy compatibility shims.

## Stage 5 — Package Namespace Migration *(Only After Legal Clearance / Clean-Room Decision)*

- Rename `api/demarly/` → `api/eldrion/` (with thin `demarly` re-export shim only if external scripts still import it).
- Rename `api/pyproject.toml` (`name = "eldrion"`), `web/package.json` (`name = "eldrion-web"`), `vps-connector/go.mod` (`module eldrion/vps-connector`), and `runtime/managed-agent/package.json` (`@eldrion/managed-agent-runtime`).
- **Never rewrite already-applied migrations** `db/migrations/0001–1700` — Postgres `schema_migrations` tracks applied filenames verbatim!
- **Never remove `LICENSE` or `THIRD_PARTY_NOTICES.md`** unless Demarly LLC formally relicenses the codebase or all Category C files are replaced via clean-room implementation.

## Verification Checklist for Every Future Migration Stage

1. Run `uv run ruff check` and full `uv run pytest` against PostgreSQL 17.
2. Run `npm run typecheck`, `npm run lint`, `npm test`, and `npm run build` in `web/`.
3. Verify existing `owner_sessions`, `tenants`, `agents`, `agent_links` (MCP URLs), `intel_memories`, `exec_executives`, and `exec_decisions` load unchanged from a pre-migration database dump.
4. Confirm `baseline/demarly` and `v0-demarly-baseline` remain untouched.
