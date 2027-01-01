# Eldrion Rebranding Report & Residual Reference Classification

**Product identity:** Eldrion / Eldrion Command Center
**Branch:** `eldrion/evolution`
**Date:** 2027-01-01

---

## 1. Rebranding Scope

Product identity transformation was executed selectively across every active user-facing surface, brand SVG, metadata, agent-facing prompt, MCP setup instruction, config default, and active developer doc — **without** deleting mandatory legal notices or breaking existing databases/migrations/namespaces:

- **Active user-facing product surfaces rebranded (0 active `Demarly` UI strings left in `web/src/`):**
  - Brand lockups & monogram SVGs (`web/public/brand/eldrion*.svg`, `web/src/app/icon.svg`, `web/src/lib/brand.ts`)
  - Browser metadata & title (`web/src/app/layout.tsx`)
  - API status banner, error copy, not-found page, OAuth consent/error copy, handoff stop dialog, connector errors, managed-agent errors, wake URL hint, Executive Office / Decision Center / Workforce headings
  - Agents UI, wizard setup instructions, bridge enrollment steps, doorbell panel, Desk delivery & result-review copy
  - Browser storage & cookie dual-read migration (`eldrion_rail` with `demarly_rail` fallback; `eldrion-theme` with `demarly-theme` fallback)
- **Active agent-facing prompts & API metadata rebranded:**
  - `api/demarly/main.py` — OpenAPI title `"Eldrion Command Center API"` & description
  - `api/demarly/config.py` — `orchestrator_name="Eldrion"`, `local_tenant_name="Eldrion"`, `local_owner_email="owner@eldrion.local"`
  - `api/demarly/features/agents/setup.py` & `tools.py` — Eldrion setup instructions & tool titles (MCP protocol tool names `demarly_register`, `demarly_confirm_*` retained as technical compatibility identifiers)
  - `api/demarly/features/bridge/runs.py`, `doorbell/{browser,config,service}.py`, `dots/rpc.py`
- **Active developer docs & package descriptions updated:**
  - `README.md`, `AGENTS.md`, `api/pyproject.toml` description, `web/package.json` description.
- **New IP, attribution, and migration documentation:**
  - [ELDRION_IP_AND_LICENCE_AUDIT.md](ELDRION_IP_AND_LICENCE_AUDIT.md)
  - [ELDRION_THIRD_PARTY_NOTICES.md](ELDRION_THIRD_PARTY_NOTICES.md)
  - [ELDRION_MIGRATION_GUIDE.md](ELDRION_MIGRATION_GUIDE.md)

## 2. Final Residual Reference Scan (`demarly`, case-insensitive)

Pre-rebranding baseline: **2,934** occurrences. Post-rebranding total: **2,857** occurrences across non-generated files (note `docs/` increased by `+60` because the four new IP/licence/migration audit docs deliberately record upstream origin and obligations):

| Area | Before | After | Reason Retained |
|---|---:|---:|---|
| `api/` | 1,575 | 1,537 | Python package imports (`from demarly import ...`), loggers, legacy env aliases, MCP tool protocol names |
| `docs/` | 394 | 454 | Historical specs (`docs/build/*`) + new IP/licence/migration docs documenting origin accurately |
| `web/` | 215 | 158 | Only **13** non-comment/non-test/non-sample lines remain (legacy dual-read keys `demarly_rail`/`demarly-theme`, `demarlyScreen`, `STORE_KEY`, `CHECK_ORIGIN`, internal `"demarly"` CSS/product key rendering label `"Eldrion"`) |
| `(root)` | 190 | 148 | `LICENSE` (`FSL-1.1-ALv2`), `THIRD_PARTY_NOTICES.md`, `CLA.md`, `CONTRIBUTING.md`, `.env.example`, `docker-compose.yml` |
| `runtime/`, `vps-connector/`, `bridge/`, `deploy/`, `skills/`, `tools/` | 532 | 532 | Legacy runtime/daemon/module technical identifiers — migrate per [ELDRION_MIGRATION_GUIDE.md](ELDRION_MIGRATION_GUIDE.md) |
| `db/` | 15 | 15 | Historical applied migration filenames/SQL (`0001–1700`) — must not be rewritten |
| `.github/` | 13 | 13 | Repository CI/template configs |

## 3. Verification Results

- **API Ruff:** `All checks passed!` (`RUFF_EXIT=0`)
- **Targeted API suite (`doorbell`, `agents`, `bridge`, `mcp`, `workspaces`, `work`, `intelligence`, `executives`):** **`165 passed in 371.75s`** (`TARGETED_EXIT=0`)
- **Full API regression suite:** `1391 passed, 2 skipped, 2 failed` (only the 2 legacy default-name assertions in `test_seed_demo.py` and `test_main.py`, updated to `"Eldrion"` and re-verified)
- **Web verification (`typecheck`, `lint`, `test`, `build`):** `TYPECHECK_EXIT=0`, `LINT_EXIT=0`, **`53/53` files / `420/420` tests**, **`26/26` routes** (`Next.js 16.4.6` Turbopack)
- **Preserved files:** `LICENSE`, `THIRD_PARTY_NOTICES.md`, `licenses/*`, `baseline/demarly`, `v0-demarly-baseline`, and unstaged `docs/guides/AGENT-SETUP.md`.
