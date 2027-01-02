"""Production-grade GitHub and Vercel REST API adapters for Eldrion Product Engineering.

Reuses:
- `demarly.net.safe_client()` for SSRF-safe, HTTPS-only outbound HTTP requests.
- `demarly.secrets` for optional workspace-scoped encrypted tokens (env fallback supported).

Safety guarantees:
- Never logs or returns `GITHUB_TOKEN`, `VERCEL_TOKEN`, or Authorization headers.
- Read-only repository/branch/PR/release and deployment inspection by default.
- Deployment trigger is called ONLY by `service.deploy_release()` after test, security,
  and explicit founder `exec_decisions` approval gates succeed.
- Supports deterministic `httpx.MockTransport` testing via `set_transport_override()`.
"""

from __future__ import annotations

import asyncio
import os
import re
from typing import Any
from uuid import UUID

import httpx

from demarly import secrets
from demarly.errors import BadRequest
from demarly.net import safe_client

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


def _validate_segment(value: str, label: str) -> str:
    cleaned = value.strip()
    if not _SAFE_SEGMENT_RE.fullmatch(cleaned) or ".." in cleaned:
        raise BadRequest(f"Invalid {label} identifier.")
    return cleaned

GITHUB_API_BASE = "https://api.github.com"
VERCEL_API_BASE = "https://api.vercel.com"
_DEFAULT_TIMEOUT = 20.0
_MAX_RETRIES = 2

_TRANSPORT_OVERRIDE: httpx.AsyncBaseTransport | None = None


def set_transport_override(transport: httpx.AsyncBaseTransport | None) -> None:
    """Test helper: route outbound GitHub/Vercel calls through a deterministic mock transport."""
    global _TRANSPORT_OVERRIDE
    _TRANSPORT_OVERRIDE = transport


class EngineeringTransportError(RuntimeError):
    def __init__(self, message: str, *, code: str = "engineering_transport_error", http_status: int | None = None):
        super().__init__(message)
        self.code = code
        self.http_status = http_status


def _redact(text: str, secret: str | None) -> str:
    out = str(text or "")
    if secret and len(secret) >= 4:
        out = out.replace(secret, "[REDACTED]")
    return out[:300]


async def _resolve_token(tenant_id: UUID | None, secret_key: str, env_var: str) -> str | None:
    if tenant_id is not None:
        stored = await secrets.get_secret(tenant_id, secret_key)
        if stored and stored.strip():
            return stored.strip()
    raw = os.environ.get(env_var, "").strip()
    return raw or None


async def _request(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    json_body: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
    secret_to_redact: str | None = None,
) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            async with asyncio.timeout(_DEFAULT_TIMEOUT):
                if _TRANSPORT_OVERRIDE is not None:
                    async with httpx.AsyncClient(
                        transport=_TRANSPORT_OVERRIDE, timeout=_DEFAULT_TIMEOUT, headers=headers
                    ) as client:
                        resp = await client.request(method, url, json=json_body, params=params)
                else:
                    async with safe_client(timeout=_DEFAULT_TIMEOUT, headers=headers) as client:
                        resp = await client.request(method, url, json=json_body, params=params)
            if resp.status_code in (429, 502, 503, 504) and attempt < _MAX_RETRIES:
                await asyncio.sleep(0.05 if _TRANSPORT_OVERRIDE is not None else min(0.5 * (2**attempt), 4.0))
                continue
            return resp
        except (TimeoutError, httpx.TimeoutException) as exc:
            last_exc = exc
            if attempt < _MAX_RETRIES:
                await asyncio.sleep(0.05 if _TRANSPORT_OVERRIDE is not None else 0.3)
                continue
            raise EngineeringTransportError(
                _redact(f"Engineering API timed out: {exc}", secret_to_redact),
                code="engineering_timeout",
            ) from exc
        except httpx.HTTPError as exc:
            last_exc = exc
            raise EngineeringTransportError(
                _redact(f"Engineering API network error: {exc}", secret_to_redact),
                code="engineering_network_error",
            ) from exc
    raise EngineeringTransportError(
        _redact(f"Engineering API request failed: {last_exc}", secret_to_redact),
        code="engineering_transport_error",
    )


