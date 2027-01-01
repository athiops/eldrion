"""Growth & Market Intelligence specialist workforce definitions (under CMO & CRO)."""

from __future__ import annotations

from typing import Any

GROWTH_SPECIALISTS: tuple[dict[str, Any], ...] = (
    {
        "name": "Market Research Agent",
        "title": "Market & Industry Analyst",
        "capabilities": "Industry analysis, India & global demand research, TAM methodology, buying signals.",
        "dept_slug": "marketing",
        "role_label": "Market Research Specialist",
        "allowed_scopes": ["research:read", "intel:read", "kb:read"],
    },
    {
        "name": "Competitor Intelligence Agent",
        "title": "Competitive Positioning Analyst",
        "capabilities": "Competitor pricing, positioning, feature gap & differentiation analysis.",
        "dept_slug": "marketing",
        "role_label": "Competitor Intelligence Specialist",
        "allowed_scopes": ["research:read", "intel:read", "kb:read"],
    },
    {
        "name": "Customer Intelligence Agent",
        "title": "ICP & Account Researcher",
        "capabilities": "Ideal customer profiles, buyer requirements, account enrichment from public sources.",
        "dept_slug": "sales",
        "role_label": "Customer Intelligence Specialist",
        "allowed_scopes": ["research:read", "intel:read", "crm:read"],
    },
    {
        "name": "Lead Generation Agent",
        "title": "Lead Discovery & Verification",
        "capabilities": "Discovering verified target companies and public business contacts with provenance.",
        "dept_slug": "sales",
        "role_label": "Lead Generation Specialist",
        "allowed_scopes": ["research:read", "crm:draft"],
    },
    {
        "name": "Business Development Agent",
        "title": "Opportunity & Proposal Specialist",
        "capabilities": "Opportunity qualification, partnership framing, proposal preparation.",
        "dept_slug": "sales",
        "role_label": "Business Development Specialist",
        "allowed_scopes": ["crm:read", "crm:draft", "docs:draft"],
    },
    {
        "name": "Outreach Agent",
        "title": "Outbound & Follow-up Drafting",
        "capabilities": "Personalized outreach drafts and follow-up schedules (founder approval required to send).",
        "dept_slug": "sales",
        "role_label": "Outreach Specialist",
        "allowed_scopes": ["crm:read", "outreach:draft"],
    },
    {
        "name": "Revenue Strategy Agent",
        "title": "Commercial Priority & Pipeline Strategist",
        "capabilities": "Opportunity prioritization, pipeline conversion focus, first-revenue action ranking.",
        "dept_slug": "sales",
        "role_label": "Revenue Strategy Specialist",
        "allowed_scopes": ["research:read", "crm:read", "intel:read"],
    },
    {
        "name": "Offer & Pricing Agent",
        "title": "Service Package & Margin Analyst",
        "capabilities": (
            "Mapping prospects to Eldrion packages, cost/margin estimates (no autonomous price commitment)."
        ),
        "dept_slug": "sales",
        "role_label": "Offer & Pricing Specialist",
        "allowed_scopes": ["crm:read", "pricing:analyze"],
    },
    {
        "name": "Conversion & Pipeline Agent",
        "title": "Funnel & Conversion Analyst",
        "capabilities": "Tracking follow-ups, stalled deals, stage conversion rates, and lost-reason analysis.",
        "dept_slug": "sales",
        "role_label": "Conversion & Pipeline Specialist",
        "allowed_scopes": ["crm:read", "intel:read"],
    },
    {
        "name": "Proposal Generation Agent",
        "title": "Scoped Proposal & SOW Drafter",
        "capabilities": "Drafting evidence-backed proposals and versioned scope docs (approval required to deliver).",
        "dept_slug": "sales",
        "role_label": "Proposal Generation Specialist",
        "allowed_scopes": ["crm:read", "docs:draft"],
    },
    {
        "name": "Sales Negotiation Support Agent",
        "title": "Objection & Margin Guardrail Advisor",
        "capabilities": "Analyzing objections, discount impact on gross margin, and negotiation trade-offs.",
        "dept_slug": "sales",
        "role_label": "Negotiation Support Specialist",
        "allowed_scopes": ["crm:read", "pricing:analyze"],
    },
    {
        "name": "Account Management Agent",
        "title": "Onboarding, Retention & Expansion Support",
        "capabilities": "Monitoring customer health, delivery milestones, renewals, and expansion signals.",
        "dept_slug": "sales",
        "role_label": "Account Management Specialist",
        "allowed_scopes": ["crm:read", "intel:read"],
    },
    {
        "name": "Revenue Analytics Agent",
        "title": "Revenue & Unit Economics Analyst",
        "capabilities": "Separating booked, invoiced, collected, refunds, gross/net profit, and offer metrics.",
        "dept_slug": "sales",
        "role_label": "Revenue Analytics Specialist",
        "allowed_scopes": ["crm:read", "finance:read"],
    },
    {
        "name": "Collections & Receivables Agent",
        "title": "Invoice & Receivables Tracker",
        "capabilities": "Flagging overdue invoices and payment evidence gaps (zero autonomous financial action).",
        "dept_slug": "finance",
        "role_label": "Collections & Receivables Specialist",
        "allowed_scopes": ["finance:read", "crm:read"],
    },
)
