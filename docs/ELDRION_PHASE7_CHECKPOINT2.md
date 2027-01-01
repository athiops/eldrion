# Eldrion Phase 7 Checkpoint 2 — Prospect Intelligence & Agent Orchestration

**Date:** 2027-01-02
**Base commit:** `8383da83a9a75d96054cbad976893a2b555d2fad` (`8383da8`, `main`)
**Migration:** `db/migrations/2400_eldrion_phase7_prospect_intel.sql` (strictly additive & idempotent)
**Actual revenue:** **`₹0` / `$0` booked, invoiced, and collected.** No outreach emails sent.
**Live LLM status:** **`BLOCKED`** (`ROUTER_MODEL_BASE_URL` / `ROUTER_MODEL` unset). Automated orchestration tests ran explicitly in `mocked_test` mode and live-provider checks returned honest `provider_blocked` status with zero fabricated findings.

---

## 1. Architecture & Workforce Reuse (Zero Duplicate Runtimes)

Checkpoint 2 extends the existing Eldrion Growth, Executive Office, and Coordination infrastructure:

- **Reused agents (`api/demarly/features/growth/catalog.py`, total 8 specialists):**
  - Existing 6: `Market Research Agent` (CMO), `Competitor Intelligence Agent` (CMO), `Customer Intelligence Agent` (CRO), `Lead Generation Agent` (CRO), `Business Development Agent` (CRO), `Outreach Agent` (CRO).
  - Added 2 requested for Checkpoint 2 orchestration: `Revenue Strategy Agent` (CRO) and `Offer & Pricing Agent` (CRO).
- **Reused executives (`exec_executives`):** `AI CRO` (`cro`), `AI CMO` (`cmo`), `AI CEO` (`ceo`).
- **Reused orchestration tables (`1600_eldrion_executives.sql`):** Every 10-step research run creates a real `exec_coordination_runs` record + 10 `exec_coordination_steps` rows and reuses `exec_ops.retry_coordination_step()` directly for failed-step recovery.
- **New additive tables (`2400_eldrion_phase7_prospect_intel.sql`):**
  - `growth_prospect_claims` — provenance-tracked agent claims (`verified_fact`, `inference`, `unknown`, `insufficient_evidence`); DB CHECK forbids `verified_fact` without non-empty `source_url`.
  - `growth_prospect_research_runs` — links company/pipeline item to `exec_coordination_runs` with explicit `execution_mode` (`live_llm` | `mocked_test` | `provider_blocked`), CEO recommendation, conflict notes, and missing info.
  - `growth_qualification_history` — immutable audit trail of every score/qualification transition.
  - All new tables enforce `enforce_company_tenant_only()` PostgreSQL triggers (`403` on Personal workspace).

### 10-Step Coordinated Research Workflow (`api/demarly/features/growth/orchestration.py`)
1. `Market Research Agent` — company profile, geography, source URLs
2. `Customer Intelligence Agent` — ICP fit, verified facts vs hypotheses
3. `Competitor Intelligence Agent` — alternatives & differentiation
4. `Lead Generation Agent` — verified public contact channels (`insufficient_evidence` when absent)
5. `Business Development Agent` — qualification evaluation & missing info
6. `Revenue Strategy Agent` — priority & speed to first ₹1,00,000
7. `Offer & Pricing Agent` — Eldrion package & margin check (no price commitment)
8. `AI CRO` — commercial relevance & contact strategy
9. `AI CMO` — market positioning & claim truthfulness review
10. `AI CEO` — concise founder recommendation, risks, & next action

**Autonomy boundary:** Agents may **never** send external emails, contact prospects, submit proposals, negotiate contracts, commit prices/discounts, or make financial commitments.

---

## 2. Transparent 10-Factor Scoring Model (`api/demarly/features/growth/scoring.py`)

Reproducible, deterministic **100-point** model (weights strictly sum to 100):

