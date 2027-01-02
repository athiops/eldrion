# Eldrion Command Center — Security Operations

## 1. Authentication & Session Controls
- **Mode:** Use `AUTH_MODE=password` for all non-loopback deployments. `AUTH_MODE=local` is strictly loopback-only; `AUTH_MODE=jwt` is intentionally unimplemented (`501`).
- **Passwords:** Scrypt hash (`OWNER_PASSWORD_HASH`, minimum 12 characters). `OWNER_PASSWORD` plaintext fallback is rejected on non-loopback URLs.
- **Cookies:** `__Host-demarly_session` (`Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, `12h` TTL). Raw tokens are never stored; only SHA-256 digests exist in `owner_sessions`.
- **CSRF & Rate Limits:** Exact `Origin` header validation on all non-safe methods; atomic login rate limits (`5`/min per client IP, `30`/min global); scrypt concurrency semaphore (`2`).

## 2. Tenant Isolation & Approval Boundaries
- Every query filters by verified `tenant_id` (Personal vs Eldrion HQ).
- `_apply_active_workspace()` verifies `workspace_memberships` and personal ownership in PostgreSQL on every request.
- Outbound emails (`email_intel`), pricing/proposals/outreach (`growth`), and release deployments (`product_eng`) require server-side founder approvals (`approvals` / `exec_decisions`).
- `trigger_vercel_deployment()` is an unmounted internal helper; live deploy triggers cannot be called over HTTP.

## 3. OAuth, Secrets & Network Security
- **Secrets at rest:** MultiFernet (`demarly.secrets`).
- **Key rotation:** Prepend a new Fernet key (`SECRETS_KEY="new_key,old_key"`). New writes encrypt with `new_key`; old values remain readable via `old_key`. Back up the active key set offline.
- **OAuth CSRF state:** 32-byte CSPRNG token stored encrypted, bound to `(tenant_id, provider, user_id)`, 600s TTL, consumed atomically via `DELETE FROM secrets ... RETURNING ciphertext`. Callback `code` and `state` arrive in JSON request body (never query strings).
- **SSRF & outbound HTTP:** `demarly.net.safe_client()` and `check_url()` enforce HTTPS-only, DNS pinning, and private/metadata IP rejection.
- **Provider error redaction:** API keys, client secrets, auth codes, and OAuth tokens are redacted from all stored/returned error strings (`[REDACTED]`).

## 4. Incident Response Checklist
1. **Suspected secret leak:** Rotate vendor key immediately, update `.env` or re-authenticate in `/email`, revoke old token at vendor, inspect `activity_log`.
2. **Revoke active sessions:** Clear rows in `owner_sessions` (forces immediate re-login).
3. **Revoke compromised external agent:** Call `POST /api/external-agents/{id}/revoke` (immediately invalidates `agent_links`, `link_tokens`, and `oauth_grants`).
4. **Rotate `SECRETS_KEY`:** Prepend new key, restart API, re-save secrets when convenient, then drop old key.

## 5. Security Headers
Enforced by `RequestContextMiddleware` (`api/demarly/main.py`) and `web/next.config.ts`: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` (API), HSTS on HTTPS, and strict CSP (`frame-ancestors 'none'; object-src 'none'`).
