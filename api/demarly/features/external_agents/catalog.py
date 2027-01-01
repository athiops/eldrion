"""Canonical 10-provider external agent technical feasibility matrix.

Grounded strictly in verified repository adapters (`dots`, `agents/setup.py`,
`agents/connect_service.py`, `agents/delivery.py`, `vps_connector`, `bridge`, `handoffs`).
Zero invented APIs; never claims a connection record equals a live working agent.
"""

from __future__ import annotations

from typing import Any

SUPPORTED_DEPARTMENTS: tuple[str, ...] = (
    "executive-office",
    "marketing",
    "sales",
    "market-intelligence",
    "engineering",
    "ai-research",
    "finance",
    "operations",
    "personal",
)

ALLOWED_REVENUE_TASKS: frozenset[str] = frozenset(
    {
        "prospect_research",
        "customer_intelligence",
        "competitor_analysis",
        "lead_research",
        "proposal_draft",
        "sales_analysis",
    }
)

FORBIDDEN_AUTONOMOUS_TASKS: frozenset[str] = frozenset(
    {
        "external_send",
        "send_email",
        "send_outreach",
        "sign_contract",
        "commit_price",
        "transfer_funds",
        "production_deploy",
    }
)

PROVIDER_MATRIX: tuple[dict[str, Any], ...] = (
    {
        "provider_key": "openai_dot",
        "label": "OpenAI Dot",
        "family": "cloud",
        "support_tier": "native_supported",
        "mechanism": "MCP Streamable HTTP + MCP Events (events/subscribe) + Standard Webhooks signed callback",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools", "handoff_inbox", "signed_wake_events"],
        "limitations": (
            "Requires public HTTPS MCP URL and ChatGPT workspace permission for private plugins & monitoring. "
            "No event replay (cursor: null). Live Dot verification required."
        ),
        "health_check_method": "OAuth grant active + event_subscriptions expiry + signed test handoff echo",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/dots/, docs/build/ADAPTER-dots.md",
    },
    {
        "provider_key": "claude_duet",
        "label": "Claude Duet",
        "family": "cloud",
        "support_tier": "user_guided_pull",
        "mechanism": "Remote Streamable HTTP MCP + OAuth custom connector on claude.ai (pull-only)",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools", "handoff_inbox_pull"],
        "limitations": (
            "Pull-only (checks_when_asked). No documented push/webhook wake API implemented for Duet; "
            "user enables connector on claude.ai and asks Duet to check inbox."
        ),
        "health_check_method": "OAuth grant status + link.last_seen_at + manual test handoff",
        "can_execute_programmatically": False,
        "code_evidence": "api/demarly/features/agents/setup.py",
    },
    {
        "provider_key": "grok_bot",
        "label": "Grok Bot",
        "family": "cloud",
        "support_tier": "supported_adapter",
        "mechanism": "Remote Streamable HTTP MCP + OAuth + optional user-configured 10-min routine wake",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools", "handoff_inbox_pull", "scheduled_check"],
        "limitations": (
            "No native push webhook; relies on user enabling recurring check in Grok app. "
            "Verify routine_correlation timestamp to confirm live schedule."
        ),
        "health_check_method": "OAuth grant + schedule recency (delivery.grok_test)",
        "can_execute_programmatically": False,
        "code_evidence": "api/demarly/features/agents/delivery.py, setup.py",
    },
    {
        "provider_key": "muse",
        "label": "Muse",
        "family": "cloud",
        "support_tier": "user_guided_pull",
        "mechanism": "User-guided custom remote Streamable HTTP MCP + OAuth (if client permits)",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools_if_supported", "handoff_inbox_pull"],
        "limitations": (
            "No verified public wake/event API or headless execution channel. "
            "Treat as manual-only / unverified until live Muse client completes OAuth & test handoff."
        ),
        "health_check_method": "OAuth grant + manual test handoff receipt",
        "can_execute_programmatically": False,
        "code_evidence": "api/demarly/features/agents/setup.py",
    },
    {
        "provider_key": "claude_code",
        "label": "Claude Code",
        "family": "terminal",
        "support_tier": "supported_adapter",
        "mechanism": "CLI `claude mcp add --transport http` + OAuth (`claude mcp login`) / optional bridge",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools", "handoff_inbox", "local_workspace_execution"],
        "limitations": "Requires local session running and authenticated; filesystem/shell restrictions apply.",
        "health_check_method": "OAuth grant + link.last_seen_at + test handoff completion",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/agents/setup.py, api/demarly/features/bridge/",
    },
    {
        "provider_key": "codex",
        "label": "Codex",
        "family": "terminal",
        "support_tier": "supported_adapter",
        "mechanism": "CLI `codex mcp add --url` + OAuth (`codex mcp login`)",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools", "handoff_inbox", "local_workspace_execution"],
        "limitations": "Requires active local Codex CLI login and session launch.",
        "health_check_method": "OAuth grant + link.last_seen_at + test handoff completion",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/agents/setup.py",
    },
    {
        "provider_key": "hermes_cli",
        "label": "Hermes CLI",
        "family": "terminal",
        "support_tier": "supported_adapter",
        "mechanism": "CLI `hermes mcp add --url --auth oauth` + `hermes mcp login`",
        "auth_mode": "oauth",
        "capabilities": ["mcp_tools", "handoff_inbox", "interactive_session"],
        "limitations": "Interactive CLI session required; keep demarly_register and handoff tools enabled.",
        "health_check_method": "OAuth grant + link.last_seen_at + test handoff completion",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/agents/setup.py",
    },
    {
        "provider_key": "hermes",
        "label": "Hermes VPS",
        "family": "vps",
        "support_tier": "native_supported",
        "mechanism": "Go VPS connector (dvp_* 10-min hashed pairing -> bearer WSS lease) + Hermes harness",
        "auth_mode": "token",
        "capabilities": ["mcp_tools", "wss_push_wake", "heartbeat_lease", "immediate_revoke"],
        "limitations": "Requires host VPS running vps-connector daemon and outbound WSS reachability.",
        "health_check_method": "vps_devices.connection_id + last_seen_at within ONLINE lease window",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/vps_connector/, vps-connector/",
    },
    {
        "provider_key": "openclaw",
        "label": "OpenClaw VPS",
        "family": "vps",
        "support_tier": "native_supported",
        "mechanism": "Go VPS connector (mailbox harness) + `openclaw mcp add` Streamable HTTP (Bearer)",
        "auth_mode": "token",
        "capabilities": ["mcp_tools", "wss_push_wake", "heartbeat_lease", "immediate_revoke"],
        "limitations": "Requires OpenClaw Gateway loaded with remote MCP config and active VPS daemon.",
        "health_check_method": "vps_devices.connection_id + last_seen_at within ONLINE lease window",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/vps_connector/, api/demarly/features/agents/setup.py",
    },
    {
        "provider_key": "custom",
        "label": "Other VPS agents",
        "family": "vps",
        "support_tier": "supported_adapter",
        "mechanism": "Go VPS connector (mailbox harness), Streamable HTTP MCP (Bearer), or runs_http webhook",
        "auth_mode": "token",
        "capabilities": ["mcp_tools", "wss_push_wake", "runs_http_adapter"],
        "limitations": "Custom endpoint must implement documented Eldrion MCP or runs_http contract.",
        "health_check_method": "vps_devices online lease or link.last_seen_at + POST /api/agents/{id}/test",
        "can_execute_programmatically": True,
        "code_evidence": "api/demarly/features/vps_connector/, docs/build/ADAPTER-runs-http.md",
    },
)

PROVIDER_BY_KEY = {p["provider_key"]: p for p in PROVIDER_MATRIX}
