# Eldrion — Official ChatGPT MCP Integration Setup (MCP-Only Exposure)

This guide configures **ChatGPT** as an official, OAuth 2.1–authenticated MCP client of Eldrion **without publicly exposing the Eldrion web cockpit or `/api/*` endpoints**.

---

## 1. Security Model & Non-Negotiables

1. **MCP-only public ingress:** Only the Streamable HTTP MCP endpoint, OAuth 2.1 discovery metadata, and public OAuth 2.1 protocol endpoints are routed externally. `/api/*`, `/login`, `/command`, `/personal`, `/hq`, `/growth`, `/engineering`, `/email`, `/desk`, `/agents`, `/connectors`, `/knowledge`, `/settings`, `/docs`, `/redoc`, and `/openapi.json` **must return `404` externally**.
2. **Private owner consent:** `GET /oauth/authorize` redirects the founder's browser to `http://localhost:3100/oauth/authorize?request=oar_...`, so OAuth consent approval occurs strictly on the founder's private loopback session (`AUTH_MODE=password`).
3. **Least-privilege default scopes:** The official ChatGPT link holds only:
   - `kb:read` — `kb_search`, `kb_read`, `kb_list`, `kb_grep`, `intel_search`
   - `connectors:read` — `connectors_search`, `connectors_result`, `connectors_request`, `connectors_execute` (with `write_policy: "require_approval"` so writes always queue in the Founder Decision Center / `approvals`)
   - `handoffs:work` — `handoff_inbox`, `handoff_read`, `handoff_accept`, `handoff_progress`, `handoff_ask`, `handoff_finish`, `handoff_fail`
   - `kb:write` and `handoffs:delegate` remain **excluded** unless explicitly granted on the consent page or link settings.
4. **Protocol security already enforced in code:**
   - OAuth 2.1 Authorization Code + mandatory `S256` PKCE (`api/demarly/mcp/oauth/`).
   - Single-use 90s auth codes, 1h access tokens, rotating 30d refresh tokens (reuse revokes the entire grant).
   - Audience/resource binding (`dmoa_...` tokens work only on their own link).
   - Exact `Host` header validation (`421 invalid_host`) and `MCP_ORIGINS` validation (`403 invalid_origin`) in `api/demarly/mcp/server.py`.
   - Zero raw tokens or tool arguments stored in `activity_log`.
5. **Sensitive link handling:** Never share or screenshot `/mcp/l/<link_public_id>` URLs in public logs or tickets. Treat any exposed link ID as sensitive and revoke + regenerate it immediately.

---

## 2. Link Rotation Performed (Stage A / ChatGPT Hardening)

- **Exposed `eldrion_staging` link revoked:** ID `20ca34b8-608a-4d40-aaff-4cd6f8d96f41` (`kind=chatgpt`, `label=OpenAI Dot`, previously `pending` with `0` tokens and `0` grants) was revoked via `demarly.core.links.revoke_link()`, with audit row `link.revoked` (`reason: screenshot_identifier_rotation`).
- **Fresh official link created in `eldrion_staging`:** `ChatGPT (Official MCP)` (`kind=chatgpt`, `auth_mode=oauth`, `write_policy=require_approval`, `scopes=[connectors:read, handoffs:work, kb:read]`, distinct `public_id` **not printed** in chat or logs). View it privately at `http://localhost:3100/agents` after signing in.
- **Note on `demarly_preview` (protected, untouched):** Contains 1 `pending` `custom` (`Hermes CLI`) link (`8e59c2a1-82cf-4bef-ac06-30b8741e6307`, `0` tokens, `0` grants). Revoke it manually if that identifier was also visible in a screenshot.

---

## 3. Prerequisites Required From Founder (Currently Blocked Externally)

