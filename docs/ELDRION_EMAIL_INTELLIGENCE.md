# Eldrion — Unified Personal & Company Email Intelligence

**Feature package:** `api/demarly/features/email_intel/`
**Migration:** `db/migrations/2100_eldrion_email_intel.sql`
**Reused infrastructure:** `demarly.secrets` (Fernet-encrypted OAuth credentials), `connectors.approvals` (CAS human send gates), `intelligence.service.assemble_context(include_shared=False)`, `demarly.safety.wrap_untrusted()`, `growth_pipeline_items` (Workflow B), `activity_log`.

## 1. Strict Personal & Company Isolation

- Both `personal` and `company` workspaces support multiple connected accounts (`gmail`, `outlook`, `local_test`).
- Every table (`email_accounts`, `email_threads`, `email_messages`, `email_drafts`, `email_followups`) enforces tenant-scoped composite `(tenant_id, id)` foreign keys — Personal and Company mailboxes can **never** cross-link.
- Raw OAuth tokens are stored exclusively via `demarly.secrets.put_secret()`; only `has_credentials` boolean is ever exposed by the API.
- Reply drafting reads context strictly from `tenant_id` (`include_shared=False`) and explicitly displays `sending_account` before founder approval.

## 2. Specialist Roles (5)

1. Email Monitoring Agent
2. Email Intelligence Agent
3. Email Response & Formatting Agent
4. Email Follow-up Agent
5. Email Organisation Agent

## 3. Security, Phishing & Prompt-Injection Defense

- Deterministic classifier assigns priority (`urgent`, `important`, `requires_reply`, `follow_up`, `informational`, `low_priority`) and category (`client_enquiry`, `finance`, `legal`, `education`, `suspicious`, `newsletter`, etc.).
- Incoming content is wrapped with `wrap_untrusted(tag="untrusted_email")`; prompt-injection and phishing signatures flag messages, quarantine threads, and block escalation to the sales pipeline.
- Every outbound send requires an approved row in the existing `approvals` table (`403 founder_approval_required`).
- Unique `(tenant_id, account_id, idempotency_key)` prevents duplicate sends.

## 4. API Endpoints (`/api/email/*`)

- `GET /oauth-status` — honest Gmail/Outlook OAuth status (`blocked_unconfigured` when credentials unset)
- `GET/POST /accounts`, `DELETE /accounts/{id}`
- `POST /messages/ingest`
- `GET /threads`, `GET /threads/{id}`, `POST /threads/{id}/escalate-enquiry` (Workflow B)
- `GET/POST /drafts`, `PATCH /drafts/{id}`, `POST /drafts/{id}/submit-approval`, `POST /drafts/{id}/send`
- `GET/POST /followups`, `PATCH /followups/{id}`

## 5. Honest Limitations & Blocked Live Integrations

- Live Gmail & Microsoft Outlook OAuth sync/sending require `GMAIL_CLIENT_ID` / `MICROSOFT_CLIENT_ID` / `COMPOSIO_API_KEY` (currently **UNSET / `BLOCKED`**).
- When a Gmail/Outlook draft is approved without live OAuth credentials, `POST /api/email/drafts/{id}/send` honestly reports `sent: false, provider_status: "blocked_unconfigured"`.
