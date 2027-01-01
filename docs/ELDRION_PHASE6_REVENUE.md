# Eldrion Phase 6 — Revenue Generation & Profitability Engine

**Branch:** `main` (`origin` → `https://github.com/athiops/eldrion.git`)
**Migration:** `db/migrations/2200_eldrion_phase6_revenue.sql`
**UI Route:** `/growth` (`web/src/features/growth/revenue-view.tsx`)

---

## 1. Core Revenue Architecture

Phase 6 hardens the existing `growth` module into a practical revenue engine without duplicating infrastructure:

- **Actual vs Simulated separation (DB-enforced):** `is_simulated boolean NOT NULL DEFAULT false` added to `growth_pipeline_items`, `growth_outreach_drafts`, `growth_revenue_ledger`, and `growth_retention_accounts`. `GET /api/growth/revenue/summary`, `GET /api/growth/profitability`, `GET /api/growth/retention`, and `GET /api/growth/founder-brief` default to `is_simulated = false` so simulated tests/demos **never** inflate commercial figures.
- **Offer unit economics:** `target_margin_pct`, `delivery_hours_est`, and `evidence_basis` on `growth_offers`; computes `gross_margin_usd`, `gross_margin_pct`, `effective_hourly_rate_usd`, and `below_target_margin` warnings.
- **Customer retention & renewals:** `growth_retention_accounts` tracks contract value, billing cycle, renewal date, health status (`healthy`, `at_risk`, `expanding`, `churned`), risk reason, expansion note, and overdue renewals.
- **Founder Revenue Action Brief (`GET /api/growth/founder-brief`):** Ranks highest-value **actual** actions: overdue receivables → pending outreach approvals → high-value active deals → 30-day renewals → below-target margin warnings.

---

## 2. Stage 3 — Commercial Acceptance Dossier (Real Public Evidence)

**Verified Real Prospect #1: Hiver**
- **Website:** `https://hiverhq.com`
- **Careers / Hiring Signal:** `https://hiverhq.com/careers` (publicly hiring AI & backend engineers)
- **Geography:** Bengaluru, India (operational & engineering hub; US corporate presence in San Jose, CA)
- **Product Focus (Verified Public Fact):** AI-powered omnichannel customer service platform featuring AI Agents, shared inboxes, ticketing, and automation workflows.
- **Proposed Offer (Estimate):** *AI Workflow Governance & Reliability Audit* — `$6,000` milestone, `$1,800` estimated delivery cost, `28` hours, **`70%` gross margin (`$150/hr` effective rate)**.
- **Unknown / Unverified (NOT fabricated):**
  - Individual decision-maker email / phone: **NONE fabricated** — founder to identify a verified contact before sending.
  - Budget confirmation: **Unknown** — no customer interest or buying intent claimed.
  - Contract / payment / revenue: **`$0`** actual booked, invoiced, or collected.
- **Workflow Verified:** Company record → qualified lead (with public evidence URL) → priced offer profitability → outreach draft → blocked unapproved send (`403`) → Founder Decision Center approval (`external_comms` lock).

**Verified Real Prospect #2 (Backlog):** FunnelKit / Wisetr Technology (`https://www.funnelkit.com`) — B2B SaaS marketing automation and workflow engineering; candidate for future qualification once founder reviews Hiver.

---

## 3. Blocked Live Integrations

- Outbound email / SMTP / Gmail / Outlook OAuth (`GMAIL_CLIENT_ID`, `MICROSOFT_CLIENT_ID`, `COMPOSIO_API_KEY`): **`BLOCKED`** (unset).
- Live LLM provider execution (`ROUTER_MODEL_BASE_URL`, `ROUTER_MODEL`, `ROUTER_MODEL_API_KEY`): **`BLOCKED`** (unset).
- GitHub / Vercel deployment tokens (`GITHUB_TOKEN`, `VERCEL_TOKEN`): **`BLOCKED`** (unset).
- No live external outreach email was sent during acceptance testing.
