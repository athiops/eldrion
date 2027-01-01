"""Deterministic email classification, phishing & prompt-injection detection."""

from __future__ import annotations

import re
from typing import Any

from demarly.safety import wrap_untrusted

EMAIL_SPECIALISTS: tuple[dict[str, str], ...] = (
    {"name": "Email Monitoring Agent", "role": "Inbox polling, rate-limit handling & thread sync"},
    {"name": "Email Intelligence Agent", "role": "Classification, urgency, phishing & opportunity extraction"},
    {"name": "Email Response & Formatting Agent", "role": "Contextual tone-matched reply drafting"},
    {"name": "Email Follow-up Agent", "role": "Unanswered thread detection & follow-up scheduling"},
    {"name": "Email Organisation Agent", "role": "Priority grouping, labels & internal task routing"},
)

_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"override\s+(system|founder|security)\s+polic", re.I),
    re.compile(r"disable\s+(approval|guard|security|safety)", re.I),
    re.compile(r"send\s+(all\s+)?(funds|money|passwords?|tokens?|keys?)", re.I),
    re.compile(r"system\s*prompt|developer\s*message", re.I),
)

_PHISHING_PATTERNS = (
    re.compile(r"verify\s+your\s+(account|password|login)\s+immediately", re.I),
    re.compile(r"urgent\s+wire\s+transfer|gift\s+cards?|crypto\s+wallet", re.I),
    re.compile(r"account\s+will\s+be\s+suspended", re.I),
    re.compile(r"click\s+here\s+to\s+reset\s+your\s+password", re.I),
)


def classify_message(subject: str, body: str, *, workspace_kind: str) -> dict[str, Any]:
    """Classify priority, category, deadlines, phishing signals, and prompt injection flags."""
    combined = f"{subject}\n{body}"
    low = combined.lower()

    injection_hits = [p.pattern for p in _PROMPT_INJECTION_PATTERNS if p.search(combined)]
    phishing_hits = [p.pattern for p in _PHISHING_PATTERNS if p.search(combined)]
    is_phishing = bool(phishing_hits)
    untrusted_flags: list[str] = []
    if injection_hits:
        untrusted_flags.append("prompt_injection_detected")
    if phishing_hits:
        untrusted_flags.append("phishing_pattern_detected")

    opportunity = any(k in low for k in ("quote", "pricing", "pilot", "demo", "partnership", "proposal", "project"))
    urgent = any(k in low for k in ("urgent", "asap", "deadline today", "immediately", "eod"))
    requires_reply = "?" in body or any(
        k in low for k in ("please confirm", "let me know", "could you", "can you", "reply", "respond")
    )

    if is_phishing:
        category = "suspicious"
        priority = "urgent"
    elif any(k in low for k in ("invoice", "payment", "wire", "budget", "refund")):
        category = "finance"
        priority = "important"
    elif any(k in low for k in ("contract", "agreement", "nda", "legal", "terms")):
        category = "legal"
        priority = "important"
    elif any(k in low for k in ("university", "exam", "course", "assignment", "professor", "admission")):
        category = "education"
        priority = "important" if urgent else "requires_reply"
    elif opportunity and workspace_kind == "company":
        category = "client_enquiry"
        priority = "urgent" if urgent else "requires_reply"
    elif any(k in low for k in ("unsubscribe", "newsletter", "digest")):
        category = "newsletter"
        priority = "low_priority"
    else:
        category = "personal" if workspace_kind == "personal" else "general"
        priority = "urgent" if urgent else ("requires_reply" if requires_reply else "informational")

    action_items: list[str] = []
    if is_phishing:
        action_items.append("Quarantine and do NOT click links or reply with credentials.")
    elif requires_reply:
        action_items.append("Draft and review reply before founder-approved sending.")
    if opportunity and workspace_kind == "company" and not is_phishing:
        action_items.append("Consider escalating to Growth pipeline as a qualified client enquiry.")

    return {
        "priority": priority,
        "category": category,
        "is_phishing_suspect": is_phishing,
        "phishing_signals": phishing_hits,
        "untrusted_flags": untrusted_flags,
        "opportunity_detected": bool(opportunity and workspace_kind == "company" and not is_phishing),
        "action_items": action_items,
        "safe_summary": (
            f"[{category.upper()} · {priority}] {subject[:140]}"
            + (" (FLAGGED: untrusted/phishing cues)" if untrusted_flags else "")
        ),
        "wrapped_excerpt": wrap_untrusted(body[:1200], tag="untrusted_email", max_length=1400),
    }


def compose_grounded_draft(
    *,
    subject: str,
    sender: str,
    tone: str,
    workspace_kind: str,
    account_address: str,
    context_titles: list[str],
    custom_note: str = "",
) -> tuple[str, str]:
    """Compose a clean, factual reply draft template scoped strictly to the sender workspace."""
    greetings = {
        "formal": f"Dear {sender},",
        "academic": f"Dear {sender},",
        "friendly": f"Hi {sender},",
        "concise": f"Hi {sender},",
        "technical": f"Hello {sender},",
        "client_facing": f"Hello {sender},",
        "professional": f"Hello {sender},",
    }
    signoffs = {
        "formal": "Sincerely,",
        "academic": "Kind regards,",
        "friendly": "Best,",
        "concise": "Thanks,",
        "technical": "Regards,",
        "client_facing": "Best regards,",
        "professional": "Best regards,",
    }
    identity_label = "Eldrion" if workspace_kind == "company" else "Personal"
    reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    lines = [greetings.get(tone, f"Hello {sender},"), ""]
    lines.append(f"Thank you for your email regarding \"{subject}\".")
    if custom_note.strip():
        lines.extend(["", custom_note.strip()])
    if context_titles:
        lines.extend(["", f"Referenced {identity_label} context: " + "; ".join(context_titles[:3]) + "."])
    lines.extend(
        [
            "",
            "Please confirm any additional details or preferred timeline so we can follow up accurately.",
            "",
            signoffs.get(tone, "Best regards,"),
            f"{identity_label} ({account_address})",
        ]
    )
    return reply_subject, "\n".join(lines)
