"""Who is making this request.

`current_principal` is the FastAPI dependency for owner routes. Which backend answers is
chosen by `AUTH_MODE`:

* `local` (this build): one owner user and one tenant are created at first start. Only direct
  loopback requests can act as that owner without credentials.
* `password`: the same owner signs in with a configured password to obtain a browser session.
* `jwt` (later, Supabase Auth): verify the bearer token, map `sub` to a user and tenant. The slot
  is `JwtAuthBackend.authenticate`; nothing else in the codebase needs to change.

The tenant always comes from here (or from a verified link token on the MCP path), never from
request arguments.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import ip_address
from typing import Protocol
from uuid import UUID

from fastapi import Request

from demarly import db
from demarly.config import Settings, get_settings
from demarly.errors import ApiError, Forbidden, Unauthorized
from demarly.password_auth import get_password_auth


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    tenant_id: UUID
    email: str
    home_tenant_id: UUID | None = None

    @property
    def primary_tenant_id(self) -> UUID:
        return self.home_tenant_id or self.tenant_id


class AuthBackend(Protocol):
    async def authenticate(self, request: Request) -> Principal: ...


_OWNER_SQL = """
    SELECT u.id AS user_id, t.id AS tenant_id, u.email
    FROM users u JOIN tenants t ON t.owner_user_id = u.id
    WHERE lower(u.email) = lower($1)
    ORDER BY t.created_at
    LIMIT 1
"""


async def ensure_local_owner(settings: Settings | None = None) -> Principal:
    """Return the local owner, creating the user and the tenant on first use. Safe to race."""
    settings = settings or get_settings()
    email = settings.local_owner_email
    row = await db.fetchrow(_OWNER_SQL, email)
    if row is None:
        async with db.transaction():
            await db.advisory_xact_lock("demarly.local_owner")
            row = await db.fetchrow(_OWNER_SQL, email)
            if row is None:
                user_id = await db.fetchval(
                    """
                    INSERT INTO users (email, name) VALUES ($1, $2)
                    ON CONFLICT (lower(email)) DO UPDATE SET email = EXCLUDED.email
                    RETURNING id
                    """,
                    email,
                    settings.local_owner_name,
                )
                tenant_id = await db.fetchval(
                    "INSERT INTO tenants (name, slug, owner_user_id) VALUES ($1, NULL, $2) RETURNING id",
                    settings.local_tenant_name,
                    user_id,
                )
                row = {"user_id": user_id, "tenant_id": tenant_id, "email": email}
    return Principal(user_id=row["user_id"], tenant_id=row["tenant_id"], email=row["email"])


_OWNER_HOST = re.compile(r"(?:localhost|127\.0\.0\.1)(?::[0-9]+)?", re.IGNORECASE | re.ASCII)
_PROXY_HEADERS = {"forwarded", "via", "x-real-ip", "cdn-loop", "cf-connecting-ip", "cf-ray", "cf-visitor"}


def _is_loopback(host: str) -> bool:
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


class LocalAuthBackend:
    """Only direct loopback requests can act as the single local owner."""

    async def authenticate(self, request: Request) -> Principal:
        client = request.client
        hosts = request.headers.getlist("host")
        # Uvicorn can update the ASGI client from forwarded headers. Check marker presence too,
        # even when a proxy reports a loopback address or sends an empty header value.
        if (
            client is None
            or not _is_loopback(client.host)
            or len(hosts) != 1
            or not _OWNER_HOST.fullmatch(hosts[0])
            or any(header in _PROXY_HEADERS or header.startswith("x-forwarded-") for header in request.headers)
        ):
            raise Forbidden(
                "Local owner access requires a direct connection to localhost or 127.0.0.1.",
                code="local_owner_only",
            )
        origins = request.headers.getlist("origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            (origins and (len(origins) != 1 or origins[0] not in request.app.state.settings.web_origin_list))
            or (not origins and "sec-fetch-site" in request.headers)
        ):
            raise Forbidden("This request must come from the local Demarly web app.", code="owner_origin_required")
        return await ensure_local_owner()


class PasswordAuthBackend:
    async def authenticate(self, request: Request) -> Principal:
        return await get_password_auth(request).authenticate(request)


class JwtAuthBackend:
    """Placeholder for hosted auth. Implement `authenticate` to verify a bearer JWT (joserfc is
    installed), then look up or provision the user's tenant and return a `Principal`."""

    async def authenticate(self, request: Request) -> Principal:
        if not request.headers.get("authorization", "").lower().startswith("bearer "):
            raise Unauthorized("Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
        raise ApiError("AUTH_MODE=jwt is not implemented in the local build.", status_code=501)


_BACKENDS: dict[str, AuthBackend] = {
    "local": LocalAuthBackend(),
    "password": PasswordAuthBackend(),
    "jwt": JwtAuthBackend(),
}


def get_auth_backend() -> AuthBackend:
    return _BACKENDS[get_settings().auth_mode]


async def _apply_active_workspace(request: Request, principal: Principal) -> Principal:
    """Resolve the user's selected workspace (Personal or Eldrion HQ) if explicitly activated.

    Strictly validates membership and personal-workspace ownership against PostgreSQL on every
    request. Forged or unauthorized cookies fall back safely to the verified primary tenant.
    MCP endpoints bypass `current_principal` and stay pinned to their link's tenant_id.
    """
    from demarly.password_auth import SESSION_COOKIE

    candidate: UUID | None = None
    raw_session = request.cookies.get(SESSION_COOKIE)
    if raw_session and re.fullmatch(r"[A-Za-z0-9_-]{43}", raw_session):
        import hashlib

        token_hash = hashlib.sha256(raw_session.encode("ascii")).digest()
        stored = await db.fetchval(
            "SELECT active_tenant_id FROM owner_sessions WHERE tenant_id = $1 AND token_hash = $2",
            principal.tenant_id,
            token_hash,
        )
        if stored is not None:
            candidate = stored
    if candidate is None:
        raw_ws = request.cookies.get("eldrion_workspace")
        if raw_ws:
            try:
                candidate = UUID(raw_ws)
            except ValueError:
                return principal
    if candidate is None or candidate == principal.tenant_id:
        return principal
    allowed = await db.fetchval(
        """
        SELECT t.id
        FROM workspace_memberships m
        JOIN tenants t ON t.id = m.tenant_id
        WHERE m.tenant_id = $1
          AND m.user_id = $2
          AND m.status = 'active'
          AND (t.kind <> 'personal' OR t.owner_user_id = $2)
        """,
        candidate,
        principal.user_id,
    )
    if allowed is None:
        return principal
    return Principal(
        user_id=principal.user_id,
        tenant_id=allowed,
        email=principal.email,
        home_tenant_id=principal.tenant_id,
    )


async def current_principal(request: Request) -> Principal:
    """FastAPI dependency: `principal: Principal = Depends(current_principal)`."""
    settings = request.app.state.settings
    backend = _BACKENDS[settings.auth_mode] if settings.auth_mode != "local" else get_auth_backend()
    principal = await backend.authenticate(request)
    principal = await _apply_active_workspace(request, principal)
    request.state.principal = principal
    return principal
