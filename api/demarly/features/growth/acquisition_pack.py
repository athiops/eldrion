"""Phase 7 Checkpoint 6: Top-5 Acquisition Dossiers, Comparison, 3 Draft Proposals & Delivery Pack.

Reuses existing `growth_companies`, `growth_offers`, `growth_proposals`, `growth_pipeline_items`,
`growth_sales_events`, `exec_decisions`, and `activity_log`. Zero duplicate CRMs or runtimes.
Zero fabricated contacts, budgets, customer interest, contracts, invoices, or revenue.

Strict provenance separation inside every dossier:
- `verified_facts`: externally sourced public facts with URLs
- `public_inferences`: cautious deductions from public facts
- `eldrion_hypotheses`: potential opportunities to validate during discovery (NEVER facts!)
- `unknowns`: explicitly unverified budget, authority, urgency, interest, and procurement details
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from demarly import db
from demarly.activity import log_activity
from demarly.features.executives import service as exec_service
from demarly.safety import wrap_untrusted

from . import sales_execution
from . import service as growth_service
from .offers_catalog import FIRST_REVENUE_TARGET_INR, PLANNING_INR_PER_USD

_FX = float(PLANNING_INR_PER_USD)
_REVALIDATION_DATE = "2027-01-02"

TOP5_DOSSIERS: tuple[dict[str, Any], ...] = (
    {
        "rank_final": 1,
        "disposition": "pursue_primary",
        "company_name": "FunnelKit",
        "normalized_domain": "funnelkit.com",
        "website": "https://www.funnelkit.com",
        "industry": "B2B SaaS / Marketing Automation & E-Commerce (WordPress/WooCommerce)",
        "location": "Gurugram/NCR, India (Wisetr Technology / Wisetr Inc.)",
        "product_summary": (
            "WooCommerce Funnel Builder, CRM/Automations, Sliding Cart, and live MCP server "
            "connecting Claude, Cursor, and VS Code to store analytics and funnel actions."
        ),
        "recommended_offer_key": "ai-workflow-engineering",
        "verified_facts": [
            (
                "Owned by Wisetr Inc. / Wisetr Technology; Founder & CEO is Daman Jeet Singh "
                "(WPBeginner Growth Fund backed)."
            ),
            "Ships live Model Context Protocol (MCP) integration connecting Claude, Cursor, and VS Code.",
            "Write-access in FunnelKit MCP requires explicit permissions and defaults to off.",
            "Pricing spans $99.50/yr (Basic) to $299.50/yr (Elite, up to 30 sites).",
            "Public support desk hosted at https://www.funnelkit.com/support.",
        ],
        "public_inferences": [
            "Leaner product org (50-150 staff profile) than Series C SaaS firms, suggesting shorter vendor review.",
            "Active MCP write-action surface makes security, prompt-injection, and approval QA product-relevant.",
        ],
        "eldrion_hypotheses": [
            "An independent 4-week MCP security, prompt-injection, and reliability QA harness could reduce "
            "write-action regression risk before broader agency/Elite rollouts (UNCONFIRMED hypothesis).",
        ],
        "decision_maker_public": "Daman Jeet Singh (Founder & CEO, publicly named on company/ecosystem profiles)",
        "public_contact_channels": [
            "https://www.funnelkit.com/support (official support desk — do NOT pitch aggressively)",
            "Public founder/leadership LinkedIn profile (verify manually before drafting message)",
        ],
        "source_urls": [
            "https://www.funnelkit.com",
            "https://www.funnelkit.com/support",
        ],
        "evidence_date": _REVALIDATION_DATE,
        "confidence": "high",
        "buying_signals": [
            "Live MCP product release requiring ongoing tool-permission and safety hardening.",
            "India hiring across AI Engineering, React, and PHP listed on tech job boards.",
        ],
        "unknowns": [
            "Verified direct business email for Founder/Head of Product.",
            "Whether MCP QA/security is already fully covered internally.",
            "Budget, urgency, buying interest, and external vendor approval process.",
        ],
        "objections_and_responses": [
            {
                "objection": "Our engineering team handles MCP security internally.",
                "response": (
                    "Totally reasonable. Our fixed-scope 4-week audit is designed as an independent "
                    "adversarial test pass (prompt-injection, permission boundaries, write-action gating) "
                    "with full repo handover — zero ongoing retainer obligation."
                ),
            },
            {
                "objection": "₹1.75L feels high for a WordPress plugin vendor sprint.",
                "response": (
                    "We can scope a tighter ₹1.25L 3-week MCP reliability & test-harness sprint focused "
                    "strictly on top write-action tools, keeping total ownership with FunnelKit."
                ),
            },
        ],
        "discovery_questions": [
            "Which FunnelKit MCP write tools carry the highest blast radius if triggered incorrectly on a live store?",
            "Do you currently run automated adversarial prompt-injection and permission-boundary tests in CI?",
            "Are agency Elite users asking for stronger audit logs or approval previews on MCP actions?",
            "If an external specialist delivered a reproducible test suite in 3-4 weeks, who owns sign-off?",
        ],
        "recommended_next_action": (
            "Founder manually locates verified public contact channel for FunnelKit product/engineering leadership "
            "and reviews the tailored draft proposal before approving any outreach."
        ),
        "rationale_summary": (
            "Best first-customer balance: direct overlap with Eldrion's real MCP/security/approval moat, "
            "no competing internal governance product, reachable founder-led company profile, and sprint "
            "price (₹1.25L-₹1.75L) realistic for a profitable WP product company."
        ),
    },
    {
        "rank_final": 2,
        "disposition": "pursue_secondary",
        "company_name": "Hiver",
        "normalized_domain": "hiverhq.com",
        "website": "https://hiverhq.com",
        "industry": "B2B SaaS / Agentic Customer Service",
        "location": "Bengaluru, India (US corporate presence: San Jose, CA)",
        "product_summary": (
            "Hiver in Gmail & Hiver Omni (Outlook/WhatsApp/voice/social) with Frontline Agent "
            "($0.80/verified resolution, $0.25/handoff), Assist Agent/Copilot, and AI QA & Insights."
        ),
        "recommended_offer_key": "ai-workflow-engineering",
        "verified_facts": [
            "Dual tracks: Hiver in Gmail (extension) and Hiver Omni (standalone incl. Outlook/WhatsApp).",
            "Usage-based AI monetization: Frontline Agent ~$0.80 per verified resolution, $0.25 per handoff.",
            "Already ships AI QA & Insights module inside the platform.",
            "Actively hiring AI SDE / Full Stack & AI Forward Deployed Engineers in Bengaluru.",
            "Public careers email: jobs@hiverhq.com (https://hiverhq.com/careers).",
        ],
        "public_inferences": [
            "Per-resolution AI pricing makes wrong autonomous replies and prompt injections directly costly.",
            "Forward-deployed AI hiring signals customer-specific setup/reliability workload.",
        ],
        "eldrion_hypotheses": [
            "An independent evaluation & adversarial red-team sprint for Frontline Agent handoff thresholds "
            "could complement Hiver's internal AI QA (UNCONFIRMED hypothesis).",
        ],
        "decision_maker_public": "None publicly verified (target role: VP Engineering / Head of AI)",
        "public_contact_channels": [
            "https://hiverhq.com/careers (verified careers email jobs@hiverhq.com — DO NOT cold-pitch sales here)",
            "Official Hiver website contact/partner route (verify AI leadership contact manually)",
        ],
        "source_urls": [
            "https://hiverhq.com",
            "https://hiverhq.com/careers",
        ],
        "evidence_date": _REVALIDATION_DATE,
        "confidence": "high",
        "buying_signals": [
            "Active Bengaluru hiring for AI SDE and AI Forward Deployed Engineers.",
            "Public usage-based billing tied to verified autonomous resolutions.",
        ],
        "unknowns": [
            "Named AI/engineering leader and verified direct business email.",
            "Internal test/eval coverage inside Hiver's existing AI QA team.",
            "Budget, procurement timeline, and buying interest.",
        ],
        "objections_and_responses": [
            {
                "objection": "We already built AI QA & Insights internally.",
                "response": (
                    "Understood — we would not duplicate your product QA. Our focus is pre-release "
                    "adversarial testing (injection, cross-tenant data leak, refund/commitment guardrails) "
                    "delivered as automated CI regression tests."
                ),
            },
        ],
        "discovery_questions": [
            "How do you gate whether Frontline Agent resolves autonomously versus handing off at $0.25?",
            "What adversarial prompt-injection or cross-inbox leak checks run before prompt/model updates?",
            "Where do Forward Deployed Engineers spend the most manual setup time on Omni deployments?",
        ],
        "recommended_next_action": (
            "Locate an AI/Engineering leader via public profiles; do NOT send sales outreach to jobs@hiverhq.com."
        ),
        "rationale_summary": (
            "Strong secondary opportunity: clear financial link between AI reliability and revenue ($0.80/res). "
            "Ranked #2 behind FunnelKit because Hiver is larger and already builds internal AI QA."
        ),
    },
    {
        "rank_final": 3,
        "disposition": "pursue_secondary",
        "company_name": "Rocketlane",
        "normalized_domain": "rocketlane.com",
        "website": "https://www.rocketlane.com",
        "industry": "B2B SaaS / Agentic PSA & Customer Onboarding",
        "location": "Chennai, India & US",
        "product_summary": (
            "Agentic PSA platform with Rocketlane Nitro AI agents (Migration, Configuration, Documentation, "
            "Resourcing, Nitro Mind & Signals); $49-$69/user/mo + Enterprise."
        ),
        "recommended_offer_key": "business-automation-integration",
        "verified_facts": [
            "Founded 2020 by Srikrishnan Ganesan, Vignesh Girishankar, and Deepak Bala (Chennai + US).",
            "Raised $24M Series B and $60M Series C (>$105M total capital).",
            "Ships Nitro AI agents plus integrations with Salesforce, HubSpot, Jira, NetSuite, Snowflake, Workato.",
            "Actively hiring AI implementation & forward-deployed AI roles in Chennai (https://careers.rocketlane.com/).",
        ],
        "public_inferences": [
            "Strong budget capacity, but high enterprise vendor-trust bar after Series C.",
            "Chennai hub creates local proximity advantage for a focused integration/implementation sprint.",
        ],
        "eldrion_hypotheses": [
            "A narrow connector/QA blueprint sprint (e.g., customer ERP/data sync or Nitro workflow evals) "
            "could offload forward-deployed implementation queues (UNCONFIRMED hypothesis).",
        ],
        "decision_maker_public": (
            "Founders publicly named (Srikrishnan Ganesan, Vignesh Girishankar, Deepak Bala); "
            "target buyer: Head of AI Implementation"
        ),
        "public_contact_channels": [
            "https://rocketlane.com/contact",
            "https://careers.rocketlane.com/",
        ],
        "source_urls": [
            "https://www.rocketlane.com",
            "https://careers.rocketlane.com/",
            "https://rocketlane.com/contact",
        ],
        "evidence_date": _REVALIDATION_DATE,
        "confidence": "high",
        "buying_signals": [
            "Major capital expansion focused on Nitro AI agentic PSA delivery.",
            "Active Chennai hiring for forward-deployed AI implementation.",
        ],
        "unknowns": [
            "Direct contact for Head of AI Implementation or Partner Delivery.",
            "Whether Rocketlane outsources overflow implementation connectors.",
            "Procurement cycle length and security review requirements.",
        ],
        "objections_and_responses": [
            {
                "objection": "We hire full-time Forward Deployed Engineers for enterprise implementations.",
                "response": (
                    "Makes complete sense for core accounts. We position as a fast 3-week fixed-scope "
                    "connector/eval sprint partner (₹1.25L) when customer integration queues spike — "
                    "zero headcount lock-in."
                ),
            },
        ],
        "discovery_questions": [
            "Which Nitro customer integrations (ERP/CRM/warehouse) take longest to configure reliably?",
            "Do you maintain a partner bench for fixed-scope migration or connector sprints?",
            "What security/SOC2 bar must an external implementation partner meet?",
        ],
        "recommended_next_action": (
            "Pursue warm Chennai ecosystem intro to Rocketlane implementation/partner leadership; hold cold email."
        ),
        "rationale_summary": (
            "High capital and Chennai proximity, but Series C enterprise maturity lengthens sales cycles. "
            "Best pursued via targeted integration-overflow positioning or warm intro."
        ),
    },
    {
        "rank_final": 4,
        "disposition": "defer_partner",
        "company_name": "Maxim AI",
        "normalized_domain": "getmaxim.ai",
        "website": "https://www.getmaxim.ai",
        "industry": "AI Evaluation, Observability & LLM/MCP Gateway SaaS",
        "location": "Koramangala, Bengaluru, India & Pune / US",
        "product_summary": (
            "AI evals, simulations, OpenTelemetry observability ($29-$49/seat/mo + Enterprise), "
            "and Bifrost open-source Apache 2.0 LLM & MCP gateway."
        ),
        "recommended_offer_key": "ai-workflow-engineering",
        "verified_facts": [
            "Founded 2023 by Vaibhavi Gangwar (CEO) and Akshay Deo (CTO); backed by Elevation Capital.",
            (
                "Builds Bifrost — an open-source Apache 2.0 LLM & MCP gateway with guardrails, "
                "rate limits, and virtual keys."
            ),
            "Directly sells AI evaluation, simulation, and observability tooling.",
            "Public emails: contact@getmaxim.ai, support@getmaxim.ai.",
        ],
        "public_inferences": [
            "Strong category overlap with Eldrion's AI governance/eval/gateway audit offering.",
        ],
        "eldrion_hypotheses": [
            "Unlikely direct service buyer; possible future technology partner (e.g., Eldrion integrating "
            "Bifrost as an optional gateway backend) once Eldrion has customer demand (hypothesis).",
        ],
        "decision_maker_public": "Vaibhavi Gangwar (CEO), Akshay Deo (CTO) — publicly named",
        "public_contact_channels": ["mailto:contact@getmaxim.ai", "mailto:support@getmaxim.ai"],
        "source_urls": ["https://www.getmaxim.ai"],
        "evidence_date": _REVALIDATION_DATE,
        "confidence": "high",
        "buying_signals": ["Hiring engineering/ops roles locally in Bengaluru."],
        "unknowns": ["Partner ecosystem interest; zero evidence of buying external audit services."],
        "objections_and_responses": [
            {
                "objection": "Why would we buy AI eval/governance consulting when we sell Bifrost & Maxim?",
                "response": "We should NOT pitch that. Only engage around open-source integration/partnership.",
            },
        ],
        "discovery_questions": ["Is there a partner/integration showcase program for Bifrost MCP adopters?"],
        "recommended_next_action": "DEFER as direct sales target; reclassify as potential ecosystem/tech partner.",
        "rationale_summary": (
            "Crucial revalidation catch: despite scoring 81/100 on AI signals, Maxim AI SELLS evals & an MCP "
            "gateway (Bifrost). Pitching them AI governance audits wastes founder cycles."
        ),
    },
    {
        "rank_final": 5,
        "disposition": "defer_backlog",
        "company_name": "Hevo Data",
        "normalized_domain": "hevodata.com",
        "website": "https://hevodata.com",
        "industry": "B2B SaaS / Automated ETL & Data Pipelines",
        "location": "HSR Layout, Bengaluru, India & San Francisco, USA",
        "product_summary": (
            "No-code ETL/ELT pipelines, Reverse ETL (Activate), Python transforms, and 150+ connectors; "
            "event-based pricing ($265-$849+/mo)."
        ),
        "recommended_offer_key": "ai-workflow-engineering",
        "verified_facts": [
            "Founded 2017 by Manish Jethani and Sourabh Agarwal; ~$43M-$44.5M raised (Peak XV, Chiratae, Qualgro).",
            "150+ pre-built connectors across SaaS/DBs into Snowflake, BigQuery, Redshift, Databricks.",
            "Actively hiring Platform, Data Infra, and AI Solution Engineers in Bengaluru.",
        ],
        "public_inferences": [
            "Deep internal connector engineering team makes a small external sprint unlikely unless niche.",
        ],
        "eldrion_hypotheses": [
            (
                "Only realistic near-term path is custom downstream client integration work "
                "for Hevo customers (hypothesis)."
            ),
        ],
        "decision_maker_public": "Manish Jethani & Sourabh Agarwal (co-founders, publicly named)",
        "public_contact_channels": ["https://hevodata.com/contactUs/", "https://hevodata.com/company/careers/"],
        "source_urls": ["https://hevodata.com", "https://hevodata.com/company/careers/"],
        "evidence_date": _REVALIDATION_DATE,
        "confidence": "medium",
        "buying_signals": ["Ongoing Bengaluru platform and AI Solution Engineer hiring."],
        "unknowns": ["Any external consulting need, budget, or partner program terms."],
        "objections_and_responses": [
            {
                "objection": "All connectors and transforms are built in-house.",
                "response": "Keep Hevo in backlog monitor until a specific customer-side integration need appears.",
            },
        ],
        "discovery_questions": ["Do mid-market customers request custom integration sprints outside Hevo's roadmap?"],
        "recommended_next_action": (
            "DEFER to backlog monitor; focus founder energy on FunnelKit, Hiver, and Rocketlane."
        ),
        "rationale_summary": (
            "Mature $43M+ platform company with strong internal engineering and weak evidence of external "
            "sprint purchasing. Focus on higher-conversion prospects first."
        ),
    },
)

COMPARISON_MATRIX: tuple[dict[str, Any], ...] = (
    {
        "company": "FunnelKit",
        "disposition": "Primary #1",
        "problem_relevance": "Very High (live MCP write surface)",
        "evidence_strength": "High (public MCP + permissions model)",
        "contact_access": "Medium (founder named; email unverified)",
        "project_value_inr": 175000,
        "delivery_feasibility": "High (4-wk Python/TS/MCP QA)",
        "sales_cycle": "Short-Med (founder-led)",
        "repeat_potential": "High (ongoing releases & clients)",
    },
    {
        "company": "Hiver",
        "disposition": "Secondary #1",
        "problem_relevance": "High ($0.80/res AI accuracy stake)",
        "evidence_strength": "High (hiring + usage billing)",
        "contact_access": "Low-Med (jobs@ only; leader unverified)",
        "project_value_inr": 175000,
        "delivery_feasibility": "High (4-wk eval/red-team)",
        "sales_cycle": "Medium",
        "repeat_potential": "Medium-High",
    },
    {
        "company": "Rocketlane",
        "disposition": "Secondary #2",
        "problem_relevance": "High (Nitro AI + integrations)",
        "evidence_strength": "High ($105M+ Series C + hiring)",
        "contact_access": "Low-Med (web form; warm Chennai intro best)",
        "project_value_inr": 125000,
        "delivery_feasibility": "High (3-wk connector sprint)",
        "sales_cycle": "Med-Long (Series C bar)",
        "repeat_potential": "Very High (implementation bench)",
    },
    {
        "company": "Maxim AI",
        "disposition": "Defer (Partner)",
        "problem_relevance": "Overlap (sells Bifrost & evals)",
        "evidence_strength": "High (product overlap confirmed)",
        "contact_access": "High (contact@getmaxim.ai)",
        "project_value_inr": 0,
        "delivery_feasibility": "N/A (wrong buyer fit)",
        "sales_cycle": "N/A",
        "repeat_potential": "Partner only",
    },
    {
        "company": "Hevo Data",
        "disposition": "Defer (Backlog)",
        "problem_relevance": "Low-Med (strong internal infra)",
        "evidence_strength": "Medium (general hiring only)",
        "contact_access": "Low (form only)",
        "project_value_inr": 0,
        "delivery_feasibility": "Medium",
        "sales_cycle": "Long",
        "repeat_potential": "Low near-term",
    },
)

TAILORED_PROPOSALS: tuple[dict[str, Any], ...] = (
    {
        "company_domain": "funnelkit.com",
        "offer_key": "ai-workflow-engineering",
        "title": "FunnelKit — MCP Security, Prompt-Injection & Reliability Audit Sprint (Draft)",
        "currency": "INR",
        "price_amount": 175000.0,
        "discount_pct": 0.0,
        "labor_cost_usd": 500.0,
        "infra_cost_usd": 100.0,
        "third_party_cost_usd": 100.0,
        "timeline_weeks": 4,
        "problem_evidence": (
            "Public FunnelKit MCP integration connects Claude, Cursor, and VS Code to live WooCommerce "
            "store actions with write-access gated off by default (https://www.funnelkit.com). "
            "Specific internal bugs or gaps are UNCONFIRMED and require discovery."
        ),
        "opportunity_summary": (
            "Independent 4-week engineering audit validating write-permission boundaries, prompt-injection "
            "resistance from untrusted product/order fields, idempotency, and reproducible CI test coverage."
        ),
        "solution_scope": (
            "1) Threat-model top 10 MCP read/write tools; 2) Build automated adversarial prompt-injection "
            "& cross-store permission test suite; 3) Verify confirmation/approval gates & error handling; "
            "4) Deliver severity-ranked remediation report, regression harness, and developer handover."
        ),
        "deliverables": [
            "MCP Tool Threat Model & Permission Boundary Matrix",
            "Automated Adversarial Test Suite (prompt-injection, privilege escalation, malformed payloads)",
            "Idempotency, Retry & Failure-Mode Verification Report",
            "Remediation Patch Recommendations & CI Integration Runbook",
        ],
        "exclusions": [
            "Changes to production WordPress/WooCommerce customer stores",
            "Formal SOC2/ISO legal certification sign-off",
            "Ongoing feature development beyond the 4-week sprint",
            "GST, indirect taxes, payment gateway fees, and client LLM token costs",
        ],
        "milestones": [
            {"week": 1, "milestone": "Discovery & threat model sign-off"},
            {"week": 2, "milestone": "Adversarial & boundary test suite built in staging"},
            {"week": 3, "milestone": "Test execution, findings review & remediation pairing"},
            {"week": 4, "milestone": "Final report, CI handover & acceptance"},
        ],
        "payment_schedule": [
            {"label": "Kickoff & scope sign-off", "pct": 40, "amount_inr": 70000},
            {"label": "Staging test suite & findings review", "pct": 40, "amount_inr": 70000},
            {"label": "Final report & CI handover", "pct": 20, "amount_inr": 35000},
        ],
        "commercial_risks": (
            "Benchmark-backed draft ONLY (not customer-approved pricing or validated WTP). "
            "Requires staging access & test store dataset; overhead/GST excluded from gross margin (64.0% INR). "
            "Founder labor baseline (~$8.93/hr); external contractor use requires repricing."
        ),
    },
    {
        "company_domain": "hiverhq.com",
        "offer_key": "ai-workflow-engineering",
        "title": "Hiver — Frontline Agent Guardrail & Evaluation Sprint (Draft)",
        "currency": "INR",
        "price_amount": 175000.0,
        "discount_pct": 0.0,
        "labor_cost_usd": 500.0,
        "infra_cost_usd": 100.0,
        "third_party_cost_usd": 100.0,
        "timeline_weeks": 4,
        "problem_evidence": (
            "Hiver monetizes Frontline Agent on verified autonomous resolutions ($0.80/resolution, "
            "$0.25/handoff) and actively hires Bengaluru AI engineers (https://hiverhq.com/careers). "
            "No internal failure or buying intent is claimed."
        ),
        "opportunity_summary": (
            "Fixed-scope pre-release adversarial evaluation harness targeting untrusted inbound email "
            "prompt injections, cross-tenant isolation, and false autonomous commitment prevention."
        ),
        "solution_scope": (
            "1) Audit one agreed Frontline Agent workflow; 2) Author 60-case adversarial email eval set "
            "(phishing, spoofed instructions, refund/legal traps); 3) Benchmark confidence-vs-handoff "
            "threshold precision; 4) Hand over runnable evaluation suite & executive risk summary."
        ),
        "deliverables": [
            "60-Case Untrusted Email Adversarial Evaluation Dataset",
            "Handoff-vs-Resolution Threshold Precision/Recall Report",
            "Automated Regression Runner & Sample CI Integration",
            "Prioritized Guardrail Hardening Recommendations",
        ],
        "exclusions": [
            "Access to real customer PII or live production inboxes",
            "LLM fine-tuning or custom foundation model training",
            "Formal compliance certification & GST/taxes",
        ],
        "milestones": [
            {"week": 1, "milestone": "Scope alignment & sanitized sandbox dataset"},
            {"week": 2, "milestone": "Adversarial eval cases & scoring rubric"},
            {"week": 3, "milestone": "Execution, threshold analysis & review"},
            {"week": 4, "milestone": "Handover & sign-off"},
        ],
        "payment_schedule": [
            {"label": "Kickoff", "pct": 40, "amount_inr": 70000},
            {"label": "Eval suite demo", "pct": 40, "amount_inr": 70000},
            {"label": "Handover", "pct": 20, "amount_inr": 35000},
        ],
        "commercial_risks": (
            "Benchmark-backed draft ONLY (not customer-approved). Hiver already builds internal AI QA; "
            "proposal must clearly position as independent adversarial testing."
        ),
    },
    {
        "company_domain": "rocketlane.com",
        "offer_key": "business-automation-integration",
        "title": "Rocketlane — Customer Integration & Workflow Connector Sprint (Draft)",
        "currency": "INR",
        "price_amount": 125000.0,
        "discount_pct": 0.0,
        "labor_cost_usd": 360.0,
        "infra_cost_usd": 70.0,
        "third_party_cost_usd": 50.0,
        "timeline_weeks": 3,
        "problem_evidence": (
            "Rocketlane raised >$105M through Series C to scale Nitro AI agents and actively hires "
            "forward-deployed AI implementation staff in Chennai (https://careers.rocketlane.com/). "
            "External vendor overflow demand is UNCONFIRMED."
        ),
        "opportunity_summary": (
            "3-week fixed-scope connector/automation sprint delivering one hardened integration "
            "(up to 3 systems) with idempotency, retry backoff, dead-letter alerting, and full handover."
        ),
        "solution_scope": (
            "1) API feasibility & field-mapping spec; 2) Implement idempotent sync + error queues across "
            "agreed systems; 3) Parallel-run UAT & reconciliation report; 4) Full code/runbook handover."
        ),
        "deliverables": [
            "Process Map & API Field-Mapping Specification",
            "Production-Grade Integration Code (idempotency, retry, dead-letter alerts)",
            "UAT Verification & Reconciliation Summary",
            "Deployment Checklist & Team Walkthrough",
        ],
        "exclusions": [
            "Client ERP/CRM/iPaaS seat licenses or hosting costs",
            "Historical dirty-data migration beyond 1 sample dataset",
            "GST, payment fees & post-handover feature roadmap",
        ],
        "milestones": [
            {"week": 1, "milestone": "Process map & sandbox API verification"},
            {"week": 2, "milestone": "Integration build & staging UAT"},
            {"week": 3, "milestone": "Go-live support & runbook handover"},
        ],
        "payment_schedule": [
            {"label": "Kickoff", "pct": 40, "amount_inr": 50000},
            {"label": "UAT completion", "pct": 40, "amount_inr": 50000},
            {"label": "Go-live handover", "pct": 20, "amount_inr": 25000},
        ],
        "commercial_risks": (
            "Benchmark-backed draft ONLY (not customer-approved). Series C enterprise onboarding bar "
            "may require warm Chennai intro, NDA, and vendor security questionnaire."
        ),
    },
)

DELIVERY_READINESS_PLAYBOOK: tuple[dict[str, Any], ...] = (
    {
        "step": 1,
        "name": "Discovery & Requirements Checklist",
        "owner": "Founder / CPO",
        "output": "Written problem statement, baseline metric, target systems, data sensitivity & success criteria.",
    },
    {
        "step": 2,
        "name": "Technical Feasibility Assessment",
        "owner": "CTO / Lead Eng",
        "output": "API access check, sandbox availability, rate limits, auth model & go/no-go risk flag.",
    },
    {
        "step": 3,
        "name": "Solution Architecture Template",
        "owner": "CTO / Architect",
        "output": "1-page ADR: data flow, trust boundaries, prompt-injection controls, retry/idempotency & rollback.",
    },
    {
        "step": 4,
        "name": "Statement of Work (SOW) Structure",
        "owner": "Founder / CFO",
        "output": "Exact scope, deliverables, exclusions, timeline, payment milestones, IP ownership & exit terms.",
    },
    {
        "step": 5,
        "name": "Project Kickoff Checklist",
        "owner": "COO / Founder",
        "output": "Deposit received, NDA/SOW signed, isolated repo/branch, sandbox creds in vault & cadence set.",
    },
    {
        "step": 6,
        "name": "Delivery Plan & Milestone Tracker",
        "owner": "COO / Eng",
        "output": "Weekly milestone demo dates tracked inside existing Eldrion work projects & handoffs.",
    },
    {
        "step": 7,
        "name": "Engineering & QA Checklist",
        "owner": "QA / Eng",
        "output": "Typecheck, lint, unit/integration tests, real-DB checks, error paths & zero hardcoded secrets.",
    },
    {
        "step": 8,
        "name": "Security & Privacy Review",
        "owner": "CSO / Eng",
        "output": "Tenant isolation check, least privilege, untrusted-input wrapping, secret scan & PII minimization.",
    },
    {
        "step": 9,
        "name": "Customer Acceptance & Sign-Off",
        "owner": "Founder / Client",
        "output": "Written UAT sign-off against SOW acceptance criteria (recorded with evidence_ref in ledger).",
    },
    {
        "step": 10,
        "name": "Change-Request Process",
        "owner": "Founder / COO",
        "output": "Out-of-scope asks get written hour/cost/margin impact & sign-off BEFORE coding.",
    },
    {
        "step": 11,
        "name": "Deployment & Handover Checklist",
        "owner": "DevOps / Eng",
        "output": "Approved release gate, runbook, env-var guide (no secrets), code transfer & walkthrough video.",
    },
    {
        "step": 12,
        "name": "Support & Maintenance Plan",
        "owner": "Founder / Ops",
        "output": "14-day defect warranty (scoped bugs only), optional ₹25k-₹45k/mo monitoring retainer.",
    },
    {
        "step": 13,
        "name": "Invoice & Collection Milestones",
        "owner": "CFO / Founder",
        "output": "GST-compliant invoice per milestone (40/40/20); log `collected` ONLY with bank UTR evidence_ref.",
    },
    {
        "step": 14,
        "name": "Post-Delivery Review & Retention",
        "owner": "CRO / Founder",
        "output": "Outcome metric snapshot, testimonial request (written approval), renewal or Phase-2 proposal.",
    },
)


async def seed_checkpoint6_pack(tenant_id: UUID, user_id: UUID) -> dict[str, Any]:
    """Idempotently refresh Top-5 dossiers & create 3 draft tailored proposals (ZERO sends/revenue!)."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    await growth_service.seed_phase7_offers(tenant_id, user_id)
    await growth_service.seed_phase7_prospects(tenant_id, user_id)

    offers = await growth_service.list_offers(tenant_id)
    offer_by_key = {o["package_key"]: o for o in offers if o.get("package_key")}
    dossiers_updated = 0
    proposals_created = 0
    proposals_existing = 0

    for d in TOP5_DOSSIERS:
        co = await db.fetchrow(
            "SELECT * FROM growth_companies WHERE tenant_id = $1 AND normalized_domain = $2",
            tenant_id,
            d["normalized_domain"],
        )
        if co is None:
            continue
        safe_facts = wrap_untrusted("\n".join(d["verified_facts"]), tag="public_research", max_length=3500)
        hyp = " ".join(d["eldrion_hypotheses"])[:1800]
        await db.execute(
            """
            UPDATE growth_companies
            SET evidence_summary = $3,
                analyst_hypothesis = $4,
                decision_maker_role = COALESCE(NULLIF(decision_maker_role, ''), $5),
                recommended_offer_key = $6,
                last_verified_at = now()
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            co["id"],
            safe_facts,
            hyp,
            d["decision_maker_public"][:200],
            d["recommended_offer_key"],
        )
        await growth_service.score_company_prospect(
            tenant_id,
            user_id,
            co["id"],
            reason=f"Phase 7 Checkpoint 6 revalidation ({d['disposition']})",
            recommended_next_action=d["recommended_next_action"],
        )
        dossiers_updated += 1

    # Create 3 tailored DRAFT proposals (NEVER auto-submitted, delivered, won, or invoiced!).
    for tp in TAILORED_PROPOSALS:
        co = await db.fetchrow(
            "SELECT id FROM growth_companies WHERE tenant_id = $1 AND normalized_domain = $2",
            tenant_id,
            tp["company_domain"],
        )
        if co is None:
            continue
        exists = await db.fetchval(
            """
            SELECT id FROM growth_proposals
            WHERE tenant_id = $1 AND company_id = $2 AND title = $3 AND is_simulated = false
            LIMIT 1
            """,
            tenant_id,
            co["id"],
            tp["title"],
        )
        if exists is not None:
            proposals_existing += 1
            continue
        offer = offer_by_key.get(tp["offer_key"])
        pipe_id = await db.fetchval(
            """
            SELECT id FROM growth_pipeline_items
            WHERE tenant_id = $1 AND company_id = $2 AND is_simulated = false
            ORDER BY created_at DESC LIMIT 1
            """,
            tenant_id,
            co["id"],
        )
        await sales_execution.create_proposal(
            tenant_id,
            user_id,
            {
                "company_id": co["id"],
                "pipeline_item_id": pipe_id,
                "offer_id": offer["id"] if offer else None,
                "title": tp["title"],
                "problem_evidence": tp["problem_evidence"],
                "opportunity_summary": tp["opportunity_summary"],
                "solution_scope": tp["solution_scope"],
                "deliverables": tp["deliverables"],
                "exclusions": tp["exclusions"],
                "timeline_weeks": tp["timeline_weeks"],
                "milestones": tp["milestones"],
                "payment_schedule": tp["payment_schedule"],
                "currency": tp["currency"],
                "price_amount": tp["price_amount"],
                "discount_pct": tp["discount_pct"],
                "labor_cost_usd": tp["labor_cost_usd"],
                "infra_cost_usd": tp["infra_cost_usd"],
                "third_party_cost_usd": tp["third_party_cost_usd"],
                "commercial_risks": tp["commercial_risks"],
                "valid_until": date.today() + timedelta(days=30),
                "change_summary": "Checkpoint 6 initial tailored draft (requires founder review & approval).",
                "is_simulated": False,
            },
        )
        proposals_created += 1

    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.checkpoint6.seeded",
        entity_type="growth_pipeline",
        entity_id=None,
        details={
            "dossiers_updated": dossiers_updated,
            "proposals_created": proposals_created,
            "proposals_existing": proposals_existing,
        },
    )
    return {
        "dossiers_updated": dossiers_updated,
        "proposals_created": proposals_created,
        "proposals_existing": proposals_existing,
        "external_emails_sent": 0,
        "revenue_recorded_inr": 0,
    }


async def get_acquisition_pack() -> dict[str, Any]:
    return {
        "revalidation_date": _REVALIDATION_DATE,
        "recommended_first_prospect": "FunnelKit",
        "secondary_opportunities": ["Hiver", "Rocketlane"],
        "deferred_opportunities": ["Maxim AI (partner overlap — Bifrost)", "Hevo Data (backlog)"],
        "dossiers": list(TOP5_DOSSIERS),
        "comparison_matrix": list(COMPARISON_MATRIX),
        "tailored_proposal_templates": list(TAILORED_PROPOSALS),
        "delivery_readiness_playbook": list(DELIVERY_READINESS_PLAYBOOK),
    }


async def revenue_execution_overview(tenant_id: UUID) -> dict[str, Any]:
    """Actual vs Forecast vs Target (₹1,00,000) vs Blocked Actions across 13 distinct metrics."""
    await exec_service._require_company_tenant(tenant_id)
    rev = await growth_service.revenue_summary(tenant_id, include_simulated=False)
    conv = await sales_execution.conversion_metrics(tenant_id, include_simulated=False)
    drafts_pending = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_outreach_drafts
        WHERE tenant_id = $1 AND is_simulated = false AND status = 'pending_approval'
        """,
        tenant_id,
    )
    proposals_submitted = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_proposals
        WHERE tenant_id = $1 AND is_simulated = false AND status IN ('pending_approval', 'approved', 'delivered')
        """,
        tenant_id,
    )
    negotiations = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_pipeline_items
        WHERE tenant_id = $1 AND is_simulated = false AND stage = 'negotiation'
        """,
        tenant_id,
    )
    contacted = conv["event_counts"].get("outreach_sent", 0)
    target_inr = float(FIRST_REVENUE_TARGET_INR)
    collected_inr_est = round(rev["net_collected_usd"] * _FX, 2)
    forecast_inr_est = round(rev["forecast_usd"] * _FX, 2)

    blocked_actions: list[str] = []
    if conv["email_oauth_status"]["gmail"] != "configured":
        blocked_actions.append("Automated Gmail outreach sending BLOCKED (GMAIL_CLIENT_ID / COMPOSIO_API_KEY unset).")
    if conv["email_oauth_status"]["outlook"] != "configured":
        blocked_actions.append("Automated Outlook outreach sending BLOCKED (MICROSOFT_CLIENT_ID unset).")

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "actual_vs_target": {
            "target_collected_inr": target_inr,
            "actual_collected_inr_est": collected_inr_est,
            "actual_collected_usd": rev["collected_usd"],
            "remaining_gap_inr": round(max(0.0, target_inr - collected_inr_est), 2),
            "progress_pct": rev["target_progress_pct"],
            "forecast_usd": rev["forecast_usd"],
            "forecast_inr_planning_est": forecast_inr_est,
            "deals_needed_at_ai_sprint_175k": 1,
            "deals_needed_at_bpa_sprint_125k": 1,
        },
        "funnel_actual_only": {
            "research_prospects": conv["prospects"],
            "contacted_prospects": contacted,
            "replies_received": conv["conversations"],
            "discovery_meetings": conv["meetings"],
            "qualified_opportunities": conv["qualified_opportunities"],
            "proposals_submitted": proposals_submitted,
            "draft_proposals_total": conv["proposals"],
            "negotiations": negotiations,
            "won_deals": conv["won_contracts"],
            "delivery_in_progress": 0,
            "invoiced_usd": rev["invoiced_usd"],
            "collected_usd": rev["collected_usd"],
            "outstanding_receivables_usd": rev["receivables_usd"],
            "actual_gross_margin_pct": rev["gross_margin_pct"],
            "pending_founder_approvals": drafts_pending,
        },
        "daily_acquisition_plan": {
            "q1_pursue_today": "FunnelKit (primary #1) — verify direct leadership contact channel.",
            "q2_evidence": "Live MCP write-permission surface for Claude/Cursor/VS Code (https://www.funnelkit.com).",
            "q3_problem_to_investigate": (
                "MCP write-action prompt-injection, permission boundaries & CI regression coverage."
            ),
            "q4_contact_channel": "https://www.funnelkit.com/support + verified founder profile (Daman Jeet Singh).",
            "q5_discovery_questions": list(TOP5_DOSSIERS[0]["discovery_questions"]),
            "q6_relevant_offer": (
                "ai-workflow-engineering (₹1,75,000 INR / 64.0% est. gross margin; or ₹1.25L tighter sprint)."
            ),
            "q7_next_deliverable": "Founder-reviewed personalized intro draft (no unverified bug claims).",
            "q8_conversion_blocker": "No verified direct leadership email & company Gmail OAuth unconfigured.",
            "q9_founder_decision_needed": "Choose contact channel & approve personalized intro draft before sending.",
            "q10_next_measurable_action": "Send 1 founder-approved intro note to FunnelKit & log event in /growth.",
        },
        "blocked_actions": blocked_actions,
        "simulated_excluded_usd": rev["simulated_excluded_usd"],
    }
