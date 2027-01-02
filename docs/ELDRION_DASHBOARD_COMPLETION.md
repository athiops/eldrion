# Eldrion Dashboard Completion Matrix

**Date:** 2027-01-02  
**Base commit:** `8be33db` (`main`)  
**Verification basis:** Static TypeScript typecheck (`0`), ESLint (`0`), Vitest (`56/56` files, `425/425` tests, `0`), and Next.js 16.4.6 Turbopack production build (`29/29` routes, `0`).

> **Screenshot & Playwright honesty note:** Docker Desktop's Linux engine is currently stopped on this workstation (`127.0.0.1:5433` unreachable), so live backend-backed browser walkthroughs and Playwright E2E screenshots were **not** captured in this run. Zero mock/fabricated screenshots are included.

---

## Page-by-Page Completion Matrix

| Route | Nav Label | Primary Backend Endpoints | Key Capabilities Verified in Code | Status | Remaining Gaps / Blockers |
|---|---|---|---|---|---|
| `/command` | Command | `GET /api/workspaces/command/summary` | Separate Personal & HQ cards, company priorities/alerts/decisions/workforce/projects/deliverables/deadlines, owner-private Personal focus/deadlines, module links to `/hq`, `/growth`, `/engineering`, `/email`, `/desk`, `/agents`, `/connectors`, `/knowledge`, `/settings` | Implemented (UI + build + tests) | `/` still redirects to `/desk` pending founder preference; live visual check pending Docker start |
| `/personal` | Personal | `/api/workspaces/*`, `/api/work/*`, `/api/intelligence/*` | My Day focus & reminders, **Projects, Milestones & Task Dependencies**, Research Lab & Learning Center, Scoped Personal Intelligence, Governance policies, updated Platform Capabilities tab | Implemented (UI + build + tests) | External Calendar/OAuth sync not implemented |
| `/hq` | Eldrion HQ | `/api/workspaces/*`, `/api/work/*`, `/api/executives/*`, `/api/intelligence/*` | CEO Operational Picture (daily/weekly briefs), 9 Executive roles & revisions, Departments & OKRs, Decision Center, Workforce & Runs, Deliverables, **Autonomy Levels & Gate Simulator**, Audit Trail, **Projects/Milestones/Task Dependencies**, Governance | Implemented (UI + build + tests) | Live LLM execution blocked on unset `ROUTER_MODEL_*` |
| `/growth` | Growth | `/api/growth/*` (`54` routes) | Founder Brief (actual vs simulated strictly separated), Offers & Unit Economics (USD/INR), Prospect Intelligence (30 companies, 10-factor score, research workflow), Acquisition Dossiers, Sales Execution (proposals, quotations, 10-question daily briefing), Pipeline, Outreach, Retention, **Operations & Ledger tab** (revenue ledger summary/entry, markets, competitors, conversion metrics, append-only approval history) | Implemented (UI + build + tests) | Live outreach sending blocked on Email OAuth |
| `/engineering` | Engineering | `/api/engineering/*` (`16` routes) | **New in this checkpoint.** Integration status banner (GitHub/Vercel), Bootstrap 9 specialists, Product portfolio & lifecycle stage transitions, Artifacts (PRD/tech spec/ADR/etc.), Issues & tech debt CRUD, Releases with test/security/founder-approval gates & honest manual deploy confirmation; 403 gate with switch link when Personal workspace is active | Implemented (`engineering.test.tsx`, `2/2` passed) | Live GitHub/Vercel deploy transport not wired (creds unset) |
| `/email` | Email | `/api/email/*` (`16` routes) | **New in this checkpoint.** Personal vs Company identity badge, honest OAuth status banner, Inbox priority filters (`urgent` → `low_priority`), Thread inspector, quarantine/opportunity flags, Escalate to Growth (HQ only), Drafts create/edit/submit-approval/honest send gate, Follow-ups tracker, Accounts connect/disconnect, Specialists list | Implemented (`email.test.tsx`, `1/1` passed) | Live Gmail/Outlook OAuth flow & outbound HTTP transport not wired (creds unset) |
| `/desk` | Desk | `/api/desk/*`, `/api/handoffs/*`, `/api/orchestrator/*` | Threaded orchestration, `@mentions`, handoff tickets, Needs You panel, result reviews | Complete & verified | Live routing model optional (`ROUTER_MODEL_*` unset) |
| `/handoffs/[id]` | (under Desk) | `/api/handoffs/{id}/*` | Timeline, SSE streaming, stop/cancel, answer box, sent details | Complete & verified | — |
| `/agents`, `/agents/[id]`, `/agents/new` | Agents | `/api/agents/*`, `/api/external-agents/*`, `/api/ops-readiness`, `/api/routines/*`, `/api/managed-agents/*` | Agent map/list, detail sheet, connect wizard, routines, computer view, External Workforce panel (10-provider matrix), **Live Operations Readiness panel** (now wired to real persisted LLM verification state!) | Complete & verified | Live external-agent linking blocked on creds & HTTPS `PUBLIC_API_URL` |
| `/connectors` | Connectors | `/api/connectors/*`, `/api/approvals` | Browse, connected apps, access grants, approvals tab | Complete & verified | Uses offline `FakeProvider` while `COMPOSIO_API_KEY` is unset |
| `/knowledge` (+ subroutes) | Knowledge | `/api/knowledge/*` | Tree, graph (2D/3D), pages, edit/diff, proposals, browse, search, change log, uploads | Complete & verified | Semantic vector search inactive while `EMBEDDINGS_*` unset |
| `/settings` | Settings | `/api/me`, `/api/links`, `/api/activity`, `/api/orchestrator/settings` | Workspace details, Links & tokens, Activity (SSE), Orchestrator model config, **quick links to Live Ops Readiness, Email OAuth, Engineering Integrations, and Command** | Complete & verified | — |
| `/login`, `/oauth/authorize` | Auth | `/api/auth/*`, `/oauth/*` | Password sign-in, MCP OAuth consent screen | Complete & verified | `AUTH_MODE=jwt` intentionally unimplemented (`501`) |

---

## Navigation & Design System Verification
- **Sidebar (`web/src/lib/nav.ts`):** `Command`, `Personal`, `Eldrion HQ`, `Growth`, `Engineering`, `Email`, `Desk`, `Agents`, `Connectors`, `Knowledge`, plus footer `Settings`. Every primary module has a direct, active route.
- **Design rules:** Semantic tokens only (zero hex colors in new features), Base UI primitives (`Panel`, `Table`, `Tabs`, `Badge`, `Notice`, `EmptyState`, `SkeletonRows`, `StatusPill`), sentence case, word + icon statuses, keyboard-focusable form controls with `aria-label` attributes, no emoji, zero dead buttons.
- **Honesty enforcement:** Simulated vs actual revenue totals remain separated; `email_intel` never fabricates sent messages; `product_eng` never fabricates deployed releases; `ops_readiness` never hardcodes or fakes `live_llm_verified`.

---

## Outstanding UI / UX Follow-Ups (Post-Docker Startup)
1. Start Docker Desktop + Postgres (`eldrion-db`), start API (`8100`) & web (`3100`), and run a live Playwright visual/accessibility pass capturing desktop & mobile screenshots for `/command`, `/personal`, `/hq`, `/growth`, `/engineering`, `/email`, `/agents`, and `/settings`.
2. Decide whether `/` should keep redirecting to `/desk` or switch to `/command`.
