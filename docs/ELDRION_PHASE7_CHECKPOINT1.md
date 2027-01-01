# Eldrion Phase 7 Checkpoint 1 — Commercial Readiness

**Date:** 2027-01-02
**Base commit:** `fd353f96db1c69cc5e7a270f7a2167127c6e0a7b` (`fd353f9`, `main`)
**Migration:** `db/migrations/2300_eldrion_phase7_commercial.sql` (strictly additive & idempotent)
**Commercial goal:** First paying customer and first **₹1,00,000** in genuinely collected revenue.
**Actual revenue at Checkpoint 1:** **`₹0` / `$0` booked, invoiced, and collected.**

---

## 1. Phase 6 Commercial Readiness Audit & Gaps Found

Before adding Phase 7 functionality, the existing `growth` module (`1900_eldrion_growth.sql`, `2200_eldrion_phase6_revenue.sql`, `api/demarly/features/growth/`) and Phase 6 release audit (`docs/ELDRION_PHASE6_RELEASE_AUDIT.md`) were inspected.

| Gap | Risk | Resolution in Checkpoint 1 |
|---|---|---|
| `growth_offers` lacked structured commercial package fields (ICP, industries, problem, buying signals, outcomes, deliverables, exclusions, timeline, payment milestones, risks, differentiation, INR price, benchmark sources) | Offers could not function as complete commercial service packages | Added additive columns + unique partial index `(tenant_id, package_key)` in `2300_eldrion_phase7_commercial.sql` |
| Single `estimated_cost_usd` ignored infra & third-party costs | Gross margins could be overstated when cloud/API tokens are involved | Added `infra_cost_usd` and `third_party_cost_usd`; `_decorate_offer()` now computes `total_cost_usd = labor + infra + third_party` |
| Cross-currency margin gap (USD vs INR) | INR package quotes could appear healthy using USD selling price benchmarks | Added explicit `price_inr` and independent INR gross margin & hourly-rate calculations (`PLANNING_INR_PER_USD = 90`) |
| No validation on `payment_milestones` or `validated_market` pricing | Broken quotes or unbacked "validated" pricing claims | Pydantic + DB CHECK enforce milestones summing to `100%` and `validated_market` requiring non-empty `evidence_basis` |
| Offer pricing/discounts lacked founder approval lock & `actor_id` audit | Unauthorized price edits or unattributed offer changes | Added `PATCH /api/growth/offers/{id}` (resets approval on price/cost change), `POST /api/growth/offers/{id}/request-pricing-approval` (`finance` locked `exec_decisions`), and real `actor_id` logging |
| `growth_revenue_ledger` lacked `refund`, `delivery_cost`, `operating_cost`, `forecast`, `proposed` | Cannot cleanly separate forecast/proposed/booked/invoiced/collected/refunds/gross profit/net profit | Expanded CHECK constraint + required `evidence_ref` for **both** `collected` and `refund`; updated `revenue_summary()` with `actual_gross_profit_usd`, `actual_net_profit_usd`, and ₹1,00,000 target tracking |

---

## 2. Benchmark Demand & Pricing Research (2025-2026)

Public agency and consulting pricing benchmarks collected before defining packages:

| Category | India Benchmark | Global Benchmark | Source Domains |
|---|---|---|---|
| **AI Workflow Pilot / Automation** | ₹10k-₹50k audit; ₹20k-₹75k single workflow; **₹1.5L-₹4.0L** intermediate CRM/ERP/RAG pilot; ₹20k-₹50k/mo retainer | $150-$300/hr advisory; **$3k-$7k** single workflow; $10k-$25k intermediate pilot | `zyporixsolutions.in`, `mnbresearch.com`, `kizzyconsulting.com`, `artomation.in`, `elevaitelabs.in` |
| **Custom Software / Lean SaaS MVP** | **₹3.0L-₹10.0L** lean B2B web/SaaS MVP; ₹60k-₹1.0L/mo mid-tier / ₹1.2L-₹2.0L/mo senior retainer | **$15-$45/hr** India-delivery T&M (~$3.2k-$10.5k lean MVP equivalent) | `codingclave.com`, `aiiqa.com`, `itmtb.com`, `hubblemind.com` |
| **Business Process Automation & Integration** | ₹25k-₹1.5L targeted pilot; **₹5L-₹15L** multi-process mid-market; ₹15k-₹50k/mo retainer | $20-$50/hr India integration architect | `artomation.in`, `rovista.in`, `zenthos.in`, `mdqualityapps.com` |

**Explicit Macro Assumption:** Planning FX baseline is **`₹90 = $1 USD`** for cost comparison only (published macro commentary cited ~₹95/USD). **Customer willingness-to-pay for Eldrion itself is `UNVALIDATED`** — all three packages are explicitly labeled `pricing_status = "benchmark_backed"` (not `"validated_market"`) until real proposals are accepted.

---

## 3. Three Commercially Defensible Eldrion Service Packages

Defined canonically in `api/demarly/features/growth/offers_catalog.py` and seeded idempotently via `POST /api/growth/offers/seed-phase7` (never overwrites founder-edited offers).

