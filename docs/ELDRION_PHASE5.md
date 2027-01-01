# Eldrion Phase 5 — Autonomous Business Operations

**Branch:** `eldrion/evolution`
**Parent commit:** `318cf4046fbb4c41add7a58097ee44cb56bb5906`
**Status:** Partially accepted (all automated gates verified; **Phase 5A live external LLM provider connectivity gate is `BLOCKED`** pending credentials).

---

## 1. Architecture Overview

Phase 5 evolves Eldrion Command Center from a multi-workspace Executive Office into a structured operating environment reusing **zero** duplicate infrastructure:

| Subsystem | Reused Existing Foundation | Phase 5 Extension |
|---|---|---|
| **5A Real AI Provider** | `orchestrator.settings` (encrypted `demarly.secrets`), `demarly.net.safe_client()`, `demarly.safety.wrap_untrusted()` | `executives/llm_executor.py`: OpenAI-compatible, OpenRouter & Anthropic-compatible translation, HTTP `429` `Retry-After` handling, real cost accounting (`provider_usage` vs `unavailable`), structured secret-free observability logs, `POST /api/executives/provider-test`. |
| **5B AI Workforce Ops** | `agents`, `dept_agent_assignments`, `handoffs.service`, `work_tasks`, `activity_log` | Department agent revocation (`DELETE`), explicit task ownership (`owner_user_id`, `owner_executive_id`, `assigned_agent_id`), manual step-level handoff dispatch with scope ceilings & idempotency, failed-step retry (`retried_from_step_id`), step cancellation propagating to linked handoffs, live `handoffs.state` join, `GET /api/executives/audit`. |
| **5C CEO-Led Business Ops** | `exec_executives`, `dept_departments`, `dept_objectives`, `exec_reports`, `intel_service.assemble_context(include_shared=False)`, `demarly.jobs` | `executives/ceo_ops.py`: live company-wide operational picture (`GET /api/executives/ceo/picture`), grounded `daily_brief` / `weekly_brief` reports (`POST /api/executives/ceo/report`), recurring `executives.weekly_summary` job, CSO expanded to cover security/compliance/governance/risk (`policy_domain="security_policy"`). |
| **5D Proactive Intelligence** | `exec_operational_alerts` (deduplicated partial unique index), `demarly.jobs` | Upgraded `sweep_operational_alerts` detecting 11+ deterministic finding types: overdue tasks, blocked/overdue OKRs, department bottlenecks, project delays, priority-change alerts, unassigned work, dependency conflicts, failed/repeated failures, emerging risks, resource constraints, opportunities, pending approvals — every finding carries `evidence_refs`, `confidence`, `recommended_action`, `responsible_executive_id`, and `requires_founder_approval`. |
| **5E Graduated Autonomy** | `workspace_policies`, `exec_revisions`, `exec_decisions`, `activity_log` | Levels `0–4` across DB CHECKs and API, mandatory `security_policy` founder-approval lock alongside the 6 existing sensitive domains, sensitive-executive ceiling blocking Levels 2/3, `executives/autonomy.py` (`evaluate_autonomy_gate` / `enforce_autonomy_gate`) with immutable `activity_log` audit entries. |
| **5F Unified Command Center** | `workspaces/router.py`, `mode-views.tsx`, strict tenant separation | `GET /api/workspaces/command/summary` returns isolated `company_operations` and owner-private `personal_overview` previews; updated `CommandView` surfaces executive priorities, active projects, workforce load, pending founder decisions, operational alerts, recent deliverables, upcoming deadlines, and private personal focus/deadlines. |

---

## 2. Database Migration (`db/migrations/1800_eldrion_phase5.sql`)

Strictly additive and idempotent:
- **`workspace_policies`:** expands `autonomy_level` CHECK `0..4`, adds `security_policy` domain, includes `security_policy` in `workspace_policies_sensitive_domains_locked`.
- **`exec_revisions`:** adds `autonomy_level` (`0..4`, default `1`), adds `security_policy` to `policy_domain`.
- **`exec_decisions`:** adds `security_policy` to `category` and `exec_decisions_sensitive_requires_founder`.
- **`exec_reports`:** adds `daily_brief` and `weekly_brief` to `kind`.
- **`work_tasks`:** adds `owner_user_id`, `owner_executive_id`, `assigned_agent_id` with tenant-scoped composite FKs.
- **`exec_coordination_runs`:** adds `cost_usd`, `rate_limited_calls`.
- **`exec_coordination_steps`:** adds `retried_from_step_id`, `actual_cost_usd`, `cost_source` (`provider_usage` | `unavailable`), `http_status`, `rate_limited_count`.
- **`exec_operational_alerts`:** extends `alert_kind` CHECK and adds `finding_type`, `confidence`, `evidence_refs`, `recommended_action`, `responsible_executive_id`, `requires_founder_approval`.

---

