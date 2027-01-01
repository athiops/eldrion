# Eldrion External Agent Integrations — Technical Feasibility & Workforce Architecture

**Date:** 2027-01-02
**Base commit:** `a2e500b689dc10f3058505ce3e19d2b6ffc9f904` (`a2e500b`, `main`)
**Migration:** `db/migrations/2600_eldrion_phase7_external_agents.sql` (strictly additive & idempotent)
**Feature module:** `api/demarly/features/external_agents/` (auto-discovered, zero changes to `main.py`)
**UI:** `/agents` (`web/src/features/agents/external-workforce-panel.tsx`)
**Live vendor verification note:** All automated tests use local fixtures / DB state (`mocked/test`). **Zero live cloud vendor handshakes (OpenAI Dot, Claude Duet, Grok Bot, Muse) or external VPS connections are claimed verified without active user credentials and public HTTPS.**

---

## 1. Ten-Provider Technical Feasibility Matrix (Zero Invented APIs)

Grounded strictly in verified existing adapters (`api/demarly/features/dots/`, `agents/setup.py`, `agents/connect_service.py`, `agents/delivery.py`, `vps_connector/`, `bridge/`, and `docs/build/ADAPTER-*.md`).

| Family | Provider | Tier | Official / Implemented Mechanism | Auth | Capabilities | Limitations | Health Check |
|---|---|---|---|---|---|---|---|
| **Cloud** | **OpenAI Dot** (`openai_dot`) | `native_supported` | MCP Streamable HTTP + MCP Events (`events/list`, `events/subscribe`, `events/unsubscribe`) + Standard Webhooks signed callback (`dots/`) | OAuth | `mcp_tools`, `handoff_inbox`, `signed_wake_events` | Requires public HTTPS MCP URL & ChatGPT workspace permission; no event replay (`cursor: null`); live Dot verification required | OAuth grant active + `event_subscriptions` expiry + signed test handoff echo |
| **Cloud** | **Claude Duet** (`claude_duet`) | `user_guided_pull` | Remote Streamable HTTP MCP + OAuth custom connector on claude.ai | OAuth | `mcp_tools`, `handoff_inbox_pull` | Pull-only (`checks_when_asked`); no documented push/wake API implemented | OAuth grant status + `link.last_seen_at` + manual test handoff |
| **Cloud** | **Grok Bot** (`grok_bot`) | `supported_adapter` | Remote Streamable HTTP MCP + OAuth + optional user-configured 10-min routine wake | OAuth | `mcp_tools`, `handoff_inbox_pull`, `scheduled_check` | No native push webhook; relies on recurring Grok app check | OAuth grant + schedule recency (`delivery.grok_test`) |
| **Cloud** | **Muse** (`muse`) | `user_guided_pull` | User-guided custom remote Streamable HTTP MCP + OAuth (if client permits) | OAuth | `mcp_tools_if_supported`, `handoff_inbox_pull` | No verified public wake/event API or headless execution; treat as manual-only until live verified | OAuth grant + manual test handoff receipt |
| **Terminal** | **Claude Code** (`claude_code`) | `supported_adapter` | `claude mcp add --transport http` + `claude mcp login` / optional local `bridge` | OAuth | `mcp_tools`, `handoff_inbox`, `local_workspace_execution` | Requires local session running & authenticated | OAuth grant + `link.last_seen_at` + test handoff completion |
| **Terminal** | **Codex** (`codex`) | `supported_adapter` | `codex mcp add --url` + `codex mcp login` | OAuth | `mcp_tools`, `handoff_inbox`, `local_workspace_execution` | Requires active local Codex CLI login | OAuth grant + `link.last_seen_at` + test handoff completion |
| **Terminal** | **Hermes CLI** (`hermes_cli`) | `supported_adapter` | `hermes mcp add --url --auth oauth` + `hermes mcp login` | OAuth | `mcp_tools`, `handoff_inbox`, `interactive_session` | Interactive CLI required; keep `demarly_register` & handoff tools enabled | OAuth grant + `link.last_seen_at` + test handoff completion |
| **Server** | **Hermes VPS** (`hermes`) | `native_supported` | Go VPS connector (`dvp_*` 10-min hashed pairing -> bearer WSS lease) + Hermes harness | Token/WSS | `mcp_tools`, `wss_push_wake`, `heartbeat_lease`, `immediate_revoke` | Requires `vps-connector` daemon & outbound WSS | `vps_devices.connection_id` + `last_seen_at` within lease |
| **Server** | **OpenClaw VPS** (`openclaw`) | `native_supported` | Go VPS connector (`mailbox` harness) + `openclaw mcp add` (Bearer) | Token/WSS | `mcp_tools`, `wss_push_wake`, `heartbeat_lease`, `immediate_revoke` | Requires OpenClaw Gateway config & VPS daemon | `vps_devices.connection_id` + `last_seen_at` within lease |
| **Server** | **Other VPS agents** (`custom`) | `supported_adapter` | Go VPS connector (`mailbox`), Streamable HTTP MCP (Bearer), or `runs_http` webhook | Token/WSS | `mcp_tools`, `wss_push_wake`, `runs_http_adapter` | Must implement documented MCP or `runs_http` contract | `vps_devices` online lease or `POST /api/agents/{id}/test` |