| Package Key | Name | Timeline / Effort | INR List Price | USD List Price | Direct Cost (Labor + Infra + 3P) | Margin (INR / USD) | Milestones |
|---|---|---:|---:|---:|---:|---:|---|
| `ai-workflow-engineering` | AI & Workflow Engineering - Pilot & Governance Sprint | 4 wk / 56 h | **₹1,75,000** | **$2,400** | **$700** (`$500 + $100 + $100`, ~₹63,000) | **64.0% / 70.8%** | 40% / 40% / 20% |
| `custom-software-engineering` | Custom Software Engineering - Lean MVP & Platform Sprint | 8 wk / 120 h | **₹3,75,000** | **$5,200** | **$1,450** (`$1,200 + $150 + $100`, ~₹1,30,500) | **65.2% / 72.1%** | 30% / 30% / 30% / 10% |
| `business-automation-integration` | Business Automation & Technology Integration Sprint | 3 wk / 40 h | **₹1,25,000** | **$1,800** | **$480** (`$360 + $70 + $50`, ~₹43,200) | **65.4% / 73.3%** | 40% / 40% / 20% |

**Commercial notes:**
- **Every single package crosses ₹1,00,000 on 1 paying customer.**
- Direct labor cost baseline assumes founder/early-India delivery (~$9-$10/hr). If subcontracted to senior external engineers ($25-$45/hr), costs must be updated and `below_target_margin` (<60%) will trigger automatically.
- All packages explicitly exclude GST/indirect taxes, payment gateway fees, ongoing client cloud/LLM/iPaaS subscriptions, native mobile apps, and regulatory certifications (SOC2/ISO legal sign-off).
- Each package includes explicit `deliverables`, `exclusions`, `icp_summary`, `target_industries`, `business_problem`, `buying_signals`, `customer_outcomes`, `delivery_risks`, `differentiation`, and `benchmark_sources`.

---

## 4. API & UI Integration

### New / Updated Backend Endpoints (`api/demarly/features/growth/`)
- `POST /api/growth/offers/seed-phase7` — idempotently seeds the 3 packages without overwriting edits (company workspaces only; `403` on Personal).
- `POST /api/growth/offers` — accepts full commercial package schema, validates milestones sum = 100% and `validated_market` evidence basis, logs `growth.offer.created` with real `actor_id`.
- `PATCH /api/growth/offers/{offer_id}` — updates offer; changing price, currency, or cost resets `pricing_approval_status` to `draft` and clears `pricing_decision_id`; logs `growth.offer.updated`.
- `POST /api/growth/offers/{offer_id}/request-pricing-approval` — creates a locked `finance` decision in `exec_decisions` (`requires_founder_approval = true`).
- `GET /api/growth/revenue/summary` — returns strictly distinct `forecast_usd`, `proposed_usd`, `booked_usd`, `invoiced_usd`, `collected_usd`, `refunds_usd`, `net_collected_usd`, `receivables_usd`, `delivery_cost_usd`, `operating_cost_usd`, `gross_margin_usd`, `actual_gross_profit_usd`, `actual_net_profit_usd`, `simulated_excluded_usd`, and ₹1,00,000 `target_progress_pct`.

### Minimal UI Update (`web/src/features/growth/revenue-view.tsx`)
- Offers tab displays USD & INR list prices, multi-line cost breakdown (`L` / `I` / `3P`), dual-currency gross margin badges, `pricing_status` pill, **Seed Phase 7 packages** action, and **Request approval** button.
- Semantic tokens only (`0` raw hex colors).

---

## 5. Verification Results

*(Updated immediately after final post-edit runs complete.)*

| Gate | Command | Result |
|---|---|---|
| API Lint | `uv run ruff check` (`api/`) | `All checks passed!` (`EXIT=0`) |
| Growth Regression (real Postgres 17, `0001-2300`) | `uv run pytest tests/growth/ --tb=short` | **`3 passed in 21.44s`** (`EXIT=0`, incl. `test_phase7_commercial.py`) |
| Web Typecheck | `npm run typecheck` (`web/`) | `EXIT=0` |
| Web Lint | `npm run lint` (`web/`) | `EXIT=0` |
| Web Vitest | `npm test` (`web/`) | **`54/54` files, `422/422` tests passed** (`20.48s`, `EXIT=0`) |
| Hex Color Audit | `src/features/growth/*.tsx` | `HEX_MATCHES=0` |
| Web Production Build | `NEXT_DIST_DIR=.next-verify npm run build` | **`27/27` routes** (`Next.js 16.4.6` Turbopack, `EXIT=0`) |

**Database safety:** Running preview servers (`http://localhost:3100`, `http://127.0.0.1:8100`) and `demarly_preview` were **not** reset, dropped, or modified. All pytest runs used isolated throwaway databases.

---

## 6. Known Limitations & Next Step

- **Actual commercial status:** Still **`₹0` collected revenue** — no outreach has been sent, no contracts signed, no external commitments made.
- **External live credentials:** LLM provider, Gmail/Outlook OAuth, GitHub, and Vercel remain `BLOCKED` (unset).
- **Pricing validation:** Eldrion package pricing is `benchmark_backed`, not `validated_market`. Only real customer acceptances upgrade pricing status.
- **Next checkpoint:** **Checkpoint 2 — Prospect Intelligence** (30-company evidence-backed pipeline preserving Hiver & FunnelKit + transparent 10-factor scoring engine with stale flags). Do **not** begin until Checkpoint 1 is committed cleanly.
