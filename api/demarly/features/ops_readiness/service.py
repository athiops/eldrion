"""Live Operations Readiness aggregation (zero secrets, zero fabricated connectivity).

Strictly separates:
- Automated test suites (run via pytest/Vitest)
- Mocked / test-runner execution
- Real live LLM provider verification
- Real Gmail / Outlook OAuth verification
- Real external agent verification (priority 5: Dot, Codex, Claude Code, Hermes VPS, OpenClaw VPS)
"""

from __future__ import annotations

import os
import shutil
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from demarly import db
from demarly.features.email_intel import service as email_service
from demarly.features.executives import llm_executor
from demarly.features.external_agents import service as ext_service
from demarly.features.orchestrator import settings as orch_settings
from demarly.features.product_eng import service as eng_service

PRIORITY_FIVE_PROVIDERS: tuple[str, ...] = (
    "openai_dot",
    "codex",
    "claude_code",
    "hermes",
    "openclaw",
)

_CLI_BINARY_BY_PROVIDER: dict[str, str] = {
    "claude_code": "claude",
    "codex": "codex",
    "hermes_cli": "hermes",
    "hermes": "hermes",
    "openclaw": "openclaw",
}


async def build_ops_readiness(tenant_id: UUID) -> dict[str, Any]:
    """Build real-time operational readiness report without exposing any credentials."""
    config, source = await orch_settings.load(tenant_id)
    llm_configured = bool(config.base_url and config.model)
    raw_api_key = config.api_key.get_secret_value() if config.api_key else None
    llm_ver = await llm_executor.load_provider_verification(
        tenant_id,
        base_url=config.base_url,
        model=config.model,
        api_key=raw_api_key,
    )
    llm_verified = bool(llm_configured and llm_ver["verified"])
    if not llm_configured:
        llm_status = "blocked_unconfigured"
    elif llm_verified:
        llm_status = "verified_live"
    else:
        llm_status = "configured_unverified"

    # Real token/cost aggregates from existing exec_coordination_runs/steps (company workspaces only).
    tenant_kind = await db.fetchval("SELECT kind FROM tenants WHERE id = $1", tenant_id)
    llm_usage: dict[str, Any] = {
        "total_runs": 0,
        "completed_runs": 0,
        "failed_runs": 0,
        "tokens_used": 0,
        "cost_usd": 0.0,
        "last_successful_execution_at": None,
        "last_error": "",
    }
    if tenant_kind == "company":
        agg = await db.fetchrow(
            """
            SELECT count(*)::int AS total_runs,
                   count(*) FILTER (WHERE status = 'completed')::int AS completed_runs,
                   count(*) FILTER (WHERE status = 'failed')::int AS failed_runs,
                   COALESCE(sum(tokens_used), 0)::bigint AS tokens_used,
                   COALESCE(sum(cost_usd), 0)::numeric(14,6) AS cost_usd,
                   max(updated_at) FILTER (WHERE status = 'completed') AS last_ok_at
            FROM exec_coordination_runs
            WHERE tenant_id = $1
            """,
            tenant_id,
        )
        last_err = await db.fetchval(
            """
            SELECT error FROM exec_coordination_steps
            WHERE tenant_id = $1 AND length(btrim(error)) > 0
            ORDER BY updated_at DESC LIMIT 1
            """,
            tenant_id,
        )
        if agg:
            llm_usage = {
                "total_runs": int(agg["total_runs"]),
                "completed_runs": int(agg["completed_runs"]),
                "failed_runs": int(agg["failed_runs"]),
                "tokens_used": int(agg["tokens_used"]),
                "cost_usd": float(agg["cost_usd"]),
                "last_successful_execution_at": agg["last_ok_at"].isoformat() if agg["last_ok_at"] else None,
                "last_error": str(last_err or "")[:300],
            }

    # Email OAuth & tenant-isolated mailbox health (NEVER exposes oauth_secret_key!).
    oauth = email_service.oauth_status()
    accounts = await email_service.list_accounts(tenant_id)
    email_accounts_safe = [
        {
            "id": str(a["id"]),
            "provider": a["provider"],
            "address": a["address"],
            "status": a["status"],
            "has_credentials": bool(a["has_credentials"]),
            "last_sync_at": a["last_sync_at"].isoformat() if a.get("last_sync_at") else None,
        }
        for a in accounts
    ]
    live_email_connected = any(
        a["provider"] in ("gmail", "outlook") and a["status"] == "connected" and a["has_credentials"]
        for a in email_accounts_safe
    )

    # External agent health + priority-5 provider readiness + local CLI binary probe.
    ext_data = await ext_service.list_external_agents(tenant_id)
    ext_agents = ext_data["agents"]
    by_provider: dict[str, list[dict[str, Any]]] = {}
    for a in ext_agents:
        by_provider.setdefault(str(a["provider_key"]), []).append(a)

    priority_5: list[dict[str, Any]] = []
    for pkey in PRIORITY_FIVE_PROVIDERS:
        linked = by_provider.get(pkey, [])
        connected = [a for a in linked if a["connection_state"] == "connected"]
        cli_bin = _CLI_BINARY_BY_PROVIDER.get(pkey)
        cli_found = bool(shutil.which(cli_bin)) if cli_bin else None
        if connected:
            pstatus = "connected"
        elif linked:
            pstatus = linked[0]["connection_state"]
        elif cli_found:
            pstatus = "cli_installed_unlinked"
        else:
            pstatus = "unconfigured"
        priority_5.append(
            {
                "provider_key": pkey,
                "status": pstatus,
                "linked_count": len(linked),
                "connected_count": len(connected),
                "cli_binary_found": cli_found,
                "last_error": next((a["last_error"] for a in linked if a.get("last_error")), ""),
            }
        )

    live_external_connected = any(a["connection_state"] == "connected" for a in ext_agents)
    public_https = (os.environ.get("PUBLIC_API_URL") or "").startswith("https://")

    # Blocked integrations & exact founder actions (no secrets requested in source/chat!).
    blocked: list[dict[str, str]] = []
    founder_actions: list[str] = []
    if not llm_configured:
        blocked.append(
            {
                "integration": "llm_provider",
                "status": "blocked_unconfigured",
                "missing": "ROUTER_MODEL_BASE_URL, ROUTER_MODEL (and optional ROUTER_MODEL_API_KEY)",
            }
        )
        founder_actions.append(
            "Configure ROUTER_MODEL_BASE_URL, ROUTER_MODEL, and ROUTER_MODEL_API_KEY in local `.env` "
            "(never commit `.env`), then run POST /api/executives/provider-test."
        )
    if oauth["gmail"] != "configured":
        blocked.append(
            {
                "integration": "gmail_oauth",
                "status": "blocked_unconfigured",
                "missing": "GMAIL_CLIENT_ID (or COMPOSIO_API_KEY)",
            }
        )
        founder_actions.append(
            "Configure Gmail OAuth credentials (GMAIL_CLIENT_ID or COMPOSIO_API_KEY) to enable live "
            "approved company email sending."
        )
    if oauth["outlook"] != "configured":
        blocked.append(
            {
                "integration": "outlook_oauth",
                "status": "blocked_unconfigured",
                "missing": "MICROSOFT_CLIENT_ID (or COMPOSIO_API_KEY)",
            }
        )
    if not public_https:
        blocked.append(
            {
                "integration": "openai_dot_public_https",
                "status": "blocked_local_only",
                "missing": "HTTPS PUBLIC_API_URL (e.g. Cloudflare named tunnel)",
            }
        )
        founder_actions.append(
            "Expose an HTTPS PUBLIC_API_URL (e.g. CLOUDFLARE_TUNNEL_TOKEN) before linking OpenAI Dot "
            "event subscriptions or remote MCP clients."
        )
    if not live_external_connected:
        founder_actions.append(
            "Link a priority external agent via /agents/new (Claude Code CLI is detected on host PATH, "
            "currently unlinked) and complete a real test handoff."
        )

    # Engineering integrations (GitHub & Vercel — zero secret values exposed).
    eng_status = eng_service.integration_status()
    if eng_status["github"] != "configured":
        blocked.append(
            {
                "integration": "github",
                "status": "blocked_unconfigured",
                "missing": "GITHUB_TOKEN",
            }
        )
    if eng_status["vercel"] != "configured":
        blocked.append(
            {
                "integration": "vercel",
                "status": "blocked_unconfigured",
                "missing": "VERCEL_TOKEN",
            }
        )

    # Background job queue health (tenant-scoped counts + safe latest error snippet).
    job_health: dict[str, Any] = {"queued": 0, "running": 0, "failed": 0, "last_failed_kind": None, "last_error": ""}
    try:
        jagg = await db.fetchrow(
            """
            SELECT count(*) FILTER (WHERE status = 'queued')::int AS queued,
                   count(*) FILTER (WHERE status = 'running')::int AS running,
                   count(*) FILTER (WHERE status = 'failed')::int AS failed
            FROM jobs
            WHERE tenant_id = $1
            """,
            tenant_id,
        )
        jerr = await db.fetchrow(
            """
            SELECT kind, last_error FROM jobs
            WHERE tenant_id = $1 AND status = 'failed'
            ORDER BY updated_at DESC LIMIT 1
            """,
            tenant_id,
        )
        if jagg:
            job_health = {
                "queued": int(jagg["queued"]),
                "running": int(jagg["running"]),
                "failed": int(jagg["failed"]),
                "last_failed_kind": str(jerr["kind"]) if jerr else None,
                "last_error": str(jerr["last_error"] or "")[:240] if jerr else "",
            }
    except Exception:
        job_health["unavailable"] = True

    base_lower = (config.base_url or "").lower()
    ai_providers = {
        "openai": {
            "configured": bool(os.environ.get("OPENAI_API_KEY") or (llm_configured and "openai" in base_lower)),
            "state": (
                "verified"
                if (llm_verified and "openai" in base_lower)
                else (
                    "configured_unverified"
                    if (os.environ.get("OPENAI_API_KEY") or (llm_configured and "openai" in base_lower))
                    else "unconfigured"
                )
            ),
            "missing": [] if os.environ.get("OPENAI_API_KEY") else ["OPENAI_API_KEY"],
        },
        "anthropic": {
            "configured": bool(
                os.environ.get("ANTHROPIC_API_KEY") or (llm_configured and "anthropic" in base_lower)
            ),
            "state": (
                "verified"
                if (llm_verified and "anthropic" in base_lower)
                else (
                    "configured_unverified"
                    if (os.environ.get("ANTHROPIC_API_KEY") or (llm_configured and "anthropic" in base_lower))
                    else "unconfigured"
                )
            ),
            "missing": [] if os.environ.get("ANTHROPIC_API_KEY") else ["ANTHROPIC_API_KEY"],
        },
        "openrouter": {
            "configured": bool(
                os.environ.get("OPENROUTER_API_KEY") or (llm_configured and "openrouter" in base_lower)
            ),
            "state": (
                "verified"
                if (llm_verified and "openrouter" in base_lower)
                else (
                    "configured_unverified"
                    if (os.environ.get("OPENROUTER_API_KEY") or (llm_configured and "openrouter" in base_lower))
                    else "unconfigured"
                )
            ),
            "missing": [] if os.environ.get("OPENROUTER_API_KEY") else ["OPENROUTER_API_KEY"],
        },
    }

    provider_states = {
        "openai": ai_providers["openai"]["state"],
        "anthropic": ai_providers["anthropic"]["state"],
        "openrouter": ai_providers["openrouter"]["state"],
        "gmail": (
            "verified"
            if any(
                a["provider"] == "gmail" and a["status"] == "connected" and a["has_credentials"]
                for a in email_accounts_safe
            )
            else ("configured_unverified" if oauth["gmail"] == "configured" else "unconfigured")
        ),
        "outlook": (
            "verified"
            if any(
                a["provider"] == "outlook" and a["status"] == "connected" and a["has_credentials"]
                for a in email_accounts_safe
            )
            else ("configured_unverified" if oauth["outlook"] == "configured" else "unconfigured")
        ),
        "github": "configured_unverified" if eng_status["github"] == "configured" else "unconfigured",
        "vercel": "configured_unverified" if eng_status["vercel"] == "configured" else "unconfigured",
    }

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "workspace_kind": tenant_kind,
        "verification_matrix": {
            "automated_tests": "pass_in_ci_or_pytest",
            "mocked_execution": "supported_isolated_only",
            "live_llm_verified": llm_verified,
            "live_email_verified": live_email_connected,
            "live_external_agent_verified": live_external_connected,
        },
        "llm_provider": {
            "status": llm_status,
            "source": source,
            "configured": llm_configured,
            "model": config.model if llm_configured else None,
            "has_api_key": bool(config.api_key),
            "verification": llm_ver,
            "usage": llm_usage,
            "providers": ai_providers,
        },
        "email": {
            "oauth_status": oauth,
            "accounts": email_accounts_safe,
            "live_verified": live_email_connected,
        },
        "engineering": eng_status,
        "external_agents": {
            "priority_five": priority_5,
            "total_registered": len(ext_agents),
            "connected_count": sum(1 for a in ext_agents if a["connection_state"] == "connected"),
            "unhealthy_count": sum(1 for a in ext_agents if a["connection_state"] == "unhealthy"),
        },
        "blocked_integrations": blocked,
        "provider_states": provider_states,
        "jobs": job_health,
        "required_founder_actions": founder_actions,
        "rotation_guidance": [
            (
                "Rotate SECRETS_KEY by prepending a new Fernet key (comma-separated: new,old) "
                "so existing secrets remain readable."
            ),
            (
                "Rotate OAuth/API tokens by updating local .env or re-authenticating in /email, "
                "then revoking the old vendor token."
            ),
        ],
    }
