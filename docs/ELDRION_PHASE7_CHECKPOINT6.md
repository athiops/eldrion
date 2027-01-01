# Eldrion Phase 7 Checkpoint 6 — Top-5 Acquisition Dossiers, Delivery Readiness & Revenue Execution

**Date:** 2027-01-02
**Base commit:** `89d39ffbeb8d61eaaa69d3888cac27bc7529e138` (`89d39ff`, `main`)
**Migrations added:** None (reuses `1900`–`2600` cleanly; zero duplicate CRMs or runtimes)
**Actual revenue:** **`₹0` / `$0` booked, invoiced, and collected.** Zero real outreach emails sent, zero contracts signed.
**Operating playbook:** [ELDRION_PHASE7_REVENUE_EXECUTION.md](ELDRION_PHASE7_REVENUE_EXECUTION.md)

---

## 1. Strategic Revalidation & Honest Selection (Do NOT Chase Raw Score Alone)

Revalidating all 5 top-scoring prospects against current public information (2027-01-02) produced a crucial commercial correction: **Maxim AI** scored 81/100 in Checkpoint 2 on AI signals, *but sells Bifrost (its own Apache 2.0 LLM & MCP gateway) and AI evaluation tooling*. Pitching them AI governance audits lacks credibility — they are reclassified as a **partner/ecosystem defer**, not a buyer.

| Final Rank | Company | Disposition | Problem Relevance | Evidence Strength | Contact Access | Est. Value (INR) | Sales Cycle |
|---:|---|---|---|---|---|---:|---|
| **1** | **FunnelKit** | **Primary #1** | Very High (live MCP write surface) | High (public MCP + default-off write perms) | Medium (founder named; email unverified) | **₹1,75,000** (or ₹1.25L tighter sprint) | Short-Med |
| **2** | **Hiver** | **Secondary #1** | High (`$0.80`/res AI accuracy stake) | High (hiring + usage-based AI billing) | Low-Med (`jobs@` only; leader unverified) | **₹1,75,000** | Medium |
| **3** | **Rocketlane** | **Secondary #2** | High (Nitro AI + integrations) | High (`>$105M` Series C + Chennai hiring) | Low-Med (web form; warm intro best) | **₹1,25,000** | Med-Long |
| **4** | **Maxim AI** | **Defer (Partner)** | Overlap (sells Bifrost & evals) | High (direct category overlap) | High (`contact@getmaxim.ai`) | ₹0 | N/A |
| **5** | **Hevo Data** | **Defer (Backlog)** | Low-Med (strong internal infra) | Medium (general hiring only) | Low (form only) | ₹0 | Long |

*(Local offline SME backup outside the Top 5 SaaS dossiers: **MAE Technology**, Hosur — `hr@maetechnology.com`, Sales `+91 90425 61265`, Director `+91 98651 26265` published on site — candidate for a ₹1,25,000 `business-automation-integration` discovery call.)*

---

## 2. Five Revalidated Acquisition Dossiers (Facts vs Hypotheses vs Unknowns)

Full structured records live in `api/demarly/features/growth/acquisition_pack.py` and load idempotently via `POST /api/growth/acquisition-dossiers/seed`.

1. **FunnelKit (`funnelkit.com`) — Primary #1:** Owned by Wisetr Technology / Wisetr Inc.; Founder & CEO **Daman Jeet Singh** (WPBeginner Growth Fund backed). Live MCP integration connecting Claude, Cursor, and VS Code with write-access off by default. Pricing `$99.50–$299.50/yr`. *Hypothesis:* independent adversarial MCP prompt-injection & permission-boundary test harness. *Unknowns:* verified direct email, internal MCP QA depth, budget, urgency, interest.
2. **Hiver (`hiverhq.com`) — Secondary #1:** Dual tracks (Gmail & Omni incl. Outlook/WhatsApp). Usage-based **Frontline Agent** (`$0.80`/verified resolution, `$0.25`/handoff) + existing internal AI QA & Insights. Bengaluru AI SDE & Forward Deployed Engineer hiring (`jobs@hiverhq.com`). *Rule:* **Do NOT cold-pitch sales to `jobs@hiverhq.com`.** *Hypothesis:* independent pre-release adversarial email/tenant-isolation evaluation suite.
3. **Rocketlane (`rocketlane.com`) — Secondary #2:** Founded by Srikrishnan Ganesan, Vignesh Girishankar, Deepak Bala (Chennai + US); `$24M` Series B + `$60M` Series C (`>$105M` total). **Nitro AI Agents** + Salesforce/HubSpot/NetSuite/Snowflake/Workato integrations. *Hypothesis:* 3-week fixed-scope connector/overflow sprint (₹1,25,000) leveraging Chennai proximity.
4. **Maxim AI (`getmaxim.ai`) — Defer (Partner):** Founded 2023 by Vaibhavi Gangwar (CEO) & Akshay Deo (CTO). Sells AI evals, OpenTelemetry observability, and **Bifrost** (open-source Apache 2.0 LLM & MCP gateway). **Do NOT pitch audit consulting.** Keep as potential technology integration partner.
5. **Hevo Data (`hevodata.com`) — Defer (Backlog):** Founded 2017 by Manish Jethani & Sourabh Agarwal (`~$43M–$44.5M` raised, Peak XV/Chiratae/Qualgro). 150+ pre-built connectors. Strong internal platform team; defer until a specific customer-side integration opportunity emerges.

