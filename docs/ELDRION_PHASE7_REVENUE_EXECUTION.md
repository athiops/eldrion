# Eldrion — Revenue Execution Playbook (Path to First ₹1,00,000 Collected)

**Status:** Operational Blueprint | **Actual Collected Revenue:** **`₹0`** | **Target:** **`₹1,00,000`**
**Rule:** Stop building software features until real customer conversations are happening. **One signed sprint closes the entire ₹1,00,000 target.**

---

## 1. The Revenue Math (Zero Fluff)

| Package | Selling Price (INR) | Est. Direct Cost (@ ₹90/USD) | Gross Profit | Deals to ₹1,00,000 | First Milestone Cash |
|---|---:|---:|---:|---:|---:|
| **Business Automation & Integration Sprint** (3 wk) | **₹1,25,000** | ~₹43,200 | ~₹81,800 (65.4%) | **1 deal** | **₹50,000** (40% kickoff) |
| **AI & Workflow Engineering Sprint** (4 wk) | **₹1,75,000** | ~₹63,000 | ~₹1,12,000 (64.0%) | **1 deal** | **₹70,000** (40% kickoff) |
| **Custom Software MVP Sprint** (8 wk) | **₹3,75,000** | ~₹1,30,500 | ~₹2,44,500 (65.2%) | **1 deal** | **₹1,12,500** (30% kickoff) |

*(Note: GST, payment fees, and external contractor markups are extra; verify cash flow before subcontracting.)*

---

## 2. 4-Week Execution Sprint (Founder-Led)

### Week 1 — Unlock Channels & Start 3 Real Conversations
1. **Configure `.env` (30 min):** Add `ROUTER_MODEL_*` (LLM) and `GMAIL_CLIENT_ID` / `COMPOSIO_API_KEY` (Eldrion business mailbox, strictly separate from Personal email). Verify via `POST /api/executives/provider-test`.
2. **Primary #1 — FunnelKit (Gurugram/NCR):**
   - Manually locate a verified public contact route for **Daman Jeet Singh** (Founder & CEO) or product engineering leadership (do **not** guess emails or spam `support`).
   - Send **1 founder-approved, concise, factual note** referencing FunnelKit's live MCP write-permission design and offering a short 15-min technical exchange (no unverified bug claims, no generic sales pitch).
3. **Secondary #1 — Hiver (Bengaluru):**
   - Locate a VP Engineering / Head of AI profile publicly (do **not** cold-pitch `jobs@hiverhq.com`).
   - Reference Frontline Agent's usage-based resolution economics (`$0.80/res`) and offer an independent adversarial email-injection eval sample.
4. **Local Backup — MAE Technology (Hosur):**
   - Call published Sales (`+91 90425 61265`) or Director (`+91 98651 26265`) line for a **pure discovery conversation** about order/QA/dispatch automation (₹1,25,000 sprint option). *Zero assumptions about internal problems beforehand.*

### Week 2 — Discovery & Warm Chennai Outreach
5. **Run discovery calls** using the exact questions in `acquisition_pack.py` (never pitch price before confirming a real, owned pain point and deadline!).
6. **Secondary #2 — Rocketlane (Chennai):** Seek a warm Chennai founder/SaaS ecosystem intro to Rocketlane's AI Implementation / Partner team rather than cold-emailing a Series C org.
7. Log every real send, reply, meeting, and objection in `/growth` (`POST /api/growth/sales-events`). Follow up once on Day 4 and Day 9 max — stop on rejection.

### Week 3 — Scoped Proposal & Signed SOW
8. For any confirmed pain point, customize the matching draft proposal in `/growth` → **Sales Execution**, run margin check (`>=60%`), obtain founder approval, deliver, and agree exact **40% / 40% / 20% payment milestones**.
9. Do **not** drop price without reducing scope proportionally. Offer a tighter ₹1,25,000 3-week pilot instead of discounting ₹1,75,000 work below margin.

### Week 4 — Kickoff Deposit & First Delivery
10. Send GST-compliant kickoff invoice (40%: **₹50,000–₹70,000**). Do **not** start coding until deposit clears.
11. Record `collected` in `growth_revenue_ledger` **strictly with bank UTR / wire `evidence_ref`**.
12. Execute Weeks 1–4 of the **14-step First-Customer Delivery Readiness Pack**, hit UAT sign-off, collect remaining 40% + 20% → **₹1,25,000–₹1,75,000 collected (target exceeded!)**.

---

## 3. Daily 20-Minute Founder Operating Cadence

Open `/growth` → **Acquisition & Delivery** and **Sales Execution**:
1. Check `GET /api/growth/revenue-execution` (`Actual vs Forecast vs Target vs Blocked`).
2. Review any **warm replies** first (always highest ROI).
3. Clear **overdue follow-ups** and **pending founder approvals**.
4. Advance **one** verified prospect action today (contact research, draft review, or discovery prep).
5. Close every week by recording lost reasons truthfully (`price`, `timing`, `budget`, `missing_capability`, `competition`, `trust`, `poor_qualification`, `no_response`).

---

## 4. Hard Rules (Never Violate)

- **No mass email** and **no guessed email addresses**.
- **No external send, discount, proposal, or contract without founder approval.**
- **Do not pitch Maxim AI as a service buyer** (they sell Bifrost & evals — partner only).
- **Never count proposals, pipeline, forecasts, or invoices as collected cash.**
- **Stop after collecting ₹1,00,000? No** — immediately offer the optional **₹25,000–₹45,000/mo monitoring & optimization retainer** to build recurring revenue and ask for one written case study/referral.
