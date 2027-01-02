# Eldrion Command Center — Stage A Private Staging Acceptance Report

**Date:** 2027-01-02  
**Base commit:** `b28cd8db1cabd14d86534142b3b701f0c9408e4c` (`main` == `origin/main`)  
**Verdict:** **`PRIVATE STAGING RELEASE VERIFIED`** *(Production deployment remains a separate milestone while AI credentials, HTTPS public callbacks, and external integrations remain unconfigured.)*

---

## 1. Environment & Ports (Loopback Only)

| Component | Endpoint / Identifier | Status |
|---|---|---|
| **Staging PostgreSQL** | `127.0.0.1:5434` (`eldrion-staging-db`, `pgvector/pgvector:pg17`, volume `eldrion_staging_pgdata`, DB `eldrion_staging`) | Healthy; **36 migrations**, **105 tables** |
| **Staging API** | `http://localhost:8100` (`127.0.0.1:8100`, `AUTH_MODE=password`, `DEMARLY_NO_ENV_FILE=1`, `ALLOW_LOCAL_AGENT_URLS=false`, `EXPOSE_API_DOCS=false`) | Running; `/api/live` `200`, `/api/ready` `200` |
| **Staging Web** | `http://localhost:3100` (`127.0.0.1:3100`, Next.js `16.5.3` production build in `.next-staging`) | Running; `/` → `/login?next=%2Fcommand` |

> **Workstation disk constraint:** Drive `C:` had **`4.4 GB` free**, so full multi-stage Docker `--profile full --build` images (`eldrion-api:local` / `eldrion-web:local`) were intentionally not built to avoid exhausting disk space. Staging reuses the cached `pgvector/pgvector:pg17` image plus the synced `api/.venv` and `.next-staging` build.

---

## 2. Database Isolation & Persistence Proof

- **`eldrion-staging-db` (`127.0.0.1:5434`)** mounted to **`eldrion_staging_pgdata -> /var/lib/postgresql/data`**:
  - Applied all **36 migrations** (`0001_init.sql` → `2600_eldrion_phase7_external_agents.sql`), **`105` tables**.
  - Verified identical (`36` migrations, `105` tables) **after** `docker compose -p eldrion-staging restart db`.
  - `owner_sessions` count remains **`0`** (all acceptance tests used disposable DBs dropped on exit).
- **`eldrion-db` (`127.0.0.1:5433`)** mounted to **`demarly-v2_demarly_v2_pgdata -> /var/lib/postgresql/data`**:
  - `demarly_preview` verified untouched at **`32` migrations** (latest `2200_eldrion_phase6_revenue.sql`).
- **Gitignore:** `.env.staging` ignored via `.gitignore:9:**/.env.*`; `.next-staging` ignored via `.gitignore:42:.next*/`; `api/data/staging` ignored via `.gitignore:20:api/data/`.

---

## 3. Authentication & Readiness Gate Proof

### Live Private Staging API (`http://127.0.0.1:8100`)
- `GET /api/live` → **`200 ok`**
- `GET /api/ready` → **`200 ready`** (`applied: 36, pending: 0`)
- `GET /docs`, `/redoc`, `/openapi.json` → **all `404`**
- Unauthenticated `GET` on `/api/me`, `/api/workspaces`, `/api/executives`, `/api/ops-readiness`, `/api/growth/cro-dashboard`, `/api/email/accounts`, `/api/engineering/products`, `/api/work/projects` → **all `401 owner_sign_in_required`**
- `POST /api/auth/login` without `Origin` → **`403`**
- `POST /api/auth/login` with `Origin: https://evil.example` → **`403`**
- `POST /api/auth/login` with wrong password + valid `Origin: http://localhost:3100` → **`401`**
- API log secret scan (`SECRETS_KEY`, `POSTGRES_PASSWORD`, `OWNER_PASSWORD_HASH`, `$scrypt$`) → **`[]` (zero leaks)**

