# Eldrion Command Center

**Unified AI operating environment for personal work, company operations, and governed executive management.**

Eldrion Command Center evolves the existing Demarly multi-agent workspace foundation into an integrated operating system combining:

- **Command (`/command`)** — Read-only federated overview across isolated Personal and Eldrion HQ tenants.
- **Personal (`/personal`)** — Strictly owner-private workspace for My Day, reminders, personal projects, research lab, learning center, and private intelligence.
- **Eldrion HQ (`/hq`)** — Company operating environment featuring:
  - **AI Executive Office (9 roles):** CEO, COO, CTO, CFO, CMO, CPO, CRO, CSO, and CHRO with versioned revisions, provider/model management, and safe rollback.
  - **Departments & OKRs:** Nine executive-owned departments, measurable objectives and key results, immutable history, overdue/blocked detection, and DB-enforced evidence checks.
  - **Founder Decision Center:** Unified queue combining executive proposals (with permanent server-side & DB locks on `finance`, `legal`, `hiring`, `external_comms`, `publishing`, and `destructive`) and platform connector approvals.
  - **Workforce & Bounded DAG Runs:** Live agent roster discovery, cycle-safe bounded coordination runs, token budgets, cancellation propagation, LLM execution client, and continuous operational alerts.
  - **Deliverables & Briefings:** Persisted research reports, strategy docs, technical specs, PRDs, marketing plans, financial analyses, project plans, and company-scoped CEO briefings.
- **Scoped Intelligence Core:** Separate memory scopes, explicit read-only revocable cross-workspace sharing, provenance tracking, `assemble_context()`, and untrusted-content delimiting (`wrap_untrusted`).
- **Core Agent Infrastructure:** Orchestrator Desk, 3D/2D agent map, shared Composio connectors, knowledge base with `[[wiki links]]`, handoffs, routines, optional managed agents, and Streamable HTTP MCP gateway (`/mcp/l/{link}`).

> **Licence & Origin Notice:** Eldrion Command Center is currently operated for **private internal use for Eldrion only**. The underlying foundation (`59bc17b`, tag `v0-demarly-baseline`) originates from Demarly and remains governed by [`LICENSE`](LICENSE) (`FSL-1.1-ALv2`, `Copyright 2026 Demarly LLC`). See [`docs/ELDRION_IP_AND_LICENCE_AUDIT.md`](docs/ELDRION_IP_AND_LICENCE_AUDIT.md) and [`docs/ELDRION_THIRD_PARTY_NOTICES.md`](docs/ELDRION_THIRD_PARTY_NOTICES.md) before any external commercial distribution.

## Stack

| Layer | Technology |
|---|---|
| API | Python 3.12 (`uv`), FastAPI, asyncpg (plain SQL), Pydantic v2, httpx, pytest |
| Database | PostgreSQL 17 with `pgvector` (host port `5433` via Docker Compose) |
| Web | Next.js 16 (App Router), React 19, TypeScript strict, Tailwind v4, Base UI, SWR |
| Agent Protocol | Official `mcp` Python SDK (Streamable HTTP) + OAuth 2.1 |
| Optional Connectors | Composio, Go VPS connector (`vps-connector/`), Node 24 managed-agent runtime |

## Quick Start (Local Development)

Requires Docker (for Postgres), [uv](https://docs.astral.sh/uv/), and Node 24 with `npm`.

```sh
docker compose up -d db
cd api && uv sync && uv run python -m demarly.scripts.migrate --create
uv run python -m demarly.scripts.serve --port 8100

# In a second terminal
cd web && npm install && npm run dev
```

Open <http://localhost:3100/command>, <http://localhost:3100/personal>, or <http://localhost:3100/hq>.

> **Security:** `AUTH_MODE=local` trusts direct loopback requests as the owner. Never expose it to another machine or put a reverse proxy/tunnel in front of it. Use `AUTH_MODE=password` with `OWNER_PASSWORD_HASH` and `SECRETS_KEY` for any non-loopback deployment.

## Documentation

| Document | Contents |
|---|---|
| [`docs/ELDRION_IP_AND_LICENCE_AUDIT.md`](docs/ELDRION_IP_AND_LICENCE_AUDIT.md) | File-level provenance inventory, `FSL-1.1-ALv2` restrictions, clean-room replacement roadmap |
| [`docs/ELDRION_THIRD_PARTY_NOTICES.md`](docs/ELDRION_THIRD_PARTY_NOTICES.md) | Direct/transitive dependency licences, adapted code notices, trademark attributions |
| [`docs/ELDRION_REBRANDING.md`](docs/ELDRION_REBRANDING.md) | Product rebranding scope and residual `demarly` reference classification |
| [`docs/ELDRION_MIGRATION_GUIDE.md`](docs/ELDRION_MIGRATION_GUIDE.md) | Safe staged migration plan for legacy internal technical namespaces |
| [`docs/ELDRION_PHASE0.md`](docs/ELDRION_PHASE0.md) – [`docs/ELDRION_PHASE4.md`](docs/ELDRION_PHASE4.md) | Architecture, implementation, and exact test results for Phases 0–4 |

## Verification Commands

```sh
# API (from api/)
uv run ruff check
uv run pytest

# Web (from web/)
npm run typecheck
npm run lint
npm test
npm run build
```

Original upstream licence and third-party notices remain preserved in [`LICENSE`](LICENSE) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
