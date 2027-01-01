# Eldrion Command Center — Post-Rename Technical Verification

**Date:** 2027-01-01
**Repository root:** `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main` (moved from `C:\Users\saath\Downloads\demarly-main\demarly-main`)
**Branch:** `eldrion/evolution` (base commit `3b22035`)
**Status:** Passed — all backend, frontend, virtual environment, link, and Docker Compose checks verified against the renamed repository path.

---

## 1. Git Status, Branches & Preserved History

| Ref | Commit | Status |
|---|---|---|
| `baseline/demarly` | `59bc17b` | Preserved untouched |
| `v0-demarly-baseline` (annotated tag) | `abebbe8` → `59bc17b` | Preserved untouched |
| `f53373c`–`8ac4689` | Phase 0–4 commits | Preserved untouched |
| `3b22035` | Rebranding, IP & licence audit, brand SVGs, agent prompts, migration plan | Preserved untouched (HEAD) |

Pre-existing unstaged local change preserved untouched (not reverted, not committed):
- `docs/guides/AGENT-SETUP.md` (1 blank line deletion before `## 1. Check the computer`).

Note: `C:\Users\saath\Downloads\demarly-main` no longer exists (`Test-Path` → `False`).

---

## 2. Renamed Files & Directories Inventory

- **Top-level repository directory move:** `C:\Users\saath\Downloads\demarly-main\demarly-main` → `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main`.
- **Git-tracked renames from `59bc17b..3b22035`:** `0` tracked file renames/deletions (`git diff -M --name-status 59bc17b..HEAD` showed only additions and modifications).
- **New Eldrion brand assets added in `3b22035`:**
  - `web/public/brand/eldrion.svg`
  - `web/public/brand/eldrion-reverse.svg`
  - `web/public/brand/eldrion-mark.svg`
  - `web/public/brand/eldrion-mark-reverse.svg`
- **Legacy brand SVGs retained alongside Eldrion SVGs:** `demarly.svg`, `demarly-reverse.svg`, `demarly-stacked.svg`, `favicon.svg`, `mark*.svg`, `thread-node*.svg`, `woven-d-*.png` (referenced only in `web/public/brand/README.md`).

---

## 3. Broken Imports & File References Found and Fixed

| Finding | Location | Resolution |
|---|---|---|
| Stale editable `.pth` and `direct_url.json` pointing to `C:\Users\saath\Downloads\demarly-main\demarly-main\api` → `ModuleNotFoundError: No module named 'demarly'` | `api/.venv/` | Removed stale `api/.venv` and rebuilt with `uv sync --frozen` (90 packages) |
| Stale hardcoded `demarly-main` paths in `activate*` scripts and console `.exe` wrappers (`pytest.exe`, etc.) | `api/.venv/Scripts/` | Resolved by clean `uv sync --frozen` rebuild (`badActivate=0`, `badPth=0`, `pytest_has_old=False`) |
| 3 broken `file:///c:/Users/saath/Downloads/demarly-main/demarly-main/...` markdown links | `docs/ELDRION_PHASE4.md` (lines 27, 32, 36) | Replaced with valid relative links (`../web/src/features/executives/...`) |
| Stale repository path header | `docs/ELDRION_IP_AND_LICENCE_AUDIT.md` (line 4) | Updated to `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main` (noting former path) |
| Docker Compose project registered to non-existent old path | Running `demarly-v2-db` container | Migrated to `eldrion` project / `eldrion-db` container mounted to the preserved volume |

Post-fix verification:
- **Broken markdown links in `docs/`:** `0`
- **Broken root markdown links:** `0`
- **Python feature module import check (`router`, `tools`, `jobs`, `service`):** `0` errors
- **Web `/brand/` asset references (`web/src/lib/brand.ts`):** all 6 point to existing `eldrion*.svg` assets
- **Remaining `demarly-main` references in repo:** `1` (deliberate provenance note in `docs/ELDRION_IP_AND_LICENCE_AUDIT.md:4`)

---

## 4. Residual `demarly` Identifier Inventory (Case-Insensitive)

Total across non-generated tracked files after this verification pass: **2,568 occurrences across 455 files** (down from 2,594 pre-cleanup and 2,934 pre-rebranding).