| # | Factor | Max Weight | Conservative Rule |
|---:|---|---:|---|
| 1 | ICP fit | 15 | Matches target B2B SaaS / AI / mid-market ICP; 3/15 if undocumented |
| 2 | Evidence of business need | 15 | Requires sourced concrete signal; 0/15 without evidence/source URL |
| 3 | Buying signals | 12 | Hiring + AI/platform launch = 10; single signal = 7; none = 2 |
| 4 | Service relevance | 12 | Clean fit to one of 3 canonical packages; 3/12 if unmapped |
| 5 | Company growth signals | 8 | Observable hiring/expansion/multi-hub presence |
| 6 | Contact accessibility | 10 | Verified public corporate email = 7 (named DM still missing); form only = 4; none = 1 |
| 7 | Commercial potential | 8 | **Capped at 4/8 without verified budget** (never infers budget!) |
| 8 | Delivery feasibility | 8 | Solo/small-team 3-8 wk stack fit; giant enterprises penalized (4/8) |
| 9 | Expected gross margin | 6 | Pulled from canonical package (`>=60%` = 6; `40-59%` = 4; unverified = 2) |
| 10 | Evidence freshness | 6 | `<=30d` = 6; `<=70d` = 4; expiring = 2; **stale (`>90d`) or missing = 0** |

**Qualification thresholds:**
- **`priority_a`**: score `>= 72` AND `evidence_of_need >= 10` AND `evidence_freshness_status == 'fresh'` (stale evidence **cannot** stay Priority A!).
- **`priority_b`**: score `>= 55`.
- **`priority_c`**: score `>= 35`.
- **`disqualified`**: score `< 35`.

---

## 3. All 30 Real Researched Companies (`api/demarly/features/growth/prospects_catalog.py`)

Geography mix: **Bengaluru (9)**, **Chennai (8)**, **Hosur (3)**, **Rest of India (6)**, **International (4)** = **30 unique domains** (zero subsidiary overlap; Document360 excluded because parent Kovai.co is listed; **Hiver** and **FunnelKit** preserved verbatim from Phase 6 without duplication).