---

## 2. Shared External Agent Foundation (Zero Duplication)

Reuses existing `agents`, `agent_links`, `link_tokens`, `oauth_grants`, `connect_attempts`, `vps_devices`, `handoffs`, `demarly.safety.wrap_untrusted`, `demarly.secrets`, and `activity_log`.

### Additive Schema (`2600_eldrion_phase7_external_agents.sql`)
- **`external_agent_policies`:** Per-`(tenant_id, agent_id)` governance overlay storing `provider_key`, `allowed_departments[]` (`executive-office`, `marketing`, `sales`, `market-intelligence`, `engineering`, `ai-research`, `finance`, `operations`, `personal`), `allowed_revenue_tasks[]` (`prospect_research`, `customer_intelligence`, `competitor_analysis`, `lead_research`, `proposal_draft`, `sales_analysis`), `permission_scopes[]` (enforced ≤ `agent_links.scopes`), `filesystem_restricted`, `terminal_restricted`, **`external_send_allowed` (DB CHECK `= false`)**, `revoked_at`, `last_health_state`, and `last_error`.
- **`external_agent_events`:** Append-only audit & replay-prevention table with `UNIQUE (tenant_id, event_id)`, `signature_verified`, `untrusted_payload_flagged`, and wrapped `summary`.

### Honest Connection States (Server-Side Derived)
`Connected` | `Pending` | `Disconnected` | `Unconfigured` | `Unsupported` | `Unhealthy`.
**An `agent_links` record alone NEVER reports `Connected`.** `Connected` requires either an active VPS WebSocket heartbeat within lease, a completed handshake (`attempt_phase = 'connected'`), or a recent active link heartbeat.

---

## 3. Security & Governance Enforcement

- **Tenant isolation:** Composite `(tenant_id, id)` foreign keys work identically in **Personal** and **Company** workspaces without cross-workspace visibility.
- **No autonomous external actions:** `FORBIDDEN_AUTONOMOUS_TASKS` (`external_send`, `send_email`, `send_outreach`, `sign_contract`, `commit_price`, `transfer_funds`, `production_deploy`) return `403 founder_approval_required`.
- **Untrusted input & prompt-injection defense:** All dispatched briefs and ingested results pass through `demarly.safety.wrap_untrusted()` and flag prompt-injection patterns (`untrusted_payload_flagged = true`).
- **Replay protection & HMAC:** `UNIQUE (tenant_id, event_id)` rejects replayed event IDs (`409 replay_detected`); `verify_hmac_signature()` uses constant-time `hmac.compare_digest`.
- **Immediate revocation:** `POST /api/external-agents/{id}/revoke` pauses the agent, revokes `agent_links`, revokes `link_tokens`, revokes active `oauth_grants`, records `revoked_at`, and blocks further task dispatches (`403 agent_revoked`).
- **Zero credential leakage:** Internal connection IDs, tokens, and encrypted secrets are never returned by any endpoint or UI component.

---

## 4. Verification Gates

| Gate | Command | Result | Exit |
|---|---|---|---:|
| API Lint | `uv run ruff check` (`api/`) | `All checks passed!` | `0` |
| Cross-Dept Regression (`0001-2600`) | `uv run pytest tests/external_agents/ tests/growth/ tests/email_intel/ tests/executives/ --tb=short` | **`26 passed in 84.29s`** | `0` |
| Web Typecheck / Lint | `npm run typecheck && npm run lint` (`web/`) | Passed | `0` |
| Web Vitest | `npm test` (`web/`) | **`54/54` files, `422/422` tests passed** (`15.54s`) | `0` |
| Hex Color Audit | `src/features/agents/external-workforce-panel.tsx` | `HEX_MATCHES=0` | `0` |
| Web Production Build | `NEXT_DIST_DIR=.next-verify npm run build` | **`27/27` routes** (`Next.js 16.4.6` Turbopack) | `0` |

**Database safety:** `demarly_preview` and running preview servers (`localhost:3100`, `127.0.0.1:8100`) remained completely untouched.
