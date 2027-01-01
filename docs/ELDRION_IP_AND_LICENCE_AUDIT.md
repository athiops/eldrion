# Eldrion — Intellectual Property, Provenance & Licence Audit

**Audit date:** 2027-01-01
**Repository:** `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main` 
**Branch:** `eldrion/evolution` (parent baseline `59bc17b`, tag `v0-demarly-baseline`; latest feature commit `8ac4689`)
**Status:** Technical provenance and licence audit only — **NOT legal advice**. External commercial distribution requires formal review by qualified IP counsel.

> **Core legal rule:** Deleting `LICENSE`, editing copyright headers, or renaming product surfaces/packages does **not** remove existing `FSL-1.1-ALv2` obligations or third-party attribution requirements.

---

## 1. Executive Summary

- The technical foundation (`59bc17b`, **846 files**) originates from **Demarly** and is licensed under **`FSL-1.1-ALv2`** (Functional Source License, Version 1.1, ALv2 Future License; `Copyright 2026 Demarly LLC`).
- **Permitted now:** Private internal use and access (including Eldrion's own internal operations), non-commercial education, non-commercial research, and qualifying professional services for a licensee.
- **Restricted now:** **Competing Use** — making the software available to others in a commercial product or service that substitutes for Demarly or offers substantially similar functionality.
- **Future licence conversion:** Under FSL-1.1-ALv2, the grant irrevocably converts to **Apache License, Version 2.0** on the **second anniversary** of the date Demarly LLC made each specific version available. *(Exact release publication dates must be confirmed from upstream release metadata — marked `UNRESOLVED` here.)*
- **Trademark clause:** FSL-1.1-ALv2 grants **no right** to use Demarly's trademarks, trade names, or product names except to display licence details and identify origin. Rebranding product-facing surfaces to **Eldrion Command Center** improves trademark hygiene while keeping `LICENSE` and attribution notices intact.

---

## 2. File-Level Provenance Inventory (`59bc17b..8ac4689`)

Total tracked files at `8ac4689`: **908** (**846** baseline + **62** newly added Eldrion files).

### Category A — Independently Authored Eldrion Code (62 added files across Phases 0–4)

These files were authored specifically for Eldrion inside this evolution branch. Note that where they import, extend, or interact with Category C (`FSL-1.1-ALv2`) modules, whether a combined/derivative distribution triggers FSL terms is a **legal question requiring counsel review (`UNRESOLVED` for external commercial SaaS)**.

| Layer | Files |
|---|---|
| Database migrations | `db/migrations/1300_eldrion_workspaces.sql`, `1400_eldrion_work.sql`, `1500_eldrion_intelligence.sql`, `1600_eldrion_executives.sql`, `1700_eldrion_phase4.sql` (5 files) |
| Backend features | `api/demarly/features/workspaces/{__init__,router,schemas,service}.py` (4), `work/{__init__,router,schemas,service}.py` (4), `intelligence/{__init__,router,schemas,service,tools}.py` (5), `executives/{__init__,catalog,jobs,llm_executor,operations,router,schemas,service}.py` (8) |
| Backend tests | `api/tests/{workspaces/test_workspaces,work/test_work,intelligence/test_intelligence,executives/test_executives,executives/test_phase4}.py` (5) |
| Frontend routes | `web/src/app/(app)/{command,hq,personal}/page.tsx` (3) |
| Frontend features | `web/src/features/workspaces/{api,hooks,mode-views,types,workspaces.test}.ts(x)` (5), `work/{api,hooks,types,work-panels}.ts(x)` (4), `intelligence/{api,hooks,intelligence-panel,types}.ts(x)` (4), `executives/{api,decision-center-panel,deliverables-panel,departments-okr-panel,executive-office-panel,executive-revisions-drawer,executives.test,hooks,types,workforce-runs-panel}.ts(x)` (10) |
| Documentation | `docs/ELDRION_PHASE{0,1,2,3,4}.md` (5) |

### Category B — Third-Party Code & Assets Legally Retainable Under Permissive/Documented Licences

Retain original licence texts and attribution notices (see [ELDRION_THIRD_PARTY_NOTICES.md](ELDRION_THIRD_PARTY_NOTICES.md)):

- **MIT-licensed adapted code & assets:** BoardUI composer loader (`licenses/boardui-MIT.txt`), Paperclip concepts/layout (`licenses/paperclip-MIT.txt`), affectUI primitives (`licenses/affectui-MIT.txt`), shadcn/ui structural adaptations, `gl-matrix` (`web/public/licenses/gl-matrix-MIT.txt`), LobeHub agent icons (`web/public/logos/agents/*.svg` — product trademarks remain their owners'), `@earendil-works/pi-*` runtime deps.
- **Apache-2.0 / BSD / ISC / CC0 / SIL OFL 1.1:** Fonts (`Young Serif`, `Instrument Sans` — SIL OFL 1.1), Simple Icons (`CC0-1.0`), direct Python/Node/Go permissive packages.
- **Copyleft / weak-copyleft review items (not blockers for internal use; check before external binary redistribution):**
  - `certifi 2026.11.20` (`MPL-2.0`, Python CA bundle — unmodified).
  - `lightningcss*` (`MPL-2.0`, build-time CSS via Tailwind v4).
  - `axe-core 4.14.1` (`MPL-2.0`, dev/test).
  - `@img/sharp-libvips-*` / `@img/sharp-*` (`LGPL-3.0-or-later`, dynamic native lib via `next` image optimizer).
  - `caniuse-lite 1.0.30001829` (`CC-BY-4.0` — attribution required if redistributed).
  - `runtime/screen-tools` Ubuntu 24.04 packages: `x11vnc` (**GPL-2.0**), `websockify` (**LGPL-3.0**), `novnc` (**MPL-2.0**) — must include copyright files and comply with source-offer obligations if redistributed in commercial containers/VMs.

### Category C — Original Demarly `FSL-1.1-ALv2` Code (846 baseline files; 4 modified, 842 unmodified)

**Modified original files (4):**
1. `api/demarly/auth.py` — active-workspace tenant resolution (`home_tenant_id`).
2. `web/src/app/globals.css` — monochrome charcoal + slate token palette.
3. `web/src/lib/brand.ts` — product brand constants (`Eldrion Command Center`).
4. `web/src/lib/nav.ts` — added Command, Personal, Eldrion HQ navigation entries.

**Unmodified original files (842):** Everything else in baseline commit `59bc17b` across `api/demarly/`, `web/`, `db/migrations/0001–1220`, `runtime/managed-agent/`, `vps-connector/`, `bridge/`, `deploy/`, `skills/`, `tools/`, `docs/`, and root configs.

**Commercial ownership status:**
- **Internal Eldrion use:** Permitted under `FSL-1.1-ALv2` Permitted Purpose #1.
- **External competing SaaS / commercial redistribution (before 2-year Apache-2.0 conversion):** **NOT permitted** without either (a) a written commercial licence from Demarly LLC, (b) waiting until each version's verified 2-year Apache-2.0 conversion date, or (c) clean-room reimplementation of Category C components.

---

## 3. Clean-Room Replacement Roadmap (If External Commercial Launch Occurs Before Apache-2.0 Conversion)

Prioritize replacing high-value, core runtime modules via independently written specs and clean interfaces rather than rewriting blindly:

1. **Tier 1 — Core API & Auth Shell:** `api/demarly/{main,auth,db,config,secrets,net,safety,jobs,events,activity}.py` and `owner_auth` feature. Clean interface boundary already exists via FastAPI routers, `Principal`, and plain SQL.
2. **Tier 2 — Orchestration & Agent Runtime:** `agents`, `handoffs`, `desk`, `orchestrator`, `adapters/`, `mcp/`. Replace behind documented REST/MCP contracts (Streamable HTTP MCP is an open protocol).
3. **Tier 3 — Connectors, Approvals & Knowledge Base:** `connectors/`, `knowledge/`, `routines/`, `managed_agents/`. Replace behind Composio/provider interfaces and PostgreSQL + pgvector schemas.
4. **Tier 4 — Shell UI & Peripheral Components:** `web/src/components/shell/`, `web/src/features/{agents,desk,connectors,knowledge,handoffs,oauth,settings}/`, `vps-connector/`, `bridge/`, `runtime/managed-agent/`.
5. **Preserve independently authored Eldrion layers (Category A):** `workspaces`, `work`, `intelligence`, `executives`, migrations `1300–1700`, and corresponding UI panels can be migrated cleanly onto any Apache/MIT/proprietary core once decoupled.

**Decision gate:** Do **not** launch Eldrion externally as a competing commercial SaaS product until legal counsel verifies either (1) written relicensing from Demarly LLC, (2) confirmed 2-year Apache-2.0 conversion date for baseline commit `59bc17b`, or (3) completion of clean-room replacement of Category C modules.

---

## 4. Legal Uncertainties Marked `UNRESOLVED`

1. Exact upstream release publication date of each file in Demarly snapshot `59bc17b` (determines the exact Apache-2.0 conversion date).
2. Whether `docs/guides/AGENT-SETUP.md` (currently carrying a pre-existing unstaged local edit) should remain aligned with upstream or be replaced.
3. Exact licence compliance verification for Go transitive modules in `vps-connector/go.sum` (Go toolchain is not installed in this environment).
4. Exact distribution obligations for `runtime/screen-tools` (`x11vnc` GPL-2.0 / `websockify` LGPL-3.0 / `novnc` MPL-2.0) if VM images are shipped outside Eldrion.
5. Whether `Category A` code tightly importing `Category C` constitutes a derivative work under FSL-1.1-ALv2 if distributed separately.