## 3. New & Updated API Contracts

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/executives/provider-test` | Minimal real connectivity check against configured LLM endpoint (`status="unconfigured"` when unset) |
| `GET` | `/api/executives/autonomy/levels` | Returns canonical Levels 0–4 and mandatory founder-approval categories |
| `POST` | `/api/executives/autonomy/evaluate` | Server-side autonomy & policy lock evaluation |
| `GET` | `/api/executives/ceo/picture` | Live company-wide CEO operational picture (zero Personal leakage) |
| `POST` | `/api/executives/ceo/report` | Generates grounded `daily_brief`, `weekly_brief`, or `ceo_consolidation` |
| `GET` | `/api/executives/audit` | Tenant-scoped `activity_log` feed for `exec.*`, `dept.*`, `autonomy.*`, `workspace.policy.*` |
| `DELETE` | `/api/executives/departments/{dept_id}/agents/{agent_id}` | Revokes active department-to-agent assignment |
| `POST` | `/api/executives/coordination/steps/{step_id}/dispatch-handoff` | Manually dispatches step to assigned department agent with scope ceiling |
| `POST` | `/api/executives/coordination/steps/{step_id}/retry` | Creates recovery step linked via `retried_from_step_id` |
| `POST` | `/api/executives/coordination/steps/{step_id}/cancel` | Cancels step and propagates cancellation to linked Demarly handoff |
| `POST`/`PATCH` | `/api/work/tasks` | Supports `owner_user_id`, `owner_executive_id`, `assigned_agent_id` |
| `GET` | `/api/workspaces/command/summary` | Adds isolated `company_operations` and owner-private `personal_overview` |

---

## 4. Security Model & Autonomy Boundaries

- **Autonomy Levels:**
  - `Level 0` — Observe and report.
  - `Level 1` — Research, analyze, and recommend.
  - `Level 2` — Execute reversible internal tasks within delegated permissions.
  - `Level 3` — Coordinate multi-agent workflows within predefined limits.
  - `Level 4` — Sensitive / externally consequential — explicit founder approval required.
- **Mandatory founder-approval domains (DB CHECK + server-side lock):** `finance`, `legal`, `hiring`, `external_comms`, `publishing`, `destructive`, `security_policy`.
- **Sensitive-domain executive ceiling:** `exec_revisions` refuses Levels `2` or `3` for executives whose `policy_domain` is sensitive (`403 sensitive_autonomy_locked`).
- **Workspace isolation:** Personal and Eldrion HQ remain separate PostgreSQL `tenants` rows with composite FK isolation. `ceo/picture`, `ceo/report`, and `company_operations` query exclusively the company tenant with `include_shared=False`.
- **Untrusted model output:** Prompts wrap external/context data with `wrap_untrusted()`; responses are strictly parsed by Pydantic `ExecutiveLLMOutput` and never executed as commands.
- **Credentials & secrets:** Stored encrypted via existing `orchestrator.settings` (`demarly.secrets`); never exposed in status responses or logs.

---

## 5. Live LLM Provider Configuration (Gate: `BLOCKED`)

No live LLM credentials are configured in this environment (`ROUTER_MODEL_BASE_URL`, `ROUTER_MODEL`, `ROUTER_MODEL_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY` are all unset; no `.env` exists).

To unblock the live-provider gate, set either environment variables in `.env` or save encrypted workspace settings via Orchestrator settings:

```dotenv
ROUTER_MODEL_BASE_URL=https://openrouter.ai/api/v1   # or OpenAI/Anthropic-compatible endpoint
ROUTER_MODEL=openai/gpt-4o-mini                      # target model ID
ROUTER_MODEL_API_KEY=<your-scoped-key>
```

Then verify connectivity via `POST /api/executives/provider-test` (or **Test provider** in Eldrion HQ → Executive Office).

**Honest status:** Automated tests verified OpenAI-compatible, OpenRouter, Anthropic-compatible, HTTP `429` rate-limiting, cost accounting, timeout, and error paths using `httpx.MockTransport`. They do **not** prove live external provider connectivity.

---

## 6. Verification Results

*(Updated after full API regression suite completes)*

| Check | Result | Exit Code |
|---|---|---|
| `uv run ruff check` (`api/`) | `All checks passed!` | `0` |
| Targeted pytest (`tests/executives/`, `tests/workspaces/`) | **`29 passed in 81.43s`** | `0` |
| Full API regression (`uv run pytest --tb=short`) | **`1397 passed, 2 skipped in 765.29s (0:12:45)`** | `0` |
| `npm run typecheck` (`web/`) | Passed (`tsc --noEmit`) | `0` |
| `npm run lint` (`web/`) | Passed (`eslint`) | `0` |
| `npm test` (`web/`) | **`53/53` files, `421/421` tests passed in `15.42s`** | `0` |
| `npm run build` (`web/`) | **`26/26` routes** (`Next.js 16.4.6` Turbopack) | `0` |
| Raw hex color scan (`executives/`, `workspaces/`) | `0` matches | `0` |
| Live external LLM provider gate | **`BLOCKED`** (no credentials configured) | — |

---

## 7. Known Limitations

1. **Live external LLM connectivity:** Blocked pending provider credentials.
2. **Advanced UI linking depth:** Task/OKR linking to `linked_project_id`, `linked_milestone_id`, and `linked_task_id` is live on the backend API; full dropdown linking selectors can be layered in further UI polish.
3. **Pre-existing unstaged file:** `docs/guides/AGENT-SETUP.md` retains its original 1-line edit and remains excluded from commits.
