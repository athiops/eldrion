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

## 6. Tracked Upstream Dependency Risks

| Package | Version | Advisory | Scope | Upstream Fix | Status |
|---|---|---|---|---|---|
| `pillow` | `13.0.0` | `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9` (`CWE-190`, `MODERATE`, CVSS 4.0) | Production, transitive (`demarly` → `markitdown 0.1.9` → `pdfplumber 0.11.11` / `python-pptx 1.0.2` → `pillow 13.0.0`) | **None yet** (`fix_versions: []`; `13.0.0` is latest on PyPI, all versions `<=13.0.0` affected) | Open / unpatched — **not fixed** |
| `ws` (Cloudflare kit) | Override `8.23.4` (upstream pin `8.23.1`) | `GHSA-rx28-c24h-x234`, `GHSA-w7p6-25gg-jppr`, `GHSA-8862-65x6-997w`, `GHSA-25qv-j4h4-x525` (`HIGH`) | Dev/deploy CLI only (`wrangler 4.176.0` → `miniflare 5.20261216.0` → `ws 8.23.1`; not bundled into `worker.ts`) | `wrangler 4.177.0` / `miniflare 5.20261217.1` still hard-pin `ws 8.23.1` | Mitigated via `overrides.ws = "8.23.4"` in `deploy/cloudflare/package.json` |

### Pillow `CVE-2026-137940` Risk Record
- **Impact:** Integer overflow in `PIL.ImageMath` (`DIV_I` / `MOD_I`, `src/_imagingmath.c`) when dividing or taking modulo of `INT32_MIN` by `-1` on a signed 32-bit mode-`I` image (e.g. crafted TIFF), raising `SIGFPE`.
- **Why not downgraded / removed:** All Pillow versions `0` through `13.0.0` are affected; removing `markitdown[pdf,pptx]` extras would break supported knowledge document ingestion in `api/demarly/features/knowledge/jobs.py`.
- **Current reachability:** `api/demarly/features/knowledge/jobs.py` uses `MarkItDown`'s `PdfConverter` and `PptxConverter` with `keep_data_uris=False` and `max_expanded_bytes` zip-bomb checks. Static inspection found zero imports or calls to `PIL.ImageMath` across `api/demarly`, `markitdown`, `pdfplumber`, `python-pptx`, `magika`, and `onnxruntime` (`pdfplumber` uses `PIL.Image`/`ImageDraw`; `python-pptx` uses `PIL.Image`/`ImageFont`). This reduces immediate exploitability but does **not** constitute a fix.
- **Upstream monitoring:** Watch PyPI (`pillow > 13.0.0`), GitHub Advisory `GHSA-rr9w-vmjp-9cg9`, and `uvx pip-audit` output for a published fix version (e.g. `13.0.1` / `13.1.0` / `14.0.0`). Reassess and update `api/uv.lock` once a patched release is published.
- **Post-patch regression test plan:**
  1. Confirm `uv lock --check` and `uvx pip-audit` report zero vulnerabilities for `pillow`.
  2. Run `api/tests/knowledge/` ingestion tests covering PDF, PPTX, DOCX, and XLSX conversion (including zip-bomb and `keep_data_uris=False` checks).
  3. Run a targeted Python regression test verifying `PIL.ImageMath` handles `(INT32_MIN, -1)` divide/modulo without crashing the process (raises a handled Python exception instead of `SIGFPE`, or matches upstream's documented fix behavior).
  4. Re-run `uv run ruff check` and full `uv run pytest`.

### Cloudflare `ws` Override Removal Criteria
- Remove `"overrides": { "ws": "8.23.4" }` from `deploy/cloudflare/package.json` once an upgraded `wrangler` v4 release depends on a `miniflare` version pinning `ws >= 8.23.4`, then re-run `npm audit` and `npm run deploy:check`.