1. **Install `cloudflared`** (not currently installed on this workstation) or configure Caddy on an edge host.
2. **Choose a public HTTPS hostname** dedicated strictly to the MCP gateway (e.g., `https://mcp.your-domain.com`) — ChatGPT refuses plain HTTP and loopback URLs.
3. **Configure path-restricted ingress** using either:
   - [deploy/mcp-gateway/cloudflared-ingress.example.yml](../deploy/mcp-gateway/cloudflared-ingress.example.yml) (recommended for Windows local staging), or
   - [deploy/mcp-gateway/Caddyfile](../deploy/mcp-gateway/Caddyfile).
   Both **fail closed** with `404` for everything outside the MCP/OAuth allowlist.

---

## 4. Environment Configuration for Live ChatGPT Connection

Update `.env.staging` (never commit it):

```dotenv
AUTH_MODE=password
PUBLIC_API_URL=https://mcp.your-domain.com
PUBLIC_WEB_URL=http://localhost:3100
WEB_ORIGINS=http://localhost:3100,http://127.0.0.1:3100
MCP_ORIGINS=https://chatgpt.com
ALLOW_LOCAL_AGENT_URLS=false
EXPOSE_API_DOCS=false
```

> **Note:** Until your real HTTPS tunnel hostname is active, keep `PUBLIC_API_URL=http://localhost:8100` in `.env.staging` so local staging `Host` validation keeps passing (`MCP_ORIGINS=https://chatgpt.com` is already set).

Restart the staging API after updating `PUBLIC_API_URL`, then run the MCP-only tunnel (forwarding `Host: mcp.your-domain.com` to `http://127.0.0.1:8100`).

---

## 5. Edge Verification Before Connecting ChatGPT

Replace `mcp.your-domain.com` with your live hostname and `<new-link>` with the private ID from `http://localhost:3100/agents`:

1. **Confirm private endpoints are blocked (`404`):**
   - `GET https://mcp.your-domain.com/` → **`404`**
   - `GET https://mcp.your-domain.com/api/me` → **`404`**
   - `GET https://mcp.your-domain.com/api/auth/login` → **`404`**
   - `GET https://mcp.your-domain.com/login` → **`404`**
   - `GET https://mcp.your-domain.com/docs` → **`404`**
2. **Confirm MCP & OAuth discovery respond:**
   - `POST https://mcp.your-domain.com/mcp/l/<new-link>` (no token) → **`401`** with `WWW-Authenticate: Bearer realm="demarly", resource_metadata="https://mcp.your-domain.com/.well-known/oauth-protected-resource/mcp/l/<new-link>"`
   - `GET https://mcp.your-domain.com/.well-known/oauth-authorization-server` → **`200`** (`code_challenge_methods_supported: ["S256"]`)
   - `POST https://mcp.your-domain.com/mcp/l/<new-link>` with `Origin: https://evil.example` → **`403 invalid_origin`**
3. **Confirm old revoked link is dead:**
   - Presenting any credential on the revoked link returns **`401`**.

---

## 6. Connect ChatGPT

1. Sign in privately at **`http://localhost:3100`**.
2. Open **Agents** → **ChatGPT (Official MCP)** → copy its `https://mcp.your-domain.com/mcp/l/<new-link>` URL.
3. In ChatGPT custom MCP / connector settings, paste that URL and select **OAuth** (leave bearer token empty; ChatGPT discovers `/.well-known/...` and registers via `/oauth/register` or CIMD).
4. When your browser opens `http://localhost:3100/oauth/authorize?request=oar_...`, verify the client name, redirect host, and exact scopes (`kb:read`, `connectors:read`, `handoffs:work`), then click **Allow**.
5. Ask ChatGPT to call `demarly_whoami` first to verify the connection, workspace, scopes, and tool list.

## 7. Revocation & Emergency Kill Switch

- **Revoke ChatGPT's grant immediately:** `http://localhost:3100/agents` → **ChatGPT (Official MCP)** → revoke grant (or `DELETE /api/oauth/grants/{grant_id}`), or revoke the entire link.
- **Stop external reachability immediately:** Stop the `cloudflared` tunnel process — local private staging stays intact on `127.0.0.1`.