| Area | Files | Occurrences | Classification |
|---|---:|---:|---|
| `api/` | 249 | 1,507 | Python package imports (`from demarly ...`), env aliases, loggers, MCP protocol tool names |
| `docs/` | 32 | 354 | Historical specs (`docs/build/*`) + Eldrion IP/licence/migration/rebranding docs documenting origin |
| `runtime/` | 17 | 152 | Managed-agent runtime daemon/service identifiers (Stage 5) |
| `web/` | 76 | 131 | Comments, tests, legacy dual-read keys (`demarly_rail`, `demarly-theme`), CSS/product key (`"demarly"` rendering `"Eldrion"`), `demarlyScreen`, `STORE_KEY`, sample data |
| `(root)` | 10 | 115 | `LICENSE` (`FSL-1.1-ALv2`), `THIRD_PARTY_NOTICES.md`, `CLA.md`, `CONTRIBUTING.md`, `.env.example`, `docker-compose.yml` legacy fallbacks |
| `vps-connector/` | 21 | 99 | Go module & connector identifiers (Stage 5) |
| `deploy/` | 10 | 77 | Cloudflare Worker & Dockerfile compatibility identifiers (`X-Demarly-Client-IP`, etc.) |
| `tools/` | 10 | 43 | Fake-agent dev tooling |
| `bridge/` | 11 | 42 | Bridge CLI identifiers |
| `skills/` | 6 | 24 | Agent skill prompts |
| `db/` | 8 | 14 | Historical applied migrations (`0001–1700`) — must **not** be rewritten |
| `.github/` | 5 | 11 | CI / Dependabot / template configs |

No legal notices (`LICENSE`, `THIRD_PARTY_NOTICES.md`, `licenses/*`), historical migrations (`db/migrations/`), or Stage 5 package namespaces (`api/demarly/`, `web/package.json`, `vps-connector/go.mod`) were deleted or blindly renamed.

---

## 5. Docker & Infrastructure Identity Migration (Volume Preserved)

### Changes Applied
- **`docker-compose.yml`:**
  - Project name: `demarly-v2` → `eldrion`
  - Default Postgres container name: `demarly-v2-db` → `eldrion-db` (`${DB_CONTAINER_NAME:-eldrion-db}`)
  - Images: `eldrion-api:local`, `eldrion-web:local`
  - Caddy config path: `/etc/demarly/Caddyfile` → `/etc/eldrion/Caddyfile`
  - Dual-read env vars: `ELDRION_PUBLIC_URL` → fallback `DEMARLY_PUBLIC_URL`; `ELDRION_BIND` → `DEMARLY_BIND`; `ELDRION_PORT` → `DEMARLY_PORT`
  - Postgres credentials/DB kept defaulting to `demarly` (`${POSTGRES_USER:-demarly}`, `${POSTGRES_PASSWORD:-demarly}`, `${POSTGRES_DB:-demarly}`) to stay compatible with the existing Postgres volume and API DSNs
  - Volume mapping: `eldrion_pgdata` defaults to `name: ${ELDRION_PGDATA_VOLUME:-demarly-v2_demarly_v2_pgdata}` to mount and preserve the existing volume; `eldrion_data` defaults to `name: ${ELDRION_DATA_VOLUME:-eldrion_data}`
  - Kept `X-Demarly-Client-IP` header aligned with `deploy/cloudflare/worker.ts` and `api/tests/test_owner_password.py`
- **`deploy/cloudflare/docker-compose.local.yml`:** `name: eldrion-deploytest`, images `eldrion-deploytest-api` and `eldrion-deploytest-web`.
- **`.env.example`:** updated defaults/comments to `ELDRION_*`, `eldrion-db`, `Eldrion`, `owner@eldrion.local`, and documented `DEMARLY_*` legacy fallbacks and `ELDRION_PGDATA_VOLUME`.
- **`docs/guides/SELF-HOST.md` & `deploy/cloudflare/README.md`:** updated container/volume/env references to `eldrion-db`, `eldrion_data`, `ELDRION_PORT`, `ELDRION_PUBLIC_URL`.

### Live Container Migration Performed
1. Verified no active client connections to `demarly-v2-db` (`pgdata` size: `79M`; databases: `demarly`, `postgres`, `template0`, `template1`; role: `demarly`). Note: the `demarly` database currently contains no user tables (the test suite creates and drops throwaway databases).
2. Stopped and removed only the old container (`docker stop demarly-v2-db; docker rm demarly-v2-db`) — **volume was never deleted**.
3. Started `eldrion-db` via `docker compose up -d --wait db` from the new repository root.
4. Verified `eldrion-db` is **healthy** on `127.0.0.1:5433->5432/tcp`, labeled `com.docker.compose.project=eldrion`, config file `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main\docker-compose.yml`, and mounted to `demarly-v2_demarly_v2_pgdata`.
5. Removed the now-empty, unused `demarly-v2_default` bridge network. Unrelated Sentra containers/volumes/networks (`docker-*`, `docker_sentra_*`) were left untouched.