| # | Score | Priority | Geography | Company | Recommended Package | Verified Public Contact | Official Channel | Target Role | Missing |
|---:|---:|---|---|---|---|---|---|---|---:|
| 1 | **84** | Priority A | Bengaluru | **Hiver** *(preserved)* | `ai-workflow-engineering` | `jobs@hiverhq.com` | `https://hiverhq.com/careers` | VP Engineering / Head of AI | 3 |
| 2 | **81** | Priority A | Rest of India | **FunnelKit** *(preserved)* | `ai-workflow-engineering` | None public | `https://www.funnelkit.com/support` | Co-founder / Head of Product & AI | 3 |
| 3 | **81** | Priority A | Bengaluru | **Hevo Data** | `ai-workflow-engineering` | None public | `https://hevodata.com/contactUs/` | VP Engineering / Director of Platform | 3 |
| 4 | **81** | Priority A | Bengaluru | **Maxim AI** | `ai-workflow-engineering` | `contact@getmaxim.ai` | `mailto:contact@getmaxim.ai` | CTO / Co-founder | 3 |
| 5 | **81** | Priority A | Chennai | **Rocketlane** | `ai-workflow-engineering` | None public | `https://rocketlane.com/contact` | VP Engineering / Head of AI Implementation | 3 |
| 6 | 79 | Priority A | Rest of India | WebEngage | `business-automation-integration` | `sales@webengage.com` | `mailto:sales@webengage.com` | Solutions Engineering / Partnerships Lead | 4 |
| 7 | 78 | Priority A | Bengaluru | Sprinto | `ai-workflow-engineering` | None public | `https://sprinto.com/contact-us/` | VP Engineering / Head of Forward Deployment | 3 |
| 8 | 78 | Priority A | Chennai | SuperOps | `ai-workflow-engineering` | `contact@superops.com` | `mailto:contact@superops.com` | VP Engineering / Head of AI | 4 |
| 9 | 76 | Priority A | Chennai | Facilio | `business-automation-integration` | None public | `https://facilio.com/contact` | CTO / VP Product Engineering | 4 |
| 10 | 76 | Priority A | Bengaluru | Signzy | `business-automation-integration` | None public | `https://www.signzy.com/contact/` | VP Solutions Engineering / CTO | 4 |
| 11 | 75 | Priority A | Chennai | Hippo Video | `ai-workflow-engineering` | `sales@hippovideo.io` | `mailto:sales@hippovideo.io` | CTO / VP Engineering | 5 |
| 12 | 75 | Priority A | Bengaluru | HyperVerge | `ai-workflow-engineering` | None public | `https://hyperverge.co` | Head of Engineering / VP Product | 4 |
| 13 | 75 | Priority A | Chennai | Kissflow | `ai-workflow-engineering` | `sales@kissflow.com` | `mailto:sales@kissflow.com` | VP Product / Partner Ecosystem Lead | 5 |
| 14 | 74 | Priority A | International | n8n | `business-automation-integration` | None public | `https://community.n8n.io` | Partner Ecosystem / DevRel Lead | 4 |
| 15 | 72 | Priority B | Chennai | SurveySparrow | `business-automation-integration` | `support@surveysparrow.com` | `mailto:support@surveysparrow.com` | Director of Engineering / Product Lead | 4 |
| 16 | 71 | Priority B | International | Resend | `business-automation-integration` | None public | `https://resend.com` | DevRel / Integrations Lead | 5 |
| 17 | 70 | Priority B | International | Trigger.dev | `ai-workflow-engineering` | None public | `https://trigger.dev` | Founders / DevRel Lead | 5 |
| 18 | 68 | Priority B | Rest of India | BrowserStack | `custom-software-engineering` | None public | `https://www.browserstack.com/contact` | Head of Ecosystem / Developer Partnerships | 6 |
| 19 | 68 | Priority B | Chennai | Kovai.co | `ai-workflow-engineering` | `contact@kovai.co` | `mailto:contact@kovai.co` | Head of Engineering / Product Director | 5 |
| 20 | 68 | Priority B | Bengaluru | Portkey AI | `custom-software-engineering` | `support@portkey.ai` | `mailto:support@portkey.ai` | Co-founder / Head of Developer Relations | 5 |
| 21 | 66 | Priority B | Bengaluru | TrueFoundry | `custom-software-engineering` | `hello@truefoundry.in` | `mailto:hello@truefoundry.in` | Head of Solutions / CTO | 4 |
| 22 | 65 | Priority B | International | Cal.com | `custom-software-engineering` | None public | `https://cal.com` | Ecosystem / Partnerships Lead | 5 |
| 23 | 64 | Priority B | Chennai | Chargebee | `business-automation-integration` | None public | `https://www.chargebee.com` | Partner Ecosystem / Solutions Architecture Lead | 4 |
| 24 | 64 | Priority B | Bengaluru | DevRev | `business-automation-integration` | None public | `https://devrev.ai` | Partner Ecosystem Lead / Solutions Engineering | 4 |
| 25 | 64 | Priority B | Rest of India | Icertis | `business-automation-integration` | None public | `https://www.icertis.com/company/contact/` | Partner Alliances / Implementation Director | 5 |
| 26 | 62 | Priority B | Rest of India | Darwinbox | `business-automation-integration` | `contact@darwinbox.com` | `mailto:contact@darwinbox.com` | VP Integrations / Partner Lead | 5 |
| 27 | 61 | Priority B | Hosur | MAE Technology | `business-automation-integration` | `hr@maetechnology.com` | `mailto:hr@maetechnology.com` | Director / Operations Head | 5 |
| 28 | 59 | Priority B | Rest of India | Druva | `ai-workflow-engineering` | None public | `https://www.druva.com/about/contact-us` | Director of Engineering / Security Automation | 5 |
| 29 | 56 | Priority B | Hosur | Wendt (India) Limited | `business-automation-integration` | `wil@wendtindia.com` | `mailto:wil@wendtindia.com` | Head of IT / Digital Transformation | 6 |
| 30 | 54 | Priority C | Hosur | Titan Engineering & Automation (TEAL) | `custom-software-engineering` | None public | `https://www.titanteal.com` | Head of Digital Engineering | 6 |

*Zero fabricated personal emails, phone numbers, budgets, or customer interest claims. `verified_public_contact` lists only publicly published role/corporate addresses.*

---

## 4. Top 5 Ranked Opportunities (First Customer Acquisition Experiment)

