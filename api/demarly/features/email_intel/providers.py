"""Production-grade Gmail API and Microsoft Graph adapters for Eldrion Email Intelligence.

Reuses:
- `demarly.secrets` for Fernet-encrypted OAuth tokens, refresh tokens, and single-use CSRF state.
- `demarly.net.safe_client()` for SSRF-safe, HTTPS-only outbound HTTP requests.
- Existing `email_accounts`, `email_threads`, `email_messages`, `email_drafts`, `approvals` tables.

Safety guarantees:
- Never logs or returns access tokens, refresh tokens, or client secrets.
- Enforces single-use, tenant-scoped OAuth CSRF `state` with expiry on callback.
- Automatically refreshes expired tokens on expiry or HTTP 401 and persists rotated tokens.
- Sends outbound email ONLY when called from `service.send_draft()` after founder approval.
- Supports deterministic `httpx.MockTransport` testing via `set_transport_override()`.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import secrets as py_secrets
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import httpx

from demarly import db, secrets
from demarly.errors import BadRequest, Forbidden
from demarly.net import check_url, safe_client

_STATE_TTL_SECONDS = 600
_DEFAULT_TIMEOUT = 20.0
_MAX_RETRIES = 2

GMAIL_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GMAIL_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1"
GMAIL_SCOPES = ("https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.compose")

GRAPH_AUTH_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
GRAPH_TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
GRAPH_API_BASE = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPES = ("offline_access", "Mail.Read", "Mail.ReadWrite", "Mail.Send")

_TRANSPORT_OVERRIDE: httpx.AsyncBaseTransport | None = None


def set_transport_override(transport: httpx.AsyncBaseTransport | None) -> None:
    """Test helper: route outbound Gmail/Graph HTTP calls through a deterministic mock transport."""
    global _TRANSPORT_OVERRIDE
    _TRANSPORT_OVERRIDE = transport


class EmailTransportError(RuntimeError):
    def __init__(self, message: str, *, code: str = "email_transport_error", http_status: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status


def _redact(text: str, *values: str | None) -> str:
    out = str(text or "")
    for val in values:
        if val and len(val) >= 4:
            out = out.replace(val, "[REDACTED]")
    return out[:300]


def oauth_client_config(provider: str) -> dict[str, str] | None:
    if provider == "gmail":
        cid = os.environ.get("GMAIL_CLIENT_ID", "").strip()
        csec = os.environ.get("GMAIL_CLIENT_SECRET", "").strip()
        if not cid or not csec:
            return None
        return {"client_id": cid, "client_secret": csec}
    if provider == "outlook":
        cid = os.environ.get("MICROSOFT_CLIENT_ID", "").strip()
        csec = os.environ.get("MICROSOFT_CLIENT_SECRET", "").strip()
        if not cid or not csec:
            return None
        return {"client_id": cid, "client_secret": csec}
    return None


def missing_env_vars(provider: str) -> list[str]:
    if provider == "gmail":
        req = ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET")
    elif provider == "outlook":
        req = ("MICROSOFT_CLIENT_ID", "MICROSOFT_CLIENT_SECRET")
    else:
        return []
    return [k for k in req if not os.environ.get(k, "").strip()]


def _state_secret_key(state_hash: str) -> str:
    return f"email/oauth_state/{state_hash}"


def _hash_state(raw_state: str) -> str:
    return hashlib.sha256(raw_state.encode("utf-8")).hexdigest()[:32]


async def _http_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    form_data: dict[str, str] | None = None,
    params: dict[str, str] | None = None,
    secrets_to_redact: tuple[str | None, ...] = (),
) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            async with asyncio.timeout(_DEFAULT_TIMEOUT):
                if _TRANSPORT_OVERRIDE is not None:
                    async with httpx.AsyncClient(
                        transport=_TRANSPORT_OVERRIDE, timeout=_DEFAULT_TIMEOUT, headers=headers
                    ) as client:
                        resp = await client.request(method, url, json=json_body, data=form_data, params=params)
                else:
                    async with safe_client(timeout=_DEFAULT_TIMEOUT, headers=headers) as client:
                        resp = await client.request(method, url, json=json_body, data=form_data, params=params)
            if resp.status_code in (429, 502, 503, 504) and attempt < _MAX_RETRIES:
                retry_after = 0.05 if _TRANSPORT_OVERRIDE is not None else min(0.5 * (2**attempt), 4.0)
                await asyncio.sleep(retry_after)
                continue
            return resp
        except (TimeoutError, httpx.TimeoutException) as exc:
            last_exc = exc
            if attempt < _MAX_RETRIES:
                await asyncio.sleep(0.05 if _TRANSPORT_OVERRIDE is not None else 0.3)
                continue
            raise EmailTransportError(
                _redact(f"Email provider request timed out: {exc}", *secrets_to_redact),
                code="email_timeout",
            ) from exc
        except httpx.HTTPError as exc:
            last_exc = exc
            raise EmailTransportError(
                _redact(f"Email provider network error: {exc}", *secrets_to_redact),
                code="email_network_error",
            ) from exc
    raise EmailTransportError(
        _redact(f"Email provider request failed: {last_exc}", *secrets_to_redact),
        code="email_transport_error",
    )


async def build_authorization_url(
    tenant_id: UUID,
    user_id: UUID,
    *,
    provider: str,
    redirect_uri: str,
    address_hint: str = "",
) -> dict[str, Any]:
    """Create a provider OAuth consent URL with single-use encrypted CSRF state."""
    cfg = oauth_client_config(provider)
    if cfg is None:
        missing = missing_env_vars(provider)
        raise BadRequest(f"{provider} OAuth not configured (missing: {', '.join(missing)}).")
    safe_redirect = str(check_url(redirect_uri))
    raw_state = py_secrets.token_urlsafe(32)
    expires_at = (datetime.now(UTC) + timedelta(seconds=_STATE_TTL_SECONDS)).isoformat()
    payload = {
        "provider": provider,
        "tenant_id": str(tenant_id),
        "user_id": str(user_id),
        "redirect_uri": safe_redirect,
        "address_hint": address_hint.strip().lower(),
        "state": raw_state,
        "expires_at": expires_at,
    }
    await secrets.put_secret(tenant_id, _state_secret_key(_hash_state(raw_state)), json.dumps(payload))
    if provider == "gmail":
        query = urlencode(
            {
                "client_id": cfg["client_id"],
                "redirect_uri": safe_redirect,
                "response_type": "code",
                "scope": " ".join(GMAIL_SCOPES),
                "access_type": "offline",
                "prompt": "consent",
                "state": raw_state,
            }
        )
        auth_url = f"{GMAIL_AUTH_URL}?{query}"
    else:
        query = urlencode(
            {
                "client_id": cfg["client_id"],
                "redirect_uri": safe_redirect,
                "response_type": "code",
                "scope": " ".join(GRAPH_SCOPES),
                "state": raw_state,
            }
        )
        auth_url = f"{GRAPH_AUTH_URL}?{query}"
    return {"provider": provider, "authorization_url": auth_url, "expires_at": expires_at}


async def consume_oauth_state(
    tenant_id: UUID,
    provider: str,
    raw_state: str,
    *,
    user_id: UUID | None = None,
) -> dict[str, Any]:
    """Atomically validate and consume single-use CSRF state bound to tenant, user, and provider.

    Uses PostgreSQL `DELETE ... RETURNING` so concurrent callbacks presenting the same state
    cannot both consume it (zero TOCTOU race).
    """
    key = _state_secret_key(_hash_state(raw_state))
    ciphertext = await db.fetchval(
        "DELETE FROM secrets WHERE tenant_id = $1 AND name = $2 RETURNING ciphertext",
        tenant_id,
        key,
    )
    if ciphertext is None:
        raise Forbidden("Invalid or expired OAuth state.", code="invalid_oauth_state")
    stored = secrets.decrypt(ciphertext)
    try:
        data = json.loads(stored)
    except ValueError as exc:
        raise Forbidden("Corrupt OAuth state.", code="invalid_oauth_state") from exc
    if not hmac.compare_digest(str(data.get("state") or ""), raw_state):
        raise Forbidden("OAuth state mismatch.", code="invalid_oauth_state")
    if data.get("tenant_id") != str(tenant_id) or data.get("provider") != provider:
        raise Forbidden("OAuth state tenant/provider mismatch.", code="invalid_oauth_state")
    if user_id is not None and data.get("user_id") != str(user_id):
        raise Forbidden("OAuth state user mismatch.", code="invalid_oauth_state")
    try:
        exp = datetime.fromisoformat(str(data["expires_at"]))
    except (KeyError, ValueError) as exc:
        raise Forbidden("OAuth state missing expiry.", code="invalid_oauth_state") from exc
    if datetime.now(UTC) > exp:
        raise Forbidden("OAuth state has expired.", code="invalid_oauth_state")
    return data


async def exchange_code_for_tokens(
    provider: str,
    *,
    code: str,
    redirect_uri: str,
) -> dict[str, Any]:
    """Exchange authorization code for OAuth access/refresh tokens."""
    cfg = oauth_client_config(provider)
    if cfg is None:
        raise BadRequest(f"{provider} OAuth credentials are not configured.")
    token_url = GMAIL_TOKEN_URL if provider == "gmail" else GRAPH_TOKEN_URL
    resp = await _http_request(
        "POST",
        token_url,
        form_data={
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        },
        secrets_to_redact=(cfg["client_secret"], code),
    )
    if resp.status_code >= 400:
        raise EmailTransportError(
            _redact(f"OAuth token exchange failed (HTTP {resp.status_code}).", cfg["client_secret"]),
            code="oauth_exchange_failed",
            http_status=resp.status_code,
        )
    body = resp.json()
    access_token = str(body.get("access_token") or "")
    if not access_token:
        raise EmailTransportError("OAuth response missing access_token.", code="oauth_invalid_response")
    expires_in = int(body.get("expires_in") or 3600)
    return {
        "access_token": access_token,
        "refresh_token": str(body.get("refresh_token") or ""),
        "expires_at": (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat(),
        "scope": str(body.get("scope") or ""),
    }


async def load_token_bundle(tenant_id: UUID, secret_key: str) -> dict[str, Any] | None:
    if not secret_key:
        return None
    raw = await secrets.get_secret(tenant_id, secret_key)
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and parsed.get("access_token"):
            return parsed
    except ValueError:
        pass
    # Legacy plain access token stored directly.
    return {"access_token": raw, "refresh_token": "", "expires_at": None}


async def refresh_access_token(
    tenant_id: UUID,
    secret_key: str,
    provider: str,
    bundle: dict[str, Any],
) -> str:
    """Refresh OAuth access token using encrypted refresh_token and persist rotation."""
    refresh_token = str(bundle.get("refresh_token") or "")
    cfg = oauth_client_config(provider)
    if not refresh_token or cfg is None:
        raise EmailTransportError(
            f"{provider} access token expired and cannot be refreshed.",
            code="oauth_refresh_unavailable",
        )
    token_url = GMAIL_TOKEN_URL if provider == "gmail" else GRAPH_TOKEN_URL
    resp = await _http_request(
        "POST",
        token_url,
        form_data={
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        secrets_to_redact=(cfg["client_secret"], refresh_token),
    )
    if resp.status_code >= 400:
        raise EmailTransportError(
            _redact(f"OAuth token refresh failed (HTTP {resp.status_code}).", cfg["client_secret"], refresh_token),
            code="oauth_refresh_failed",
            http_status=resp.status_code,
        )
    body = resp.json()
    new_access = str(body.get("access_token") or "")
    if not new_access:
        raise EmailTransportError("OAuth refresh response missing access_token.", code="oauth_invalid_response")
    expires_in = int(body.get("expires_in") or 3600)
    updated = {
        "access_token": new_access,
        "refresh_token": str(body.get("refresh_token") or refresh_token),
        "expires_at": (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat(),
        "scope": str(body.get("scope") or bundle.get("scope") or ""),
    }
    await secrets.put_secret(tenant_id, secret_key, json.dumps(updated))
    return new_access


def _is_expired(bundle: dict[str, Any]) -> bool:
    raw = bundle.get("expires_at")
    if not raw:
        return False
    try:
        return datetime.now(UTC) >= (datetime.fromisoformat(str(raw)) - timedelta(seconds=30))
    except ValueError:
        return False


async def _ensure_access_token(tenant_id: UUID, secret_key: str, provider: str) -> tuple[str, dict[str, Any]]:
    bundle = await load_token_bundle(tenant_id, secret_key)
    if bundle is None:
        raise EmailTransportError(f"No stored OAuth credentials for {provider} account.", code="oauth_missing")
    if _is_expired(bundle) and bundle.get("refresh_token"):
        token = await refresh_access_token(tenant_id, secret_key, provider, bundle)
        bundle = {**bundle, "access_token": token}
        return token, bundle
    return str(bundle["access_token"]), bundle


def _build_raw_rfc2822(sender: str, recipient: str, subject: str, body_text: str) -> str:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body_text)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")


async def _authed_request(
    tenant_id: UUID,
    secret_key: str,
    provider: str,
    method: str,
    url: str,
    *,
    json_body: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
) -> httpx.Response:
    token, bundle = await _ensure_access_token(tenant_id, secret_key, provider)
    resp = await _http_request(
        method,
        url,
        headers={"Authorization": f"Bearer {token}"},
        json_body=json_body,
        params=params,
        secrets_to_redact=(token, bundle.get("refresh_token")),
    )
    if resp.status_code == 401 and bundle.get("refresh_token"):
        new_token = await refresh_access_token(tenant_id, secret_key, provider, bundle)
        resp = await _http_request(
            method,
            url,
            headers={"Authorization": f"Bearer {new_token}"},
            json_body=json_body,
            params=params,
            secrets_to_redact=(new_token, bundle.get("refresh_token")),
        )
    return resp


async def fetch_messages(
    tenant_id: UUID,
    secret_key: str,
    provider: str,
    *,
    max_results: int = 20,
) -> list[dict[str, Any]]:
    """Fetch normalized inbound messages from Gmail API or Microsoft Graph."""
    if provider == "gmail":
        listing = await _authed_request(
            tenant_id,
            secret_key,
            provider,
            "GET",
            f"{GMAIL_API_BASE}/users/me/messages",
            params={"maxResults": str(min(max_results, 50))},
        )
        if listing.status_code >= 400:
            raise EmailTransportError(
                f"Gmail list messages failed (HTTP {listing.status_code}).",
                code="gmail_sync_failed",
                http_status=listing.status_code,
            )
        refs = listing.json().get("messages") or []
        results: list[dict[str, Any]] = []
        for ref in refs[:max_results]:
            mid = ref.get("id")
            if not mid:
                continue
            detail = await _authed_request(
                tenant_id,
                secret_key,
                provider,
                "GET",
                f"{GMAIL_API_BASE}/users/me/messages/{mid}",
                params={"format": "full"},
            )
            if detail.status_code >= 400:
                continue
            payload = detail.json()
            hdrs = {
                str(h.get("name", "")).lower(): str(h.get("value", ""))
                for h in (payload.get("payload") or {}).get("headers") or []
                if isinstance(h, dict)
            }
            results.append(
                {
                    "provider_thread_id": str(payload.get("threadId") or mid),
                    "provider_message_id": str(payload.get("id") or mid),
                    "sender": hdrs.get("from", "unknown@sender.invalid"),
                    "recipients": [r.strip() for r in hdrs.get("to", "").split(",") if r.strip()],
                    "subject": hdrs.get("subject", "(No subject)"),
                    "body_text": str(payload.get("snippet") or ""),
                }
            )
        return results

    if provider == "outlook":
        resp = await _authed_request(
            tenant_id,
            secret_key,
            provider,
            "GET",
            f"{GRAPH_API_BASE}/me/messages",
            params={"$top": str(min(max_results, 50))},
        )
        if resp.status_code >= 400:
            raise EmailTransportError(
                f"Microsoft Graph list messages failed (HTTP {resp.status_code}).",
                code="outlook_sync_failed",
                http_status=resp.status_code,
            )
        items = resp.json().get("value") or []
        results = []
        for item in items[:max_results]:
            sender_addr = ((item.get("from") or {}).get("emailAddress") or {}).get("address") or "unknown"
            recips = [
                str((r.get("emailAddress") or {}).get("address"))
                for r in (item.get("toRecipients") or [])
                if isinstance(r, dict) and (r.get("emailAddress") or {}).get("address")
            ]
            results.append(
                {
                    "provider_thread_id": str(item.get("conversationId") or item.get("id") or ""),
                    "provider_message_id": str(item.get("id") or ""),
                    "sender": sender_addr,
                    "recipients": recips,
                    "subject": str(item.get("subject") or "(No subject)"),
                    "body_text": str((item.get("body") or {}).get("content") or item.get("bodyPreview") or ""),
                }
            )
        return results

    raise EmailTransportError(f"Unsupported email provider: {provider}")


async def create_remote_draft(
    tenant_id: UUID,
    secret_key: str,
    provider: str,
    *,
    sender: str,
    recipient: str,
    subject: str,
    body_text: str,
) -> dict[str, Any]:
    """Create a provider-side draft without sending externally."""
    if provider == "gmail":
        raw = _build_raw_rfc2822(sender, recipient, subject, body_text)
        resp = await _authed_request(
            tenant_id,
            secret_key,
            provider,
            "POST",
            f"{GMAIL_API_BASE}/users/me/drafts",
            json_body={"message": {"raw": raw}},
        )
    elif provider == "outlook":
        resp = await _authed_request(
            tenant_id,
            secret_key,
            provider,
            "POST",
            f"{GRAPH_API_BASE}/me/messages",
            json_body={
                "subject": subject,
                "body": {"contentType": "Text", "content": body_text},
                "toRecipients": [{"emailAddress": {"address": recipient}}],
            },
        )
    else:
        raise EmailTransportError(f"Unsupported email provider: {provider}")
    if resp.status_code >= 400:
        raise EmailTransportError(
            f"{provider} draft creation failed (HTTP {resp.status_code}).",
            code="email_draft_failed",
            http_status=resp.status_code,
        )
    return {"provider_draft_id": str(resp.json().get("id") or "")}


async def send_remote_message(
    tenant_id: UUID,
    secret_key: str,
    provider: str,
    *,
    sender: str,
    recipient: str,
    subject: str,
    body_text: str,
    idempotency_key: str = "",
) -> dict[str, Any]:
    """Send an approved message through Gmail API or Microsoft Graph."""
    if provider == "gmail":
        raw = _build_raw_rfc2822(sender, recipient, subject, body_text)
        resp = await _authed_request(
            tenant_id,
            secret_key,
            provider,
            "POST",
            f"{GMAIL_API_BASE}/users/me/messages/send",
            json_body={"raw": raw},
        )
        if resp.status_code >= 400:
            raise EmailTransportError(
                f"Gmail send failed (HTTP {resp.status_code}).",
                code="gmail_send_failed",
                http_status=resp.status_code,
            )
        return {"provider_message_id": str(resp.json().get("id") or ""), "transport": "gmail_api"}

    if provider == "outlook":
        resp = await _authed_request(
            tenant_id,
            secret_key,
            provider,
            "POST",
            f"{GRAPH_API_BASE}/me/sendMail",
            json_body={
                "message": {
                    "subject": subject,
                    "body": {"contentType": "Text", "content": body_text},
                    "toRecipients": [{"emailAddress": {"address": recipient}}],
                },
                "saveToSentItems": True,
            },
        )
        if resp.status_code >= 400:
            raise EmailTransportError(
                f"Microsoft Graph send failed (HTTP {resp.status_code}).",
                code="outlook_send_failed",
                http_status=resp.status_code,
            )
        fallback_id = f"graph_{idempotency_key[:12]}" if idempotency_key else "graph_sent"
        msg_id = resp.headers.get("request-id") or fallback_id
        return {"provider_message_id": msg_id, "transport": "microsoft_graph"}

    raise EmailTransportError(f"Unsupported email provider: {provider}")
