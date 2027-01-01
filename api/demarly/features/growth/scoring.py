"""Transparent, conservative 10-factor (100-point) prospect opportunity scoring engine.

Rules:
- Reproducible and deterministic (same inputs always produce identical score & explanation).
- Never infers budgets, purchase intent, or decision-maker identities without explicit evidence.
- Unknown or missing information receives conservative scores and is listed in `missing_info`.
- Stale evidence (> expiry window) cannot qualify as `priority_a`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

# Weights strictly sum to 100.
FACTOR_WEIGHTS: dict[str, int] = {
    "icp_fit": 15,
    "evidence_of_need": 15,
    "buying_signals": 12,
    "service_relevance": 12,
    "growth_signals": 8,
    "contact_accessibility": 10,
    "commercial_potential": 8,
    "delivery_feasibility": 8,
    "expected_gross_margin": 6,
    "evidence_freshness": 6,
}

QUALIFICATION_ACTIONS: dict[str, str] = {
    "priority_a": "Prepare tailored dossier & founder-reviewed intro draft; do NOT send without approval.",
    "priority_b": "Run targeted research to close missing contact/need evidence before proposing.",
    "priority_c": "Keep in backlog monitor; refresh public evidence before investing sales effort.",
    "disqualified": "Do not pursue actively; document reason and archive unless signals change.",
}


def compute_freshness(
    last_verified_at: datetime | None,
    *,
    has_source_url: bool,
    expiry_days: int = 90,
    now: datetime | None = None,
) -> tuple[str, int | None]:
    """Return (freshness_status, age_days). Missing source or timestamp => ('missing', None)."""
    if not has_source_url or last_verified_at is None:
        return "missing", None
    ref_now = now or datetime.now(UTC)
    if last_verified_at.tzinfo is None:
        last_verified_at = last_verified_at.replace(tzinfo=UTC)
    age_days = max(0, (ref_now - last_verified_at).days)
    if age_days > expiry_days:
        return "stale", age_days
    if age_days > max(1, expiry_days - 20):
        return "expiring_soon", age_days
    return "fresh", age_days


def score_prospect(
    company: dict[str, Any],
    *,
    offer_margin_pct: float | None = None,
    has_verified_budget: bool = False,
    expiry_days: int | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute a 10-factor transparent score (0-100), qualification status, and missing info."""
    exp_days = int(expiry_days or company.get("evidence_expiry_days") or 90)
    source_url = (company.get("source_url") or "").strip()
    evidence = (company.get("evidence_summary") or "").strip()
    icp_notes = (company.get("icp_fit_notes") or "").strip()
    growth_sig = (company.get("growth_signals") or "").strip()
    industry = (company.get("industry") or "").strip().lower()
    geo = (company.get("geography_bucket") or "other").strip().lower()
    size = (company.get("company_size") or "").strip().lower()
    contact_email = (company.get("verified_public_contact") or "").strip()
    contact_channel = (company.get("official_contact_channel") or "").strip()
    contact_ver = (company.get("contact_verification_status") or "unverified").strip().lower()
    offer_key = (company.get("recommended_offer_key") or "").strip()
    confidence = (company.get("confidence") or "low").strip().lower()
    last_ver = company.get("last_verified_at")

    freshness_status, age_days = compute_freshness(
        last_ver, has_source_url=bool(source_url), expiry_days=exp_days, now=now
    )

    factors: list[dict[str, Any]] = []
    missing_global: list[str] = []

    def add_factor(key: str, label: str, pts: int, explanation: str, support: str, miss: str = "") -> None:
        w = FACTOR_WEIGHTS[key]
        clamped = max(0, min(w, int(pts)))
        if miss:
            missing_global.append(miss)
        factors.append(
            {
                "factor": key,
                "label": label,
                "score": clamped,
                "weight": w,
                "explanation": explanation,
                "supporting_evidence": support,
                "missing_information": miss,
            }
        )

    # 1. ICP Fit (15)
    is_core_icp = any(k in industry for k in ("saas", "ai", "software", "automation", "data", "tech", "fin", "ops"))
    is_mfg_icp = any(k in industry for k in ("manufactur", "engineering", "automotive", "industrial"))
    if is_core_icp and icp_notes:
        icp_pts = 13 if geo in ("chennai", "bengaluru", "rest_of_india") else 11
        add_factor("icp_fit", "ICP fit", icp_pts, "Matches target B2B SaaS / AI / software ICP.", icp_notes)
    elif is_mfg_icp and icp_notes:
        add_factor("icp_fit", "ICP fit", 10, "Mid-market industrial/automation fit for integration sprints.", icp_notes)
    elif icp_notes:
        add_factor(
            "icp_fit",
            "ICP fit",
            7,
            "Partial ICP notes present; verify buyer profile.",
            icp_notes,
            "ICP confirmation",
        )
    else:
        add_factor("icp_fit", "ICP fit", 3, "Insufficient ICP profile documented.", "", "ICP fit profile")

    # 2. Evidence of Business Need (15)
    ev_lower = evidence.lower()
    strong_need = any(
        k in ev_lower
        for k in ("ai agent", "mcp", "agentic", "automation", "workflow", "ocr", "kyc", "pipeline", "hiring", "api")
    )
    if evidence and source_url and strong_need and confidence == "high":
        add_factor(
            "evidence_of_need",
            "Evidence of business need",
            13,
            "Concrete public product/engineering signal with high confidence.",
            evidence[:220],
        )
    elif evidence and source_url and strong_need:
        add_factor(
            "evidence_of_need",
            "Evidence of business need",
            10,
            "Public evidence suggests relevant engineering/AI need (needs direct validation).",
            evidence[:220],
            "Direct buyer confirmation of pain point",
        )
    elif evidence and source_url:
        add_factor(
            "evidence_of_need",
            "Evidence of business need",
            6,
            "General public evidence only; specific problem not confirmed.",
            evidence[:220],
            "Specific workflow/engineering need evidence",
        )
    else:
        add_factor(
            "evidence_of_need",
            "Evidence of business need",
            0,
            "No sourced evidence of business need.",
            "",
            "Sourced business need evidence",
        )

    # 3. Buying Signals (12)
    sig_text = f"{ev_lower} {growth_sig.lower()}"
    has_hiring = "hiring" in sig_text or "career" in sig_text
    has_launch = any(k in sig_text for k in ("mcp", "agentic", "ai agent", "launch", "platform", "autonomous"))
    if has_hiring and has_launch:
        add_factor(
            "buying_signals",
            "Buying signals",
            10,
            "Both active relevant hiring and AI/automation product expansion observed.",
            growth_sig[:200] or evidence[:200],
            "Confirmed active vendor buying intent",
        )
    elif has_hiring or has_launch:
        add_factor(
            "buying_signals",
            "Buying signals",
            7,
            "Single public signal (hiring or product initiative); intent unconfirmed.",
            growth_sig[:200] or evidence[:200],
            "Confirmed buying intent / timeline",
        )
    else:
        add_factor(
            "buying_signals",
            "Buying signals",
            2,
            "No verified buying signals beyond company profile.",
            "",
            "Buying signals (hiring, launches, RFPs)",
        )

    # 4. Service Relevance (12)
    if offer_key in ("ai-workflow-engineering", "custom-software-engineering", "business-automation-integration"):
        add_factor(
            "service_relevance",
            "Service relevance",
            11 if strong_need else 8,
            f"Maps cleanly to canonical package `{offer_key}`.",
            offer_key,
        )
    else:
        add_factor(
            "service_relevance",
            "Service relevance",
            3,
            "No canonical Eldrion package mapped yet.",
            "",
            "Service package mapping",
        )

    # 5. Company Growth Signals (8)
    if growth_sig and (has_hiring or "office" in sig_text or "expand" in sig_text or "global" in sig_text):
        add_factor(
            "growth_signals",
            "Company growth signals",
            7,
            "Observable hiring, multi-hub presence, or product growth.",
            growth_sig[:200],
        )
    elif growth_sig:
        add_factor(
            "growth_signals",
            "Company growth signals",
            4,
            "Limited growth signal noted.",
            growth_sig[:200],
            "Verified growth/hiring momentum",
        )
    else:
        add_factor(
            "growth_signals",
            "Company growth signals",
            1,
            "No verified growth signals recorded.",
            "",
            "Growth / hiring / expansion signal",
        )

    # 6. Contact Accessibility (10) — STRICTLY CONSERVATIVE!
    if contact_email and contact_ver == "verified":
        add_factor(
            "contact_accessibility",
            "Contact accessibility",
            7,
            "Verified public business email found (no named decision-maker email assumed).",
            contact_email,
            "Named decision-maker direct contact",
        )
    elif contact_channel:
        add_factor(
            "contact_accessibility",
            "Contact accessibility",
            4,
            "Official web contact/careers portal only; no verified email address.",
            contact_channel,
            "Verified public business email or decision-maker contact",
        )
    else:
        add_factor(
            "contact_accessibility",
            "Contact accessibility",
            1,
            "No verified contact channel recorded.",
            "",
            "Official contact channel & email",
        )

    # 7. Commercial Potential (8) — NEVER infer budgets without evidence!
    is_enterprise_giant = any(k in size for k in ("10,000", "5,000+", "enterprise", "publicly listed"))
    if has_verified_budget:
        add_factor("commercial_potential", "Commercial potential", 8, "Verified budget signal recorded.", "budget")
    elif is_enterprise_giant:
        add_factor(
            "commercial_potential",
            "Commercial potential",
            3,
            "Large enterprise procurement cycle; harder first-customer win for ₹1L sprint.",
            size or "large enterprise",
            "Verified budget & accessible sponsor",
        )
    else:
        add_factor(
            "commercial_potential",
            "Commercial potential",
            4,
            "Conservative baseline: no verified budget or purchasing commitment claimed.",
            "",
            "Verified budget & procurement readiness",
        )

    # 8. Delivery Feasibility (8)
    if is_enterprise_giant:
        add_factor(
            "delivery_feasibility",
            "Delivery feasibility",
            4,
            "Enterprise compliance/vendor onboarding may exceed solo 3-8 week sprint capacity.",
            size,
            "Vendor onboarding & security requirements",
        )
    elif offer_key == "business-automation-integration":
        add_factor(
            "delivery_feasibility",
            "Delivery feasibility",
            8,
            "High feasibility: 3-week integration sprint matches core Python/API skills.",
            offer_key,
        )
    elif offer_key in ("ai-workflow-engineering", "custom-software-engineering"):
        add_factor(
            "delivery_feasibility",
            "Delivery feasibility",
            7,
            "Strong feasibility within 4-8 week fixed-scope engineering sprint.",
            offer_key,
        )
    else:
        add_factor(
            "delivery_feasibility",
            "Delivery feasibility",
            3,
            "Unmapped delivery scope.",
            "",
            "Feasibility check",
        )

    # 9. Expected Gross Margin (6)
    if offer_margin_pct is not None and offer_margin_pct >= 60.0:
        add_factor(
            "expected_gross_margin",
            "Expected gross margin",
            6,
            f"Mapped package projects {offer_margin_pct:.1f}% gross margin (>=60% floor).",
            f"{offer_margin_pct:.1f}%",
        )
    elif offer_margin_pct is not None and offer_margin_pct >= 40.0:
        add_factor(
            "expected_gross_margin",
            "Expected gross margin",
            4,
            f"Mapped package projects {offer_margin_pct:.1f}% margin (below 60% target).",
            f"{offer_margin_pct:.1f}%",
            "Margin improvement or price review",
        )
    else:
        add_factor(
            "expected_gross_margin",
            "Expected gross margin",
            2,
            "Margin unverified or below 40% floor.",
            "",
            "Offer cost & gross margin verification",
        )

    # 10. Evidence Freshness (6)
    if freshness_status == "fresh" and (age_days is not None and age_days <= 30):
        add_factor("evidence_freshness", "Evidence freshness", 6, f"Verified {age_days}d ago (fresh).", source_url)
    elif freshness_status == "fresh":
        add_factor("evidence_freshness", "Evidence freshness", 4, f"Verified {age_days}d ago.", source_url)
    elif freshness_status == "expiring_soon":
        add_factor(
            "evidence_freshness",
            "Evidence freshness",
            2,
            f"Evidence expiring soon ({age_days}d / {exp_days}d window).",
            source_url,
            "Refresh public evidence before expiry",
        )
    else:
        add_factor(
            "evidence_freshness",
            "Evidence freshness",
            0,
            f"Evidence is {freshness_status} ({'age unknown' if age_days is None else f'{age_days}d old'}).",
            source_url,
            "Re-verify current public evidence",
        )

    total = sum(f["score"] for f in factors)
    ev_score = next(f["score"] for f in factors if f["factor"] == "evidence_of_need")

    if total >= 72 and ev_score >= 10 and freshness_status == "fresh":
        qual_status = "priority_a"
    elif total >= 55:
        qual_status = "priority_b"
    elif total >= 35:
        qual_status = "priority_c"
    else:
        qual_status = "disqualified"

    # Legacy 4-bucket projection (each 0-25) for backward compatibility.
    legacy_fit = min(25, round(((factors[0]["score"] + factors[3]["score"]) / 27.0) * 25))
    legacy_demand = min(25, round(((factors[1]["score"] + factors[4]["score"]) / 23.0) * 25))
    legacy_budget = min(25, round(((factors[6]["score"] + factors[8]["score"]) / 14.0) * 25))
    legacy_signal = min(25, round(((factors[2]["score"] + factors[5]["score"] + factors[9]["score"]) / 28.0) * 25))

    return {
        "total_score": total,
        "qualification_status": qual_status,
        "recommended_action": QUALIFICATION_ACTIONS[qual_status],
        "evidence_freshness_status": freshness_status,
        "evidence_age_days": age_days,
        "factors": factors,
        "missing_info": list(dict.fromkeys(missing_global)),
        "legacy_scores": {
            "fit_score": legacy_fit,
            "demand_score": legacy_demand,
            "budget_score": legacy_budget,
            "signal_score": legacy_signal,
        },
        "disclaimer": (
            "Conservative public-evidence score only. Does NOT assert customer budget, buying intent, "
            "or decision-maker interest."
        ),
    }
