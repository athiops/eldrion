"""30 real, publicly researched companies for Eldrion Phase 7 Checkpoint 2.

Every website, source URL, business signal, and public email/phone in this catalogue came from
verified public web sources (2027-01-01 / 2027-01-02 research runs).
Zero fabricated contacts, emails, phone numbers, budgets, or buying-interest claims.
Verified facts (`evidence_summary`) are kept strictly separate from `analyst_hypothesis`.
Hiver (`hiverhq.com`) and FunnelKit (`funnelkit.com`) are preserved from Phase 6 without duplication.
"""

from __future__ import annotations

from typing import Any

GEOGRAPHY_TARGETS = {
    "bengaluru": 9,
    "chennai": 8,
    "hosur": 3,
    "rest_of_india": 6,
    "international": 4,
}

# Exact count: 9 + 8 + 3 + 6 + 4 = 30 unique domains (no subsidiary duplicates).
PHASE7_PROSPECTS: tuple[dict[str, Any], ...] = (
    # --- BENGALURU (9) ---
    {
        "name": "Hiver",
        "website": "https://hiverhq.com",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "Bengaluru, India (US corporate presence: San Jose, CA)",
        "industry": "B2B SaaS / AI Customer Service",
        "company_size": "200-500 employees",
        "company_description": (
            "AI-powered omnichannel customer service platform featuring AI Agents, shared inboxes, and ticketing."
        ),
        "icp_fit_notes": "Series-scale B2B SaaS shipping AI Agents and customer workflow automation.",
        "evidence_summary": (
            "Active Bengaluru hiring for AI SDE / Full Stack and AI Forward Deployed Engineers alongside "
            "public AI Agent product focus at https://hiverhq.com/careers. Official jobs email jobs@hiverhq.com."
        ),
        "analyst_hypothesis": (
            "Growing AI agent surface area often creates demand for external reliability, prompt-injection, "
            "and approval-gate engineering audits (hypothesis; pain point unconfirmed)."
        ),
        "growth_signals": "Active Bengaluru engineering hiring for AI SDE and AI Forward Deployed Engineer roles.",
        "source_url": "https://hiverhq.com/careers",
        "official_contact_channel": "https://hiverhq.com/careers",
        "verified_public_contact": "jobs@hiverhq.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "VP Engineering / Head of AI",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Founder reviews dossier & locates engineering lead before any outreach.",
        "confidence": "high",
        "preserve_existing": True,
    },
    {
        "name": "Sprinto",
        "website": "https://sprinto.com",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "Bengaluru, India",
        "industry": "B2B SaaS / AI Compliance & GRC",
        "company_size": "200-500 employees",
        "company_description": "Autonomous trust, governance, risk, and compliance (GRC) automation platform.",
        "icp_fit_notes": "Security-conscious B2B SaaS automating complex compliance evidence workflows.",
        "evidence_summary": (
            "Publicly hiring Full-Stack, Forward Deployment, and AI Implementation/ML Infrastructure roles "
            "via https://sprinto.com/company/careers/ and Lever."
        ),
        "analyst_hypothesis": (
            "Forward-deployment load may justify fixed-scope integration or AI workflow reliability sprints "
            "(unconfirmed hypothesis)."
        ),
        "growth_signals": "Active hiring across full-stack, forward deployment, and AI implementation roles.",
        "source_url": "https://sprinto.com/company/careers/",
        "official_contact_channel": "https://sprinto.com/contact-us/",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "VP Engineering / Head of Forward Deployment",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Identify engineering leader and verify whether external sprint partners are used.",
        "confidence": "high",
    },
    {
        "name": "HyperVerge",
        "website": "https://hyperverge.co",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "HSR Layout, Bengaluru, India",
        "industry": "AI / Identity & Document Automation",
        "company_size": "150-400 employees",
        "company_description": (
            "AI-powered identity verification, computer vision, OCR, and document forgery detection platform."
        ),
        "icp_fit_notes": "HSR Layout AI product team handling document processing and customer onboarding APIs.",
        "evidence_summary": (
            "Actively hiring Applied AI/Deep Learning Engineers and ML Leads (NLP/CV) for document/OCR "
            "pipelines; office published at Sector 7, HSR Layout, Bengaluru."
        ),
        "analyst_hypothesis": (
            "High-volume enterprise onboarding integrations could benefit from resilient workflow connectors "
            "or evaluation harnesses (hypothesis)."
        ),
        "growth_signals": "Ongoing ML/AI engineering hiring in Bengaluru.",
        "source_url": "https://hyperverge.co",
        "official_contact_channel": "https://hyperverge.co",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Head of Engineering / VP Product",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Verify public contact channel and specific workflow integration pain points.",
        "confidence": "medium",
    },
    {
        "name": "Signzy",
        "website": "https://www.signzy.com",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "Bengaluru, India",
        "industry": "FinTech / AI RegTech Automation",
        "company_size": "200-500 employees",
        "company_description": (
            "AI-first fintech/regtech infrastructure for automated video KYC, OCR, risk, and fraud checks."
        ),
        "icp_fit_notes": "RegTech API company delivering custom integration workflows across banks & fintechs.",
        "evidence_summary": (
            "Published hiring for AI Engineers (OCR/CV/PyTorch), Cloud Engineers, and Data Analysts at "
            "https://www.signzy.com/careers/ with multi-city presence (Bengaluru HQ, Mumbai, Gurgaon)."
        ),
        "analyst_hypothesis": (
            "Bank-specific onboarding integrations often produce backlog work suitable for fixed-scope API "
            "automation sprints (unconfirmed hypothesis)."
        ),
        "growth_signals": "Multi-city AI and cloud engineering hiring.",
        "source_url": "https://www.signzy.com/careers/",
        "official_contact_channel": "https://www.signzy.com/contact/",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "VP Solutions Engineering / CTO",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Check partnership/solutions team contact channel before drafting outreach.",
        "confidence": "medium",
    },
    {
        "name": "Hevo Data",
        "website": "https://hevodata.com",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "HSR Layout, Bengaluru, India",
        "industry": "B2B SaaS / Data Pipelines & AI Infra",
        "company_size": "150-350 employees",
        "company_description": (
            "Automated no-code data pipelines and integration infrastructure for analytics and AI stacks."
        ),
        "icp_fit_notes": "Bengaluru HSR Layout SaaS building connector pipelines and LLM-powered workflows.",
        "evidence_summary": (
            "Active Lever hiring for Platform Engineers, Data Infrastructure, AI Solution Engineers, and "
            "LLM workflow leadership at https://hevodata.com/company/careers/."
        ),
        "analyst_hypothesis": (
            "Connector maintenance and AI workflow evaluation pipelines may create discrete sprint opportunities "
            "(hypothesis)."
        ),
        "growth_signals": "Hiring platform, data infra, and AI solution engineers in Bengaluru.",
        "source_url": "https://hevodata.com/company/careers/",
        "official_contact_channel": "https://hevodata.com/contactUs/",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "VP Engineering / Director of Platform",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Research public engineering blog posts to identify a concrete integration topic.",
        "confidence": "high",
    },
    {
        "name": "Portkey AI",
        "website": "https://portkey.ai",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "HSR Layout, Bengaluru, India",
        "industry": "AI Infrastructure / Developer Tools",
        "company_size": "20-80 employees",
        "company_description": "AI gateway, routing, guardrails, and observability platform for LLM applications.",
        "icp_fit_notes": "Small agile HSR Layout AI infra team aligned closely with Eldrion's AI governance stack.",
        "evidence_summary": (
            "Publicly operating out of HSR Layout, Bengaluru with published support@portkey.ai channel; "
            "builds enterprise AI gateway and guardrail tooling."
        ),
        "analyst_hypothesis": (
            "Potential partner or reference-integration engineering candidate rather than typical buyer; "
            "validate build-vs-partner fit first (hypothesis)."
        ),
        "growth_signals": "Growing developer-focused AI gateway platform.",
        "source_url": "https://portkey.ai",
        "official_contact_channel": "mailto:support@portkey.ai",
        "verified_public_contact": "support@portkey.ai",
        "contact_verification_status": "verified",
        "decision_maker_role": "Co-founder / Head of Developer Relations",
        "recommended_offer_key": "custom-software-engineering",
        "recommended_next_action": "Evaluate integration/partnership angle vs direct engineering sprint.",
        "confidence": "medium",
    },
    {
        "name": "Maxim AI",
        "website": "https://www.getmaxim.ai",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "Koramangala, Bengaluru, India",
        "industry": "AI Evaluation & Observability SaaS",
        "company_size": "15-60 employees",
        "company_description": (
            "AI evaluation, simulation, and observability platform for enterprise agent and LLM teams."
        ),
        "icp_fit_notes": "Koramangala early-stage B2B AI SaaS hiring engineering & operations roles.",
        "evidence_summary": (
            "Publicly hiring engineering and ops roles in Koramangala, Bengaluru with published enterprise "
            "contact email contact@getmaxim.ai and support@getmaxim.ai."
        ),
        "analyst_hypothesis": (
            "Lean team scaling enterprise connectors and customer evaluation integrations may welcome "
            "fixed-scope engineering assistance (hypothesis)."
        ),
        "growth_signals": "Active Bengaluru engineering & operations hiring.",
        "source_url": "https://www.getmaxim.ai",
        "official_contact_channel": "mailto:contact@getmaxim.ai",
        "verified_public_contact": "contact@getmaxim.ai",
        "contact_verification_status": "verified",
        "decision_maker_role": "CTO / Co-founder",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Verify active product integration gaps before drafting outreach.",
        "confidence": "high",
    },
    {
        "name": "TrueFoundry",
        "website": "https://www.truefoundry.com",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "Bengaluru, India",
        "industry": "AI Infrastructure / MLOps SaaS",
        "company_size": "50-150 employees",
        "company_description": "Enterprise AI deployment, model gateway, and MLOps control plane.",
        "icp_fit_notes": "Bengaluru AI infra startup serving enterprise engineering teams.",
        "evidence_summary": (
            "Maintains hybrid Bengaluru engineering office (560102) with published contact hello@truefoundry.in."
        ),
        "analyst_hypothesis": (
            "Enterprise integration examples or custom workflow blueprints could align with Eldrion sprints "
            "(unconfirmed hypothesis)."
        ),
        "growth_signals": "Hybrid Bengaluru & global engineering footprint.",
        "source_url": "https://www.truefoundry.com",
        "official_contact_channel": "mailto:hello@truefoundry.in",
        "verified_public_contact": "hello@truefoundry.in",
        "contact_verification_status": "verified",
        "decision_maker_role": "Head of Solutions / CTO",
        "recommended_offer_key": "custom-software-engineering",
        "recommended_next_action": "Check partner/integration needs via public docs before outreach.",
        "confidence": "medium",
    },
    {
        "name": "DevRev",
        "website": "https://devrev.ai",
        "geography_bucket": "bengaluru",
        "country": "India",
        "location": "Indiranagar, Bengaluru, India",
        "industry": "B2B SaaS / AI-Native Support & CRM",
        "company_size": "500-1000 employees",
        "company_description": "AI-native CRM, customer support, and product engineering graph platform.",
        "icp_fit_notes": "Large Indiranagar engineering presence building agentic enterprise workflows.",
        "evidence_summary": (
            "Confirmed Bengaluru offices (Indiranagar & Devarabisanahalli); published press@devrev.ai only."
        ),
        "analyst_hypothesis": (
            "Internal engineering capacity is strong; realistic angle limited to ecosystem apps/snap-ins "
            "or partner implementations (hypothesis)."
        ),
        "growth_signals": "Large multi-site Bengaluru engineering center.",
        "source_url": "https://devrev.ai",
        "official_contact_channel": "https://devrev.ai",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Partner Ecosystem Lead / Solutions Engineering",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Deprioritize cold pitch unless partner marketplace path is verified.",
        "confidence": "low",
    },
    # --- CHENNAI (8) ---
    {
        "name": "SuperOps",
        "website": "https://superops.com",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / AI IT & MSP Automation",
        "company_size": "150-350 employees",
        "company_description": (
            "AI-native PSA-RMM and autonomous endpoint management platform for IT teams and MSPs."
        ),
        "icp_fit_notes": "Chennai AI-native B2B SaaS scaling autonomous IT agents and integrations.",
        "evidence_summary": (
            "Publicly promotes AI-driven automation & autonomous IT agents with active Chennai workspace; "
            "verified public emails contact@superops.com and sales@superops.com."
        ),
        "analyst_hypothesis": (
            "MSP integration backlog and autonomous-agent guardrail evaluations fit AI Workflow / Integration "
            "sprints (hypothesis; need unconfirmed)."
        ),
        "growth_signals": "Active Chennai engineering hub and AI-native platform expansion.",
        "source_url": "https://superops.com",
        "official_contact_channel": "mailto:contact@superops.com",
        "verified_public_contact": "contact@superops.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "VP Engineering / Head of AI",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Prepare Chennai founder-to-engineering brief referencing autonomous IT agents.",
        "confidence": "high",
    },
    {
        "name": "Rocketlane",
        "website": "https://www.rocketlane.com",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / Agentic PSA & Onboarding",
        "company_size": "100-300 employees",
        "company_description": (
            "Agentic PSA and customer onboarding platform powered by Nitro AI agents."
        ),
        "icp_fit_notes": "Fast-growing Chennai SaaS deploying AI agents and forward-deployed implementations.",
        "evidence_summary": (
            "Publicly hiring AI engineering, product, and forward-deployed AI implementation roles in Chennai "
            "via https://careers.rocketlane.com/ for its Nitro AI agent platform."
        ),
        "analyst_hypothesis": (
            "Active hiring for forward-deployed AI implementation suggests customer onboarding workflow "
            "capacity pressure (hypothesis; unconfirmed)."
        ),
        "growth_signals": "Active Chennai hiring for AI implementation and Nitro AI platform roles.",
        "source_url": "https://careers.rocketlane.com/",
        "official_contact_channel": "https://rocketlane.com/contact",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "VP Engineering / Head of AI Implementation",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Identify Head of AI Implementation on public profiles before drafting outreach.",
        "confidence": "high",
    },
    {
        "name": "Facilio",
        "website": "https://facilio.com",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Guindy, Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / AI Facilities & Operations",
        "company_size": "150-350 employees",
        "company_description": "AI-driven agentic platform and CMMS for multi-site facility operations.",
        "icp_fit_notes": "Guindy Chennai B2B SaaS integrating multi-site enterprise IoT/CMMS workflows.",
        "evidence_summary": (
            "Positions publicly as an AI-driven agentic platform for multi-site operations with office at "
            "Indiqube Ocean Bay, Guindy, Chennai; contact portal https://facilio.com/contact."
        ),
        "analyst_hypothesis": (
            "Multi-site ERP/CMMS integrations and agent workflow reliability checks could align with Eldrion "
            "sprints (hypothesis)."
        ),
        "growth_signals": "Agentic CMMS platform expansion from Chennai hub.",
        "source_url": "https://facilio.com",
        "official_contact_channel": "https://facilio.com/contact",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "CTO / VP Product Engineering",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Verify Chennai engineering contact and integration ecosystem docs.",
        "confidence": "medium",
    },
    {
        "name": "Kissflow",
        "website": "https://kissflow.com",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / Agentic Low-Code Workflow",
        "company_size": "300-600 employees",
        "company_description": (
            "Agentic enterprise low-code platform for workflow automation, apps, and AI agents."
        ),
        "icp_fit_notes": "Chennai HQ workflow platform directly adjacent to Eldrion automation expertise.",
        "evidence_summary": (
            "Publicly markets agentic low-code workflow automation and AI agents from Chennai HQ; "
            "verified public contact sales@kissflow.com and phone +91 44-22-540-540."
        ),
        "analyst_hypothesis": (
            "Partner/implementation delivery or AI guardrail testing could be realistic entry points "
            "(unconfirmed hypothesis)."
        ),
        "growth_signals": "Chennai HQ expansion into agentic low-code workflows.",
        "source_url": "https://kissflow.com",
        "official_contact_channel": "mailto:sales@kissflow.com",
        "verified_public_contact": "sales@kissflow.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "VP Product / Partner Ecosystem Lead",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Check Kissflow partner/services ecosystem program before cold pitch.",
        "confidence": "medium",
    },
    {
        "name": "SurveySparrow",
        "website": "https://surveysparrow.com",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Thoraipakkam, Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / Experience Management & AI",
        "company_size": "150-350 employees",
        "company_description": "Omnichannel experience management platform with conversational AI analytics.",
        "icp_fit_notes": "Chennai One SEZ SaaS company adding AI analytics and CRM integrations.",
        "evidence_summary": (
            "Office at Chennai One SEZ, Thoraipakkam, Chennai; conversational & AI analytics platform; "
            "verified support email support@surveysparrow.com."
        ),
        "analyst_hypothesis": (
            "CRM/ticketing feedback automation sprints may fit mid-market customer deployments (hypothesis)."
        ),
        "growth_signals": "Established Chennai One SEZ SaaS footprint.",
        "source_url": "https://surveysparrow.com",
        "official_contact_channel": "mailto:support@surveysparrow.com",
        "verified_public_contact": "support@surveysparrow.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "Director of Engineering / Product Lead",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Identify engineering lead via public channels; avoid pitching support desk.",
        "confidence": "low",
    },
    {
        "name": "Kovai.co",
        "website": "https://www.kovai.co",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Coimbatore & Greater Chennai, Tamil Nadu, India",
        "industry": "Enterprise Software & Multi-Product SaaS",
        "company_size": "200-400 employees",
        "company_description": (
            "Multi-product enterprise software company (integration tools & AI knowledge base Document360)."
        ),
        "icp_fit_notes": "Tamil Nadu multi-product SaaS shipping Microsoft integration & AI knowledge tools.",
        "evidence_summary": (
            "Coimbatore HQ with Greater Chennai & London presence; verified public email contact@kovai.co; "
            "portfolio includes Document360 AI knowledge platform."
        ),
        "analyst_hypothesis": (
            "Multi-product suite could generate targeted integration or AI evaluation sprint needs (hypothesis)."
        ),
        "growth_signals": "Multi-product SaaS operations across India and UK.",
        "source_url": "https://www.kovai.co",
        "official_contact_channel": "mailto:contact@kovai.co",
        "verified_public_contact": "contact@kovai.co",
        "contact_verification_status": "verified",
        "decision_maker_role": "Head of Engineering / Product Director",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Review Document360 & BizTalk360 AI roadmap before reaching out.",
        "confidence": "medium",
    },
    {
        "name": "Hippo Video",
        "website": "https://www.hippovideo.io",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Guindy, Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / Agentic AI Video Platform",
        "company_size": "50-200 employees",
        "company_description": (
            "AI-powered agentic video generation, personalized sales outreach, and support automation."
        ),
        "icp_fit_notes": "Mid-sized Guindy Chennai SaaS well-sized for ₹1.25L-₹3.75L focused sprints.",
        "evidence_summary": (
            "Located at IndiQube Ocean, Guindy, Chennai; publicly promotes agentic AI video & sales "
            "automation; verified emails sales@hippovideo.io and support@hippovideo.io."
        ),
        "analyst_hypothesis": (
            "CRM/sales-engagement workflow automation or AI reliability testing fits mid-market team scale "
            "(hypothesis; unconfirmed)."
        ),
        "growth_signals": "Pivot/expansion into agentic AI video generation workflows.",
        "source_url": "https://www.hippovideo.io",
        "official_contact_channel": "mailto:sales@hippovideo.io",
        "verified_public_contact": "sales@hippovideo.io",
        "contact_verification_status": "verified",
        "decision_maker_role": "CTO / VP Engineering",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Verify public product engineering contact to avoid generic sales inbox.",
        "confidence": "medium",
    },
    {
        "name": "Chargebee",
        "website": "https://www.chargebee.com",
        "geography_bucket": "chennai",
        "country": "India",
        "location": "Taramani, Chennai, Tamil Nadu, India",
        "industry": "B2B SaaS / Billing & Revenue Operations",
        "company_size": "500-1000 employees",
        "company_description": (
            "Subscription billing, revenue operations, and usage-based AI pricing infrastructure."
        ),
        "icp_fit_notes": "Major Chennai SaaS headquartered at Ramanujan IT Park, Taramani.",
        "evidence_summary": (
            "Supports usage-based and AI pricing billing models; office at Ramanujan IT Park, Taramani, "
            "Chennai."
        ),
        "analyst_hypothesis": (
            "Larger org likely has internal teams; partner-delivered customer billing integrations are the "
            "more realistic angle (hypothesis)."
        ),
        "growth_signals": "Expansion into usage-based and AI pricing monetization.",
        "source_url": "https://www.chargebee.com",
        "official_contact_channel": "https://www.chargebee.com",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Partner Ecosystem / Solutions Architecture Lead",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Monitor partner implementation program; low priority for direct cold sprint.",
        "confidence": "low",
    },
    # --- HOSUR (3) ---
    {
        "name": "MAE Technology",
        "website": "https://www.maetechnology.com",
        "geography_bucket": "hosur",
        "country": "India",
        "location": "Bagalur Road, Hosur, Tamil Nadu 635103, India",
        "industry": "Manufacturing / EV & Automotive Wiring",
        "company_size": "50-200 employees",
        "company_description": (
            "Manufacturer of electrical wiring harnesses (EV, automotive, genset, appliances) and "
            "control panel assemblies in Hosur."
        ),
        "icp_fit_notes": "Local Hosur SME manufacturer — fast founder reachability for automation/ERP sprints.",
        "evidence_summary": (
            "Published contact channels on https://www.maetechnology.com: hr@maetechnology.com, "
            "Director +91 98651 26265, Sales +91 90425 61265; Bagalur Rd Hosur plant."
        ),
        "analyst_hypothesis": (
            "EV/automotive wiring SMEs frequently manage order, QA, and dispatch tracking across spreadsheets "
            "and Tally/ERP — strong candidate for a discovery call on ₹1.25L automation sprint "
            "(unconfirmed hypothesis; do not assert internal pain without discovery)."
        ),
        "growth_signals": "Serves EV and automotive wiring harness segments in Hosur industrial belt.",
        "source_url": "https://www.maetechnology.com",
        "official_contact_channel": "mailto:hr@maetechnology.com",
        "verified_public_contact": "hr@maetechnology.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "Director / Operations Head",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Founder reviews direct discovery call script (no unverified software claims).",
        "confidence": "medium",
    },
    {
        "name": "Wendt (India) Limited",
        "website": "https://www.wendtindia.com",
        "geography_bucket": "hosur",
        "country": "India",
        "location": "SIPCOT Industrial Complex, Hosur, Tamil Nadu 635126, India",
        "industry": "Precision Engineering & CNC Manufacturing",
        "company_size": "500-1000 employees (publicly listed)",
        "company_description": (
            "Manufacturer of super-abrasives, precision CNC grinding machines, and tooling services."
        ),
        "icp_fit_notes": "Established SIPCOT Hosur precision manufacturer; higher procurement overhead.",
        "evidence_summary": (
            "Plant & HQ at #69/70 SIPCOT Industrial Complex, Hosur; verified public email "
            "wil@wendtindia.com and phone +91-4344-405500."
        ),
        "analyst_hypothesis": (
            "Reporting/integration automation across shop-floor & ERP could be explored only after IT leader "
            "introduction (hypothesis; vendor onboarding cycle likely slower)."
        ),
        "growth_signals": "Multi-product precision engineering & CNC tooling operations in Hosur.",
        "source_url": "https://www.wendtindia.com",
        "official_contact_channel": "mailto:wil@wendtindia.com",
        "verified_public_contact": "wil@wendtindia.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "Head of IT / Digital Transformation",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Hold in Priority C/B pending warm intro to IT/plant ops leadership.",
        "confidence": "low",
    },
    {
        "name": "Titan Engineering & Automation Limited (TEAL)",
        "website": "https://www.titanteal.com",
        "geography_bucket": "hosur",
        "country": "India",
        "location": "SIPCOT & Denkanikottai Rd, Hosur, Tamil Nadu, India",
        "industry": "Industrial Automation & Precision Manufacturing",
        "company_size": "1000+ employees (enterprise Tata subsidiary)",
        "company_description": (
            "Automation solutions, custom assembly robotics, and precision manufacturing subsidiary of Titan."
        ),
        "icp_fit_notes": "Major Hosur automation enterprise; long enterprise vendor qualification cycles.",
        "evidence_summary": (
            "Two Hosur units (Unit-I SIPCOT 635126, Unit-II Denkanikottai Rd 635110); public Unit-II "
            "line +91 4344 431520."
        ),
        "analyst_hypothesis": (
            "Internal engineering depth & Tata enterprise procurement make TEAL a poor first-customer sprint "
            "target compared to SME manufacturers (hypothesis)."
        ),
        "growth_signals": "Aerospace, defence, and semiconductor precision manufacturing lines.",
        "source_url": "https://www.titanteal.com",
        "official_contact_channel": "https://www.titanteal.com",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Head of Digital Engineering",
        "recommended_offer_key": "custom-software-engineering",
        "recommended_next_action": "Keep low priority until Eldrion has enterprise case studies.",
        "confidence": "low",
    },
    # --- REST OF INDIA (6, preserves FunnelKit!) ---
    {
        "name": "FunnelKit",
        "website": "https://www.funnelkit.com",
        "geography_bucket": "rest_of_india",
        "country": "India",
        "location": "India (remote / Wisetr Technology & Wisetr INC)",
        "industry": "B2B SaaS / Marketing Automation & E-Commerce",
        "company_size": "50-150 employees",
        "company_description": (
            "WordPress/WooCommerce funnel builder, CRM, and automated email/SMS marketing platform with "
            "MCP AI integrations."
        ),
        "icp_fit_notes": "Compact engineering-led SaaS actively building AI & MCP tooling.",
        "evidence_summary": (
            "Live MCP (Model Context Protocol) integration connecting ChatGPT, Claude, and Cursor for store "
            "analytics/automation; India engineering hiring across AI Engineering, React, PHP via tech boards."
        ),
        "analyst_hypothesis": (
            "Expanding MCP tool surfaces create concrete security, prompt-injection, and reliability QA "
            "needs well suited to a 4-week AI Workflow Engineering sprint (hypothesis)."
        ),
        "growth_signals": "Shipping MCP AI integrations and hiring AI Engineering/Product Design talent.",
        "source_url": "https://www.funnelkit.com",
        "official_contact_channel": "https://www.funnelkit.com/support",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Co-founder / Head of Product & AI",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Identify Wisetr/FunnelKit leadership contact before drafting MCP audit note.",
        "confidence": "high",
        "preserve_existing": True,
    },
    {
        "name": "Darwinbox",
        "website": "https://darwinbox.com",
        "geography_bucket": "rest_of_india",
        "country": "India",
        "location": "HITEC City, Hyderabad, India",
        "industry": "B2B SaaS / AI HR Tech",
        "company_size": "500-1000+ employees (enterprise)",
        "company_description": "AI-powered human capital management (HCM) and HR automation platform.",
        "icp_fit_notes": "Enterprise HR SaaS headquartered in Hyderabad; verified contact@darwinbox.com.",
        "evidence_summary": (
            "Hyderabad HQ (RMZ Futura, HITEC City) and Mumbai office; verified public email "
            "contact@darwinbox.com."
        ),
        "analyst_hypothesis": (
            "Direct platform build is internal; realistic entry limited to customer-side integration "
            "consulting (hypothesis)."
        ),
        "growth_signals": "Multi-city enterprise HCM expansion.",
        "source_url": "https://darwinbox.com/contact-us",
        "official_contact_channel": "mailto:contact@darwinbox.com",
        "verified_public_contact": "contact@darwinbox.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "VP Integrations / Partner Lead",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Track partner ecosystem rather than direct cold pitch.",
        "confidence": "low",
    },
    {
        "name": "WebEngage",
        "website": "https://webengage.com",
        "geography_bucket": "rest_of_india",
        "country": "India",
        "location": "Mumbai (offices in Bengaluru & Gurugram), India",
        "industry": "B2B SaaS / CDP & Marketing Automation",
        "company_size": "300-600 employees",
        "company_description": "Retention OS, Customer Data Platform, and omnichannel marketing automation.",
        "icp_fit_notes": "Multi-city Indian SaaS with public sales@webengage.com and support@webengage.com.",
        "evidence_summary": (
            "Confirmed Mumbai, Bengaluru (Bellandur), and Gurugram offices; AI-driven omnichannel "
            "marketing automation platform; sales@webengage.com verified."
        ),
        "analyst_hypothesis": (
            "Mid-market CDP customers often need custom CRM/data-warehouse integrations (hypothesis)."
        ),
        "growth_signals": "Multi-hub India operations including Bengaluru Bellandur office.",
        "source_url": "https://webengage.com",
        "official_contact_channel": "mailto:sales@webengage.com",
        "verified_public_contact": "sales@webengage.com",
        "contact_verification_status": "verified",
        "decision_maker_role": "Solutions Engineering / Partnerships Lead",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Check WebEngage partner/agency network entry criteria.",
        "confidence": "medium",
    },
    {
        "name": "Druva",
        "website": "https://www.druva.com",
        "geography_bucket": "rest_of_india",
        "country": "India",
        "location": "Pune, Maharashtra, India",
        "industry": "Enterprise SaaS / Cloud Data Protection",
        "company_size": "1000+ employees (enterprise)",
        "company_description": "SaaS data protection, cyber-resiliency, and autonomous ransomware recovery.",
        "icp_fit_notes": "Large Pune R&D center; slower enterprise procurement cycle.",
        "evidence_summary": (
            "Pune office at The Pavilion, Senapati Bapat Road; India sales line +91 (0) 20 6726 3300."
        ),
        "analyst_hypothesis": (
            "Low short-term fit for first ₹1L sprint due to enterprise scale (hypothesis)."
        ),
        "growth_signals": "Global AI-powered cyber-resiliency positioning.",
        "source_url": "https://www.druva.com/about/contact-us",
        "official_contact_channel": "https://www.druva.com/about/contact-us",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Director of Engineering / Security Automation",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Keep in backlog monitor; prioritize faster mid-market targets first.",
        "confidence": "low",
    },
    {
        "name": "Icertis",
        "website": "https://www.icertis.com",
        "geography_bucket": "rest_of_india",
        "country": "India",
        "location": "Pune, Maharashtra, India",
        "industry": "Enterprise SaaS / AI Contract Lifecycle Management",
        "company_size": "1000+ employees (enterprise)",
        "company_description": "AI-native contract lifecycle management (CLM) platform (Vera AI).",
        "icp_fit_notes": "Global enterprise CLM with major Pune AI/ML R&D center.",
        "evidence_summary": (
            "Major Pune engineering centers (ICC Trade Tower & Baner) building Vera AI CLM platform."
        ),
        "analyst_hypothesis": (
            "Too large for direct initial sprint; partner/ecosystem implementation path only (hypothesis)."
        ),
        "growth_signals": "Expanded Vera AI platform development in Pune.",
        "source_url": "https://www.icertis.com/company/contact/",
        "official_contact_channel": "https://www.icertis.com/company/contact/",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Partner Alliances / Implementation Director",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Monitor only; deprioritize for Phase 7 first-revenue sprint.",
        "confidence": "low",
    },
    {
        "name": "BrowserStack",
        "website": "https://www.browserstack.com",
        "geography_bucket": "rest_of_india",
        "country": "India",
        "location": "Mumbai, Maharashtra, India",
        "industry": "B2B SaaS / Developer & AI Test Automation",
        "company_size": "1000+ employees (enterprise)",
        "company_description": "Web & mobile testing cloud with agentic AI test generation and automation.",
        "icp_fit_notes": "Large Mumbai developer-platform leader; strong internal QA/engineering.",
        "evidence_summary": (
            "Mumbai HQ (Oberoi Commerz II, Goregaon East); shipping agentic AI test generation features."
        ),
        "analyst_hypothesis": (
            "Unlikely buyer for small external build sprint; monitor partner/integration listings (hypothesis)."
        ),
        "growth_signals": "Rollout of agentic AI testing features.",
        "source_url": "https://www.browserstack.com/contact",
        "official_contact_channel": "https://www.browserstack.com/contact",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Head of Ecosystem / Developer Partnerships",
        "recommended_offer_key": "custom-software-engineering",
        "recommended_next_action": "Keep low priority for direct sprint sales.",
        "confidence": "low",
    },
    # --- INTERNATIONAL (4) ---
    {
        "name": "n8n",
        "website": "https://n8n.io",
        "geography_bucket": "international",
        "country": "Germany",
        "location": "Berlin, Germany (global remote)",
        "industry": "Developer Tools / AI Workflow Automation",
        "company_size": "50-200 employees",
        "company_description": "Source-available low-code/code workflow & AI agent orchestration platform.",
        "icp_fit_notes": "Global automation leader — strong ecosystem & community integration fit.",
        "evidence_summary": (
            "Active AI agent graph ecosystem with community forum https://community.n8n.io and self-hosted "
            "enterprise workflows."
        ),
        "analyst_hypothesis": (
            "Potential verified partner/service-provider channel delivering n8n+Python automation sprints to "
            "mutual clients (hypothesis)."
        ),
        "growth_signals": "Rapid global adoption of AI agent workflow nodes.",
        "source_url": "https://n8n.io",
        "official_contact_channel": "https://community.n8n.io",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Partner Ecosystem / DevRel Lead",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Evaluate partner directory listing as inbound client channel.",
        "confidence": "medium",
    },
    {
        "name": "Trigger.dev",
        "website": "https://trigger.dev",
        "geography_bucket": "international",
        "country": "United Kingdom",
        "location": "London, UK (global remote)",
        "industry": "Developer Tools / Durable AI Workflows",
        "company_size": "15-50 employees",
        "company_description": "Open-source TypeScript background job & durable AI workflow runtime.",
        "icp_fit_notes": "Lean global devtool team focused on long-running AI executions & retries.",
        "evidence_summary": (
            "Active open-source runtime & Discord community focused on durable AI agent execution queues."
        ),
        "analyst_hypothesis": (
            "Ecosystem/integration template partnerships or starter blueprints could build authority "
            "(unconfirmed hypothesis)."
        ),
        "growth_signals": "Open-source AI durable execution adoption.",
        "source_url": "https://trigger.dev",
        "official_contact_channel": "https://trigger.dev",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Founders / DevRel Lead",
        "recommended_offer_key": "ai-workflow-engineering",
        "recommended_next_action": "Monitor integration showcase opportunities; secondary vs India sales.",
        "confidence": "low",
    },
    {
        "name": "Cal.com",
        "website": "https://cal.com",
        "geography_bucket": "international",
        "country": "United States",
        "location": "Global remote (US entity)",
        "industry": "Open-Source SaaS / Scheduling Infrastructure",
        "company_size": "30-100 employees",
        "company_description": "Open-source scheduling infrastructure widely integrated with AI assistants.",
        "icp_fit_notes": "Open-source SaaS with active GitHub engineering & integration ecosystem.",
        "evidence_summary": (
            "Open-source repository calcom/cal.com actively maintained; frequent integration target for "
            "AI booking assistants and n8n/Trigger.dev workflows."
        ),
        "analyst_hypothesis": (
            "B2B integration/customization projects for Cal.com adopters may be viable via ecosystem "
            "presence (hypothesis)."
        ),
        "growth_signals": "Strong open-source contributor and enterprise scheduling ecosystem.",
        "source_url": "https://cal.com",
        "official_contact_channel": "https://cal.com",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "Ecosystem / Partnerships Lead",
        "recommended_offer_key": "custom-software-engineering",
        "recommended_next_action": "Keep in international ecosystem watchlist.",
        "confidence": "low",
    },
    {
        "name": "Resend",
        "website": "https://resend.com",
        "geography_bucket": "international",
        "country": "United States",
        "location": "Global remote (US entity)",
        "industry": "Developer Tools / Email API Infrastructure",
        "company_size": "20-80 employees",
        "company_description": "Developer-first email API used in transactional apps and AI agent inboxes.",
        "icp_fit_notes": "Lean global API company directly complementary to Eldrion Email Intelligence.",
        "evidence_summary": (
            "Developer-first email API widely integrated into automated workflows and AI agent notifications."
        ),
        "analyst_hypothesis": (
            "Ecosystem integration/reference-app showcase rather than direct sprint buyer (hypothesis)."
        ),
        "growth_signals": "Fast developer adoption for transactional & AI agent messaging.",
        "source_url": "https://resend.com",
        "official_contact_channel": "https://resend.com",
        "verified_public_contact": "",
        "contact_verification_status": "none_public",
        "decision_maker_role": "DevRel / Integrations Lead",
        "recommended_offer_key": "business-automation-integration",
        "recommended_next_action": "Low priority for direct cold sale; keep on tech-partner list.",
        "confidence": "low",
    },
)
