# Eldrion — Growth, Market Intelligence & Revenue Pipeline

**Feature package:** `api/demarly/features/growth/`
**Migration:** `db/migrations/1900_eldrion_growth.sql`
**Reused infrastructure:** `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives` (CMO & CRO), `exec_decisions` (`external_comms` founder lock), `activity_log`, `enforce_company_tenant_only()`.

## 1. Specialist Workforce (6 agents)

Bootstrapped idempotently via `POST /api/growth/bootstrap`:
- **Under CMO (`marketing`):** Market Research Agent, Competitor Intelligence Agent.
- **Under CRO (`sales`):** Customer Intelligence Agent, Lead Generation Agent, Business Development Agent, Outreach Agent.

## 2. Revenue-First Pipeline & Provenance

Pipeline stages: `market` → `industry` → `target_company` → `contact` → `qualified_lead` → `opportunity` → `proposal` → `negotiation` → `won` / `lost`.

Hard database invariants:
- `growth_companies`: unique normalized domain per tenant (`growth_companies_domain_dedupe_idx`).
- `growth_contacts`: unique case-insensitive email per company; automatic staleness flag after 90 days.
- `growth_pipeline_items`: DB CHECK blocks advancing to `qualified_lead` or beyond without non-empty `evidence_summary`.
- `growth_outreach_drafts`: unique `(tenant_id, contact_id, subject_hash)` prevents duplicate outreach.
- `growth_revenue_ledger`: strictly separates `booked`, `invoiced`, `collected`, and `renewal` revenue; DB CHECK forbids `collected` without non-empty `evidence_ref`.
- `growth_markets` / `growth_competitors`: `data_provenance` distinguishes `verified`, `user_provided`, and `ai_estimate`.

## 3. Founder Approval Governance

- External outreach/proposals (`POST /api/growth/outreach/{id}/submit-approval`) create a locked `exec_decisions` row (`category='external_comms'`, `requires_founder_approval=true`).
- `POST /api/growth/outreach/{id}/send` enforces server-side `403 founder_approval_required` until the linked founder decision is `approved`.
- Company-only enforcement via PostgreSQL `enforce_company_tenant_only()` triggers and `_require_company_tenant()`.

## 4. API Endpoints (`/api/growth/*`)

- `POST /bootstrap` — seed 6 specialist agents under CMO & CRO
- `GET /cmo-dashboard`, `GET /cro-dashboard` — separated CMO market intel & CRO revenue/pipeline views
- `GET/POST /markets`, `GET/POST /competitors`, `GET/POST /companies`, `GET/POST /contacts`, `GET/POST /offers`
- `GET/POST /pipeline`, `PATCH /pipeline/{id}`
- `GET/POST /outreach`, `POST /outreach/{id}/submit-approval`, `POST /outreach/{id}/send`
- `GET/POST /revenue`, `GET /revenue/summary`

## 5. Honest Limitations & Blocked Live Integrations

- Automated web discovery / outbound SMTP / CRM sync connectors require live credentials (`COMPOSIO_API_KEY`, LLM provider keys, mailbox OAuth) which are currently **UNSET / `BLOCKED`**.
- Never fabricate companies, contacts, emails, budgets, market sizes, sales, or payments.