---

## 3. Three Tailored Commercial Draft Proposals (Status: `draft` Only)

Seeded strictly as `status = 'draft'`, `is_simulated = false` — **NOT submitted, NOT delivered, NOT won, NOT counted as revenue**:

| Target | Proposal Title | Currency & Price | Direct Cost (Labor + Infra + 3P) | Est. Margin (INR) | Payment Split |
|---|---|---:|---:|---:|---|
| **FunnelKit** | MCP Security, Prompt-Injection & Reliability Audit Sprint (4 wk) | **₹1,75,000** | `$700` (`$500+$100+$100`, ~₹63,000) | **64.0%** | 40% / 40% / 20% (₹70k / ₹70k / ₹35k) |
| **Hiver** | Frontline Agent Guardrail & Evaluation Sprint (4 wk) | **₹1,75,000** | `$700` (`$500+$100+$100`, ~₹63,000) | **64.0%** | 40% / 40% / 20% (₹70k / ₹70k / ₹35k) |
| **Rocketlane** | Customer Integration & Workflow Connector Sprint (3 wk) | **₹1,25,000** | `$480` (`$360+$70+$50`, ~₹43,200) | **65.4%** | 40% / 40% / 20% (₹50k / ₹50k / ₹25k) |

*Disclaimer: Benchmark-backed estimates ONLY (planning FX ₹90/USD). GST, indirect taxes, gateway fees, and client cloud/LLM tokens excluded. Customer willingness-to-pay is **unvalidated** until proposals are accepted.*

---

## 4. First-Customer Delivery Readiness Pack (14 Steps)

Implemented in `DELIVERY_READINESS_PLAYBOOK` (`acquisition_pack.py`) and rendered in `/growth` → **Acquisition & Delivery**:
1. Discovery & Requirements Checklist → 2. Technical Feasibility Assessment → 3. Solution Architecture Template (1-page ADR) → 4. Statement of Work (SOW) Structure → 5. Project Kickoff Checklist → 6. Delivery Plan & Milestone Tracker → 7. Engineering & QA Checklist → 8. Security & Privacy Review → 9. Customer Acceptance & Sign-Off → 10. Change-Request Process → 11. Deployment & Handover Checklist → 12. Support & Maintenance Plan (14-day warranty + optional ₹25k-₹45k/mo retainer) → 13. Invoice & Collection Milestones (bank UTR `evidence_ref` mandatory for `collected`) → 14. Post-Delivery Review & Retention.

---

## 5. Verification Gates

| Gate | Command | Result | Exit |
|---|---|---|---:|
| API Lint | `uv run ruff check` (`api/`) | `All checks passed!` | `0` |
| Growth + CP6 Tests (`0001-2600`) | `uv run pytest tests/growth/ --tb=short` | **`7 passed in 46.15s`** (incl. `test_phase7_checkpoint6.py`) | `0` |
| Prior Full API Regression (`89d39ff`) | `uv run pytest --tb=short` | **`1407 passed, 2 skipped in 789.32s`** (zero schema/migration changes since `89d39ff`) | `0` |
| Web Typecheck / Lint | `npm run typecheck && npm run lint` (`web/`) | Passed | `0` |
| Web Vitest | `npm test` (`web/`) | **`54/54` files, `422/422` tests passed** (`18.34s`) | `0` |
| Hex Color Audit | `src/features/growth/*.tsx` | `HEX_MATCHES=0` | `0` |
| Web Production Build | `NEXT_DIST_DIR=.next-verify npm run build` | **`27/27` routes** (`Next.js 16.4.6` Turbopack) | `0` |

**Live integration status:** LLM provider, Gmail/Outlook OAuth, and external agent handshakes remain **`BLOCKED` / `UNCONFIGURED`** (unchanged from Checkpoint 5). All external communications require explicit founder approval. `demarly_preview` and preview servers remained untouched.