### Docker Compose Validation Results
| Check | Result | Exit Code |
|---|---|---|
| `docker compose config --quiet` | Passed | `0` |
| `docker compose --profile full config --quiet` | Passed | `0` |
| Legacy env fallback test (`DEMARLY_PORT=9090`, `DEMARLY_PUBLIC_URL=https://legacy.example.com`) | Resolved correctly | `0` |
| Precedence test (`ELDRION_PORT=9191` with `DEMARLY_PORT=9090`) | `ELDRION_PORT` won (`9191`) | `0` |
| `docker compose -f deploy/cloudflare/docker-compose.local.yml config --quiet` | Passed | `0` |

---

## 6. Python Virtual Environment Verification

- Rebuilt `api/.venv` with `uv sync --frozen` (CPython `3.12.16`, `uv 0.14.0`, 90 packages installed).
- Editable install verified: `demarly==0.1.0 (from file:///C:/Users/saath/Downloads/ELDRION-main/Eldrion-main/api)`.
- `direct_url.json`: `{"url":"file:///C:/Users/saath/Downloads/ELDRION-main/Eldrion-main/api","dir_info":{"editable":true}}`.
- Stale path check: `badActivate=0`, `badPth=0`, `pytest_has_old=False`.
- `uv run python -c "import sys, demarly; ..."` resolved `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main\api\demarly\__init__.py`.

---

## 7. Automated Test & Build Results

| Layer | Command | Result | Exit Code |
|---|---|---|---|
| API Lint | `uv run ruff check` (`api/`) | `All checks passed!` | `0` |
| API Regression | `uv run pytest --tb=short` (`api/`, against `eldrion-db`) | **`1393 passed, 2 skipped`** in `735.37s (0:12:15)` | `0` |
| Web Typecheck | `npm run typecheck` (`web/`) | Passed (`tsc --noEmit`) | `0` |
| Web Lint | `npm run lint` (`web/`) | Passed (`eslint`) | `0` |
| Web Tests | `npm test` (`web/`) | **`53/53` test files, `420/420` tests passed** in `18.66s` | `0` |
| Web Prod Build | `npm run build` (`web/`) | **`26/26` routes** built (`Next.js 16.4.6` Turbopack) | `0` |

Expected skipped API tests (unchanged from baseline):
- `tests/managed_agents/test_provider_boat_live.py:61` — live Boat gate requires explicit authorization and a paid scoped test account.
- `tests/test_r2_storage.py:58` — optional `minio` package not installed.

---

## 8. Unresolved Issues & Follow-Ups

1. **Docker Compose volume ownership warning (harmless):** `docker compose up -d db` emits `volume "demarly-v2_demarly_v2_pgdata" already exists but was created for project "demarly-v2" (expected "eldrion"). Use external: true to use an existing volume`. `external: true` was intentionally avoided so fresh checkouts can still start `db` without manually creating the volume first. Once ready to move off the legacy volume name, dump/restore into a fresh `eldrion_pgdata` volume and set `ELDRION_PGDATA_VOLUME=eldrion_pgdata` (or add `external: true` in a local override).
2. **Stage 5 namespace migration remains deferred:** Python package `api/demarly/`, npm package name `demarly-web`, Go module `vps-connector/`, `runtime/managed-agent/`, `X-Demarly-Client-IP`, and default Postgres role/DB `demarly` remain as compatibility identifiers per [ELDRION_MIGRATION_GUIDE.md](ELDRION_MIGRATION_GUIDE.md).
3. **Full `--profile full` image build not executed:** Compose configuration and schema validated cleanly, while container image builds for `api` and `web` were not run during this pass (only `db` is run locally in dev mode).
4. **Pre-existing unstaged edit:** `docs/guides/AGENT-SETUP.md` retains its original 1-line diff.
5. **IP / licence review boundary:** Still `FSL-1.1-ALv2` pending legal review before any external commercial distribution (see [ELDRION_IP_AND_LICENCE_AUDIT.md](ELDRION_IP_AND_LICENCE_AUDIT.md)).
6. **Commit status:** Changes are intentionally left uncommitted for review before committing.