async def github_repo_overview(
    tenant_id: UUID | None,
    owner: str,
    repo: str,
) -> dict[str, Any]:
    """Fetch read-only repository status, branches, open pull requests, and latest releases."""
    owner = _validate_segment(owner, "repository owner")
    repo = _validate_segment(repo, "repository name")
    token = await _resolve_token(tenant_id, "engineering/github_token", "GITHUB_TOKEN")
    if not token and _TRANSPORT_OVERRIDE is None:
        return {
            "status": "blocked_unconfigured",
            "missing": ["GITHUB_TOKEN"],
            "message": "Configure GITHUB_TOKEN (or workspace secret engineering/github_token) for live repo status.",
        }
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    base = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
    repo_resp = await _request("GET", base, headers=headers, secret_to_redact=token)
    if repo_resp.status_code >= 400:
        raise EngineeringTransportError(
            _redact(f"GitHub repo lookup failed (HTTP {repo_resp.status_code}).", token),
            code="github_api_error",
            http_status=repo_resp.status_code,
        )
    repo_data = repo_resp.json()
    br_resp = await _request(
        "GET", f"{base}/branches", headers=headers, params={"per_page": "10"}, secret_to_redact=token
    )
    pr_resp = await _request(
        "GET", f"{base}/pulls", headers=headers, params={"state": "open", "per_page": "10"}, secret_to_redact=token
    )
    rel_resp = await _request(
        "GET", f"{base}/releases", headers=headers, params={"per_page": "5"}, secret_to_redact=token
    )
    return {
        "status": "ok",
        "repository": {
            "full_name": repo_data.get("full_name"),
            "default_branch": repo_data.get("default_branch"),
            "private": bool(repo_data.get("private")),
            "open_issues_count": repo_data.get("open_issues_count"),
            "pushed_at": repo_data.get("pushed_at"),
        },
        "branches": [
            b.get("name")
            for b in (br_resp.json() if br_resp.status_code == 200 else [])
            if isinstance(b, dict)
        ],
        "open_pull_requests": [
            {"number": p.get("number"), "title": p.get("title"), "state": p.get("state")}
            for p in (pr_resp.json() if pr_resp.status_code == 200 else [])
            if isinstance(p, dict)
        ],
        "releases": [
            {"tag_name": r.get("tag_name"), "name": r.get("name"), "published_at": r.get("published_at")}
            for r in (rel_resp.json() if rel_resp.status_code == 200 else [])
            if isinstance(r, dict)
        ],
    }


async def vercel_project_deployments(
    tenant_id: UUID | None,
    project_id: str,
    *,
    limit: int = 10,
) -> dict[str, Any]:
    """Fetch read-only Vercel project details and deployment history."""
    project_id = _validate_segment(project_id, "Vercel project ID")
    token = await _resolve_token(tenant_id, "engineering/vercel_token", "VERCEL_TOKEN")
    if not token and _TRANSPORT_OVERRIDE is None:
        return {
            "status": "blocked_unconfigured",
            "missing": ["VERCEL_TOKEN"],
            "message": "Configure VERCEL_TOKEN (or workspace secret engineering/vercel_token) for live deployments.",
        }
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    proj_resp = await _request(
        "GET", f"{VERCEL_API_BASE}/v9/projects/{project_id}", headers=headers, secret_to_redact=token
    )
    if proj_resp.status_code >= 400:
        raise EngineeringTransportError(
            _redact(f"Vercel project lookup failed (HTTP {proj_resp.status_code}).", token),
            code="vercel_api_error",
            http_status=proj_resp.status_code,
        )
    dep_resp = await _request(
        "GET",
        f"{VERCEL_API_BASE}/v6/deployments",
        headers=headers,
        params={"projectId": project_id, "limit": str(min(limit, 20))},
        secret_to_redact=token,
    )
    deps = (dep_resp.json().get("deployments") or []) if dep_resp.status_code == 200 else []
    pdata = proj_resp.json()
    return {
        "status": "ok",
        "project": {
            "id": pdata.get("id"),
            "name": pdata.get("name"),
            "framework": pdata.get("framework"),
        },
        "deployments": [
            {
                "uid": d.get("uid"),
                "url": d.get("url"),
                "state": d.get("state") or d.get("readyState"),
                "created": d.get("created"),
            }
            for d in deps
            if isinstance(d, dict)
        ],
    }


async def trigger_vercel_deployment(
    tenant_id: UUID | None,
    *,
    project_name: str,
    git_ref: str,
    target: str = "production",
) -> dict[str, Any]:
    """Trigger an approved Vercel deployment (internal helper; not exposed as an HTTP route).

    Call ONLY after test, security, and founder `exec_decisions` approval gates succeed.
    """
    project_name = _validate_segment(project_name, "Vercel project name")
    cleaned_ref = git_ref.strip()
    if not cleaned_ref or len(cleaned_ref) > 120 or cleaned_ref.startswith("-"):
        raise BadRequest("Invalid git_ref for deployment.")
    if target not in ("preview", "production"):
        raise BadRequest("Deployment target must be 'preview' or 'production'.")
    token = await _resolve_token(tenant_id, "engineering/vercel_token", "VERCEL_TOKEN")
    if not token and _TRANSPORT_OVERRIDE is None:
        raise EngineeringTransportError(
            "VERCEL_TOKEN is not configured.",
            code="blocked_unconfigured",
        )
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = await _request(
        "POST",
        f"{VERCEL_API_BASE}/v13/deployments",
        headers=headers,
        json_body={"name": project_name, "target": target, "gitSource": {"ref": git_ref}},
        secret_to_redact=token,
    )
    if resp.status_code >= 400:
        raise EngineeringTransportError(
            _redact(f"Vercel deployment trigger failed (HTTP {resp.status_code}).", token),
            code="vercel_deploy_failed",
            http_status=resp.status_code,
        )
    body = resp.json()
    return {
        "deployment_id": str(body.get("id") or body.get("uid") or ""),
        "url": str(body.get("url") or ""),
        "state": str(body.get("readyState") or body.get("state") or "QUEUED"),
        "transport": "vercel_api",
    }
