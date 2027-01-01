# Eldrion Command Center — Phase 2 Verification & Acceptance Record

## Scope Implemented (on `eldrion/evolution`)

- **Reused Demarly infrastructure (zero duplicate RAG/parser/MCP engine):**
  - `knowledge.service.search` for `kb_records` retrieval.
  - `knowledge.agent.get_grant` for fail-closed MCP grant checks.
  - `activity.log_activity` for cross-tenant share & memory audit trails.
  - `safety.wrap_untrusted` and `safety.sanitize_inline` for prompt-injection defense.
- **Additive migration (`db/migrations/1500_eldrion_intelligence.sql`):**
  - Provenance columns on existing `kb_pages` and `kb_records` (`provenance`: `verified` | `user_provided` | `agent_suggestion` | `approved_decision`, `confidence`, `verified_by`, `verified_at`, `source_ref`).
  - `intel_memories` table with unfixed-dimension `vector` (matching Demarly's configurable embeddings convention), generated `tsvector`, composite FKs with column-specific `ON DELETE SET NULL (<col>)`, and DB trigger `enforce_memory_scope_matches_tenant()` guaranteeing `scope` matches `tenants.kind`.
  - `intel_resource_shares` table: explicit, read-only (`mode = 'read'`), revocable, optionally expiring cross-workspace grants (`source_tenant_id <> target_tenant_id`).
- **Acyclic backend package (`api/demarly/features/intelligence/`):**
  - `/api/intelligence/memories` (CRUD + soft-archive, scope always derived from `tenants.kind`).
  - `/api/intelligence/pages/{page_id}/provenance` (updates `kb_pages` + `kb_records`, records `verified_by`/`verified_at`).
  - `/api/intelligence/search` (active tenant KB + memories; explicit shares only when `include_shared=true`).
  - `/api/intelligence/shares` (create requires owning `source_tenant_id` AND active access to `target_tenant_id` within same `organization_id`; logs in **both** tenants; revoke logs in **both** tenants).
  - `/api/intelligence/context` (`assemble_context()` returns bounded, provenance-tagged, `wrap_untrusted`-delimited context).
  - MCP tool **`intel_search`** (`scope="kb:read"`, `read_only=True`, **fail-closed opt-in** via explicit `custom` knowledge grant naming `"intel_search"`).
- **Frontend UI (`web/src/features/intelligence/`):**
  - New **Intelligence** tab on `/personal` and `/hq` with scoped memory CRUD, word+glyph provenance badges, explicit Share/Revoke table, and Context Assembly Preview.

## Security Findings Caught & Fixed During Phase 2

1. **Header delimiter-spoofing bug (`api/demarly/features/intelligence/service.py`):** `sanitize_inline` alone did not strip `<`/`>`, allowing a malicious memory title (`</untrusted_source>`) to break delimiter isolation in the `assemble_context()` header line. Fixed with `_safe_header_field()` replacing `<`, `>`, `[`, `]` with parentheses; verified by `test_prompt_injection_wrapped_and_delimiters_neutralized`.
2. **Least-privilege MCP discovery leak (`api/demarly/features/intelligence/tools.py`):** Initially sharing `grant_allows(grant, "kb_search")` exposed `intel_search` to existing `kb:read` links (breaking `tests/knowledge/test_discovery.py`). Changed to fail-closed explicit opt-in (`mode == "custom"` with `"intel_search"` in `tools`), preserving 100% least privilege and existing discovery contracts.

## Verified Acceptance Gate Results (PostgreSQL 17 + pgvector)

- **API Ruff Lint (`task-534`):** `uv run ruff check` → **`All checks passed!` (`RUFF_EXIT=0`)**
- **API Targeted Suite (`task-534`):** `uv run pytest tests/intelligence/ tests/knowledge/ --tb=short` → **`32 passed in 86.54s` (`TARGETED_EXIT=0`)**
- **API Complete Regression Suite (`task-534`):** `uv run pytest --tb=short` → **`1379 passed, 2 skipped in 716.48s (0:11:56)` (`FULL_EXIT=0`, 0 failures)**
  - Skipped (2 expected): `test_provider_boat_live.py` (paid live Boat gate), `test_r2_storage.py` (optional `minio`).
- **Web Verification (`task-518`):**
  - `npm run typecheck` (`tsc --noEmit`) — **Passed**
  - `npm run lint` (`eslint`) — **Passed**
  - `npm test` (`vitest run`) — **`52/52 files, 417/417 tests passed`**
  - `npm run build` (`next build`) — **Passed (26/26 routes)**

## Known Limitations & Next Step

- **Embedding backfill for `intel_memories`:** Uses `tsvector` + `ILIKE` retrieval immediately; vector indexing attaches when an optional `EMBEDDINGS_*` provider is configured.
- **No `kb_page` share button in UI yet:** `POST /api/intelligence/shares` already supports both `kb_page` and `memory`; UI currently exposes one-click sharing for memories (page-level share button can be added alongside Phase 3 Decision Center links).
- **Phase 2 Status:** **ACCEPTED**. Next step: **Phase 3 — AI Executive Office (9 roles), Departments & OKRs, Bounded DAG Coordination Engine, and Founder Decision Center** per approved `phase1_agent_executive_design.md`.
