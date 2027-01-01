"""Canonical Phase 7 service packages for Eldrion Technology Services.

All pricing, effort, and cost figures are explicitly marked `benchmark_backed` (grounded in
published India/global agency ranges) — NOT validated Eldrion customer willingness-to-pay.
No package implies confirmed demand, booked contracts, or collected revenue.

Planning FX baseline for cross-currency unit-economics comparison ONLY: 90 INR = 1 USD
(published 2025-2026 macro commentary referenced ~95 INR/USD). Final INR/USD quotes require
explicit founder approval and live contractor/infrastructure cost verification.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

PLANNING_INR_PER_USD = Decimal("90")
FIRST_REVENUE_TARGET_INR = Decimal("100000")

PHASE7_SERVICE_PACKAGES: tuple[dict[str, Any], ...] = (
    {
        "package_key": "ai-workflow-engineering",
        "service_category": "ai_workflow",
        "name": "AI & Workflow Engineering — Pilot & Governance Sprint",
        "description": (
            "Fixed-scope 4-week engineering sprint delivering one production-grade AI workflow "
            "(document processing, triage/routing, internal BI synthesis, or agentic tool flow) "
            "with prompt-injection safeguards, audit logging, fallback handling, and evaluation metrics."
        ),
        "target_segment": "B2B SaaS & mid-market teams with repetitive manual triage or AI reliability gaps",
        "icp_summary": (
            "Engineering-led B2B SaaS startups and mid-market firms (15-300 staff) deploying or scaling "
            "LLM-enabled customer support, operations, or document workflows who need reliable guardrails."
        ),
        "target_industries": ["B2B SaaS", "FinTech", "Customer Operations", "Logistics & Supply Chain"],
        "company_size_fit": "15-300 employees (Series A-C or profitable mid-market)",
        "business_problem": (
            "Fragile prompt-only prototypes fail on edge cases, expose sensitive context, lack human-in-the-loop "
            "approval gates, or require heavy manual triage because error recovery and observability are missing."
        ),
        "buying_signals": (
            "Hiring AI/backend engineers; public AI agent/copilot launches; customer support volume growth; "
            "compliance/SOC2 initiatives requiring audit trails on automated decisions."
        ),
        "customer_outcomes": (
            "One measurable automated workflow running in staging/production with documented accuracy baseline, "
            "exception handling, token/cost visibility, security guardrails, and full team handover."
        ),
        "deliverables": [
            "Workflow discovery, failure-mode mapping, and architecture blueprint",
            "One implemented end-to-end AI workflow with schema validation & retry policies",
            "Prompt-injection hardening, tenant/data-isolation checks & audit log integration",
            "Human-in-the-loop approval gate and fallback routing for low-confidence outputs",
            "Baseline evaluation test suite, cost-per-run telemetry & operator runbook",
        ],
        "exclusions": [
            "Custom foundation model training or fine-tuning GPU clusters",
            "Ongoing client LLM token, cloud hosting, or third-party SaaS subscription fees",
            "Multi-department rollouts beyond the single scoped workflow",
            "Unverified regulatory certifications (SOC2/ISO legal sign-off)",
            "GST / applicable indirect taxes and payment gateway fees",
        ],
        "billing_model": "milestone",
        "currency": "INR",
        "price_usd": Decimal("2400.00"),
        "price_inr": Decimal("175000.00"),
        "estimated_cost_usd": Decimal("500.00"),  # Direct baseline labor (~56h founder/India delivery basis)
        "infra_cost_usd": Decimal("100.00"),  # Staging cloud, DB & evaluation sandbox
        "third_party_cost_usd": Decimal("100.00"),  # Dev/eval LLM API tokens & tooling
        "target_margin_pct": Decimal("60.00"),
        "delivery_hours_est": Decimal("56.00"),
        "timeline_weeks": 4,
        "payment_milestones": [
            {"label": "Kickoff & discovery blueprint", "pct": 40, "trigger": "On SOW signature"},
            {"label": "Working workflow demo & evaluation report", "pct": 40, "trigger": "Staging UAT completion"},
            {"label": "Production handover & runbook", "pct": 20, "trigger": "Acceptance sign-off"},
        ],
        "delivery_risks": (
            "Client API access delays; poor input document quality; scope expansion into extra workflows; "
            "external contractor rates ($25-$45/hr) reducing margin below 60% if founder capacity is exceeded."
        ),
        "differentiation": (
            "100% client IP ownership (no proprietary wrapper lock-in), built-in security/approval guardrails "
            "from day one, and transparent cost/latency telemetry — delivered in 4 weeks."
        ),
        "pricing_status": "benchmark_backed",
        "evidence_basis": (
            "India intermediate AI workflow pilot benchmark: ₹1.5L-₹4.0L; global boutique single/intermediate pilot: "
            "$3k-$7k (up to $10k-$25k for deeper CRM/RAG). Eldrion INR price ₹1,75,000 (~$1,944 at ₹90/USD) and "
            "global price $2,400 sit near the lower-entry tier to win first paying customer. "
            "ASSUMPTION: Eldrion customer willingness-to-pay is UNVALIDATED until proposals are accepted. "
            "Baseline direct labor cost assumes founder/early-India rate (~$8.93/hr); re-quote if subcontracting."
        ),
        "benchmark_sources": [
            "https://zyporixsolutions.in",
            "https://mnbresearch.com",
            "https://kizzyconsulting.com",
            "https://artomation.in",
            "https://elevaitelabs.in",
        ],
    },
    {
        "package_key": "custom-software-engineering",
        "service_category": "custom_software",
        "name": "Custom Software Engineering — Lean MVP & Platform Sprint",
        "description": (
            "Fixed-scope 8-week engineering engagement to design, build, test, and hand over a lean "
            "B2B web application, internal operational platform, SaaS MVP, or hardened backend API service."
        ),
        "target_segment": "Founders, product teams, and mid-market operators shipping new internal or B2B software",
        "icp_summary": (
            "Early-stage B2B startups (pre-seed to Series A) and mid-market Indian/global businesses replacing "
            "spreadsheet operations or launching a focused revenue-generating web product."
        ),
        "target_industries": ["B2B SaaS", "Manufacturing Operations", "Professional Services", "E-Commerce Enablement"],
        "company_size_fit": "10-250 employees",
        "business_problem": (
            "Internal bottlenecks live across disconnected spreadsheets, legacy CRUD tools slow teams down, "
            "or founding teams lack senior full-stack capacity to ship a tested, maintainable MVP quickly."
        ),
        "buying_signals": (
            "New product line announcements; hiring delays for full-stack/backend roles; legacy tool replacement "
            "initiatives; manual Excel-heavy workflows slowing order/delivery operations."
        ),
        "customer_outcomes": (
            "Deployable, tested web application or API with relational schema, auth/RBAC, CI checks, "
            "automated test coverage, documentation, and full repository ownership."
        ),
        "deliverables": [
            "PRD, technical architecture decision record, DB schema & API contract",
            "Responsive web frontend or backend API implementation (up to 4 core user workflows)",
            "Authentication, workspace/role isolation, input validation & error handling",
            "Automated unit/integration tests, lint, typecheck & basic security review",
            "Containerized deployment setup, handover docs & 14-day defect warranty",
        ],
        "exclusions": [
            "Native iOS/Android mobile applications (priced separately)",
            "High-compliance FinTech/HIPAA regulatory certification audits",
            "Ongoing feature development beyond the 14-day defect warranty",
            "Client cloud hosting, domains, email providers & paid API licenses",
            "GST / applicable indirect taxes and payment gateway fees",
        ],
        "billing_model": "milestone",
        "currency": "INR",
        "price_usd": Decimal("5200.00"),
        "price_inr": Decimal("375000.00"),
        "estimated_cost_usd": Decimal("1200.00"),  # ~120h baseline labor
        "infra_cost_usd": Decimal("150.00"),  # Staging env, CI & test DB
        "third_party_cost_usd": Decimal("100.00"),  # Dev tooling & test assets
        "target_margin_pct": Decimal("60.00"),
        "delivery_hours_est": Decimal("120.00"),
        "timeline_weeks": 8,
        "payment_milestones": [
            {"label": "PRD & architecture sign-off", "pct": 30, "trigger": "On SOW signature"},
            {"label": "Core workflow vertical slice", "pct": 30, "trigger": "Week 4 demo"},
            {"label": "QA, security & staging release", "pct": 30, "trigger": "Week 7 UAT ready"},
            {"label": "Production handover & docs", "pct": 10, "trigger": "Acceptance sign-off"},
        ],
        "delivery_risks": (
            "Unbounded feature requests (scope creep); delayed stakeholder feedback delaying Week 4/7 demos; "
            "legacy data migration complexity; margin erosion if subcontracted without repricing."
        ),
        "differentiation": (
            "Production-quality engineering standards (strict typing, real-DB tests, tenant isolation, clean CI) "
            "rather than fragile no-code demos — full code ownership handed over to the client."
        ),
        "pricing_status": "benchmark_backed",
        "evidence_basis": (
            "India lean B2B SaaS/web MVP agency benchmark: ₹3.0L-₹10.0L (~$3.2k-$10.5k); typical T&M rates "
            "$15-$45/hr. Eldrion ₹3,75,000 (~$4,167 at ₹90/USD) / $5,200 global package sits in the lower-mid "
            "benchmark band to remain competitive for an initial flagship engagement. "
            "ASSUMPTION: Eldrion willingness-to-pay is UNVALIDATED. Direct labor baseline ($10/hr) reflects "
            "founder/early-India cost structure; adjust quote upward if external senior engineers are hired."
        ),
        "benchmark_sources": [
            "https://codingclave.com",
            "https://aiiqa.com",
            "https://itmtb.com",
            "https://hubblemind.com",
        ],
    },
    {
        "package_key": "business-automation-integration",
        "service_category": "automation_integration",
        "name": "Business Automation & Technology Integration Sprint",
        "description": (
            "Fixed-scope 3-week integration sprint connecting up to 3 existing business systems "
            "(CRM, ERP/Tally/Zoho, ticketing, billing, reporting, or webhooks) with robust retry queues, "
            "exception alerting, audit trails, and operational dashboards."
        ),
        "target_segment": "Mid-market businesses & growing B2B teams eliminating manual data sync across tools",
        "icp_summary": (
            "Indian mid-market firms (₹5 Cr-₹50 Cr+ revenue profile) and B2B SaaS operations teams wasting "
            "staff hours manually reconciling leads, orders, invoices, or support tickets across SaaS/ERP tools."
        ),
        "target_industries": ["Manufacturing & Auto-Components", "B2B SaaS Ops", "Distribution", "Logistics"],
        "company_size_fit": "20-500 employees",
        "business_problem": (
            "Leads, orders, invoices, and operational updates sit siloed across CRMs, accounting/ERP tools, "
            "email, and spreadsheets — causing missed follow-ups, billing delays, and manual entry errors."
        ),
        "buying_signals": (
            "Hiring ops/revops coordinators; visible multi-tool stacks (CRM + ERP + support desk); "
            "high inbound inquiry volume; expansion across plants/locations requiring unified reporting."
        ),
        "customer_outcomes": (
            "Automated, idempotent sync across up to 3 systems with human exception handling, failure alerts, "
            "reconciliation reporting, and zero vendor lock-in (client owns workflows & code)."
        ),
        "deliverables": [
            "End-to-end process map, API feasibility check & field mapping specification",
            "Production integration workflows connecting up to 3 systems (e.g., CRM <-> ERP <-> Slack/Email)",
            "Idempotency keys, retry/backoff handling & dead-letter failure alerting",
            "Operational status & reconciliation summary report",
            "Deployment documentation, secrets checklist & team walkthrough",
        ],
        "exclusions": [
            "Third-party iPaaS licenses (Zapier/Make), cloud VPS, or ERP/CRM seat fees",
            "Dirty historical data cleansing exceeding 1 sample dataset",
            "Custom ERP kernel modifications without documented APIs/webhooks",
            "WhatsApp/telecom per-message utility charges",
            "GST / applicable indirect taxes and payment gateway fees",
        ],
        "billing_model": "milestone",
        "currency": "INR",
        "price_usd": Decimal("1800.00"),
        "price_inr": Decimal("125000.00"),
        "estimated_cost_usd": Decimal("360.00"),  # ~40h baseline labor
        "infra_cost_usd": Decimal("70.00"),  # Staging runner/VPS test instance
        "third_party_cost_usd": Decimal("50.00"),  # Integration sandbox / webhook testing
        "target_margin_pct": Decimal("60.00"),
        "delivery_hours_est": Decimal("40.00"),
        "timeline_weeks": 3,
        "payment_milestones": [
            {"label": "Process map & API contract", "pct": 40, "trigger": "On SOW signature"},
            {"label": "Integration UAT across 3 systems", "pct": 40, "trigger": "Parallel-run verification"},
            {"label": "Go-live & runbook handover", "pct": 20, "trigger": "Acceptance sign-off"},
        ],
        "delivery_risks": (
            "Undocumented legacy APIs or rate limits; missing admin sandbox credentials from client; "
            "edge-case data inconsistencies adding 30-40% exception-handling effort."
        ),
        "differentiation": (
            "Resilient engineering (idempotency, error queues, audit logs, self-hosted/open-source friendly) "
            "versus brittle happy-path scripts or expensive high-volume iPaaS task bills."
        ),
        "pricing_status": "benchmark_backed",
        "evidence_basis": (
            "India BPA benchmarks: targeted workflow pilot ₹25k-₹1.5L; multi-process mid-market ₹5L-₹15L. "
            "Eldrion ₹1,25,000 (~$1,389 at ₹90/USD) / $1,800 global sprint is intentionally positioned as the "
            "fastest entry offer crossing the ₹1,00,000 first-revenue milestone on a single client. "
            "ASSUMPTION: Eldrion willingness-to-pay is UNVALIDATED. Baseline labor ($9/hr) assumes founder/early-"
            "India delivery; re-price before delegating to external contractors."
        ),
        "benchmark_sources": [
            "https://artomation.in",
            "https://rovista.in",
            "https://zenthos.in",
            "https://mdqualityapps.com",
        ],
    },
)