1. **Hiver (`hiverhq.com`, 84/100, Priority A, Bengaluru)** — Active Bengaluru AI SDE & AI Forward Deployed Engineer hiring (`https://hiverhq.com/careers`, `jobs@hiverhq.com`). Package: `ai-workflow-engineering` (₹1,75,000 INR / 64.0% margin or $2,400 USD / 70.8% margin). Angle: fixed-scope AI agent reliability, prompt-injection & approval-gate audit. Contact strategy: locate engineering lead before any outreach; do not pitch `jobs@` cold as sales.
2. **Maxim AI (`getmaxim.ai`, 81/100, Priority A, Bengaluru)** — Lean 15-60 person Koramangala AI eval/observability startup actively hiring engineering/ops (`contact@getmaxim.ai`). Package: `ai-workflow-engineering` (₹1,75,000 INR / 64.0% margin). Angle: customer evaluation integration connectors & reliable workflow harness sprint. Strong speed-to-decision advantage due to compact team size.
3. **Rocketlane (`rocketlane.com`, 81/100, Priority A, Chennai)** — Agentic PSA with Nitro AI agents actively hiring AI implementation & forward-deployed engineers in Chennai (`https://careers.rocketlane.com/`). Package: `ai-workflow-engineering` (₹1,75,000 INR / 64.0% margin). Angle: customer onboarding workflow automation & guardrail QA sprint. Locate Head of AI Implementation before drafting outreach.
4. **FunnelKit (`funnelkit.com`, 81/100, Priority A, Rest of India)** — Preserved Phase 6 prospect; ships **live MCP integration** connecting ChatGPT, Claude & Cursor (`https://www.funnelkit.com`). Package: `ai-workflow-engineering` (₹1,75,000 INR / 64.0% margin). Angle: MCP tool-surface security, prompt-injection & reliability QA sprint. Locate Wisetr/FunnelKit leadership contact before drafting.
5. **Hevo Data (`hevodata.com`, 81/100, Priority A, Bengaluru)** — HSR Layout data-pipeline SaaS actively hiring Platform, AI Solution & LLM workflow roles (`https://hevodata.com/company/careers/`). Package: `ai-workflow-engineering` (₹1,75,000 INR / 64.0% margin). Angle: resilient connector / AI workflow evaluation sprint.

*Local Hosur SME wildcard (manual discovery option):* **MAE Technology** (`61/100`, `hr@maetechnology.com`, Director `+91 98651 26265` / Sales `+91 90425 61265` published on site) — local accessibility for a ₹1,25,000 `business-automation-integration` discovery call (without claiming internal pain prior to conversation).

---

## 5. Verification Gates

| Gate | Command | Result |
|---|---|---|
| API Lint | `uv run ruff check` (`api/`) | `All checks passed!` (`EXIT=0`) |
| Growth + Orchestration Tests (real Postgres 17, `0001-2400`) | `uv run pytest tests/growth/ --tb=short` | **`5 passed in 27.04s`** (`EXIT=0`, incl. `test_phase7_prospect_intel.py`) |
| Web Typecheck | `npm run typecheck` (`web/`) | `EXIT=0` |
| Web Lint | `npm run lint` (`web/`) | `EXIT=0` |
| Web Vitest | `npm test` (`web/`) | **`54/54` files, `422/422` tests passed** (`15.69s`, `EXIT=0`) |
| Hex Color Audit | `src/features/growth/*.tsx` | `HEX_MATCHES=0` |
| Web Production Build | `NEXT_DIST_DIR=.next-verify npm run build` | **`27/27` routes** (`Next.js 16.4.6` Turbopack, `EXIT=0`) |

**Database safety:** Preview servers (`localhost:3100`, `127.0.0.1:8100`) and `demarly_preview` stayed untouched. Pytest ran only on throwaway databases.

---

## 6. Blockers & Next Step

- **Live LLM autonomous research:** **`BLOCKED`** until `ROUTER_MODEL_BASE_URL` and `ROUTER_MODEL` (plus key) are configured.
- **Email OAuth sending:** **`BLOCKED`** until Gmail/Outlook/Composio credentials are configured.
- **Named decision-maker emails:** Missing for all 30 companies (conservative scoring reflects this honestly!).
- **Next checkpoint:** **Checkpoint 3 — Sales Execution** (versioned proposals/quotations, outreach approval workflows, follow-up & conversion tracking, and 10-question Founder Daily Revenue Briefing). Do **not** begin until Checkpoint 2 is committed.