### Ephemeral Authenticated Password Proof (`127.0.0.1:8109` → disposable `eldrion_stagea_auth_proof`)
- Unauthenticated `/api/me` → `401`; wrong password → `401`; valid login → **`204`** with `__Host-demarly_session` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`).
- Authenticated `/api/me` → **`200`** (`auth_mode: "password"`); `/api/ops-readiness` → **`200`** (`llm_status: "blocked_unconfigured"`).
- Logout without `Origin` → **`403`**; logout with `Origin` → **`204`**; post-logout `/api/me` → **`401`** (`AUTH_AND_READINESS_PROOF=PASS`).

---

## 4. Phase 5 & Phase 6 Functional E2E Results (`17/17 PASS`)

Executed against disposable `eldrion_stagea_accept` on `127.0.0.1:5434` under `AUTH_MODE=password` (dropped cleanly afterward):

| # | Check | Result |
|---|---|---|
| 1 | Founder login (`POST /api/auth/login`) | **PASS** (`204`, `__Host-demarly_session`) |
| 2 | Command Center summary (`/api/workspaces/command/summary`) | **PASS** (`200`) |
| 3 | Personal workspace activation | **PASS** (`200`) |
| 4 | Personal project & task CRUD | **PASS** (`task_count=1`) |
| 4b | Personal memory creation (with provenance & confidence) | **PASS** (`201`) |
| 5 | Eldrion HQ workspace activation | **PASS** (`200`) |
| 6 | Departments & organizational objectives | **PASS** (`depts=9, objs=0`) |
| 7 | All 9 executive roles (`/api/executives`) | **PASS** (`exec_count=9`) |
| 8 | Workforce & registered agents | **PASS** (`agents=1`) |
| 9 | AI provider unavailable handling (`POST /api/executives/provider-test`) | **PASS** (`status=unconfigured, ok=False`) |
| 10 | Founder Decision Center & autonomy policy | **PASS** (`cats=7`, merged decisions & connector approvals) |
| 11 | Email send blocked without founder approval | **PASS** (`403, founder_approval_required`) |
| 12 | Intelligence & provenance search | **PASS** (`200`) |
| 13a | Growth blocked while Personal workspace active | **PASS** (`403`) |
| 13b | Personal task & memory isolated from HQ | **PASS** (`leaked_task=False, leaked_mem=False`) |
| 14/15 | Honest revenue (`actual_only`, `$0`) & provider readiness (`blocked_unconfigured`) | **PASS** (`200`) |
| 15b | Logout revokes server-side session | **PASS** (`logout=204, post_me=401`) |

---

## 5. Phase 7 Playwright Browser Acceptance Results

### Live Unauthenticated Gate (`http://localhost:3100/` → `http://localhost:8100`)
- Redirected cleanly to **`http://localhost:3100/login?next=%2Fcommand`**.
- Password input rendered, `0` page errors, `0` `5xx` responses, `0` overflow on both `1440×900` and `390×844`.
- Note: 5 expected `401 (Unauthorized)` console logs occur during initial unauthenticated boot probes before redirecting to `/login`.

### Authenticated End-to-End Browser Suite (`STAGE_A_PW_OK=1`, disposable `eldrion_stagea_pw`)
- Real Chromium UI login via `/login` form redirected to `/command` and stored **`__Host-demarly_session` (`httpOnly: true, secure: true`)** across `http://localhost:3107` ↔ `http://localhost:8107` with **`0` login console/page/5xx errors**.
- **Desktop `1440×900` (9/9 routes + `/growth` `Ledger & Ops` Revenue tab):** `/command`, `/personal`, `/hq`, `/agents`, `/settings`, `/growth`, `/engineering`, `/email`, `/desk` → **ALL HTTP `200`, `overflow: false`, `auth_leak: false`, `0` console errors, `0` page errors, `0` `5xx` responses**.
- **Mobile `390×844` (9/9 routes):** **ALL HTTP `200`, `overflow: false`, `0` console errors, `0` page errors, `0` `5xx` responses**.
- Screenshots inspected: `stagea-login-gate.png`, `desktop-settings.png`, `desktop-revenue-tab.png` (honest `○ Not configured` features, `Booked $0 / Invoiced $0 / Collected $0 / Simulated excluded $0`).

---

## 6. AI Provider Unavailable Matrix

| Workflow | Status Without API Key |
|---|---|
| Command Center, Personal/HQ tasks & projects, OKRs, departments, policies, approvals, intelligence keyword search, knowledge docs, growth/prospect/offer/ledger CRUD, email drafts & approval gates, engineering portfolio, ops readiness | **Fully functional (deterministic)** |
| Executive LLM generation / `provider-test`, model-backed routing, semantic embeddings, live Gmail/Outlook OAuth send/sync, GitHub/Vercel live calls, managed Boat VM agents | **Honestly `unconfigured` / blocked** — no crashes, no fake outputs |

---

## 7. Remaining Limitations & Next Action

1. **No live AI or external credentials:** All providers remain `unconfigured` until added to `.env.staging`.
2. **Minor UI copy polish (`P3`):** `/settings` shows `"Signed in through your account provider."` under `AUTH_MODE=password`.
3. **Unauthenticated boot probe logs (`P3`):** 5 expected `401` console entries appear on initial unauthenticated visit to `/` before `/login` redirect.
4. **Open upstream advisory (`P2`):** `pillow==13.0.0` (`CVE-2026-137940`) remains open upstream (tracked in [ELDRION_SECURITY_OPERATIONS.md](ELDRION_SECURITY_OPERATIONS.md)).
5. **Disk space:** Free disk space above `15 GB` before running full multi-stage Docker `--profile full --build`.

**Next recommended action:** Open **`http://localhost:3100`**, sign in with your owner password to inspect your private staging environment, and when ready for live AI activation add a single LLM credential to `.env.staging` and restart the API. Production deployment remains a separate milestone.

Operational instructions: [ELDRION_LOCAL_STAGING_GUIDE.md](ELDRION_LOCAL_STAGING_GUIDE.md).
