# Eldrion Command Center — Local Staging Operations Guide

This guide documents the **isolated, loopback-only private staging environment** for Eldrion Command Center on Windows. Production deployment is a separate milestone.

---

## 1. Architecture & Ports (Strictly Loopback)

| Service | Address / Port | Runtime | Isolation |
|---|---|---|---|
| **Staging PostgreSQL** | `127.0.0.1:5434` | Docker `eldrion-staging-db` (`pgvector/pgvector:pg17`) via `docker-compose.yml` (`-p eldrion-staging`) | Dedicated volume **`eldrion_staging_pgdata`**; DB/user `eldrion_staging` |
| **Staging API** | `http://localhost:8100` (`127.0.0.1:8100`) | `uv run --project api python -m demarly.scripts.serve` (`AUTH_MODE=password`, `DEMARLY_NO_ENV_FILE=1`) | Reads gitignored `.env.staging`; blobs in `api/data/staging` |
| **Staging Web** | `http://localhost:3100` (`127.0.0.1:3100`) | Next.js 16 production build (`NEXT_DIST_DIR=.next-staging`) | Calls `http://localhost:8100/api` with `credentials: "include"` |

> **Protected preview isolation:** `eldrion-db` (`127.0.0.1:5433`, volume `demarly-v2_demarly_v2_pgdata`, DB `demarly_preview` at 32 migrations / `2200_eldrion_phase6_revenue.sql`) is **completely separate** from staging and must not be touched by staging commands.

> **Workstation disk note:** Full multi-stage containerized `--profile full --build` builds require ~15 GB+ free disk space (current drive `C:` had `4.4 GB` free during Stage A), so local staging runs the cached `pgvector/pgvector:pg17` container plus the synced `api/.venv` and `.next-staging` production build.

---

## 2. Configuration File (`.env.staging` — Gitignored)

`.env.staging` is ignored by `.gitignore` (`**/.env.*`). Never commit it or print its secret values.

Key settings enforced in `.env.staging`:
- `AUTH_MODE=password` (disables loopback auto-login)
- `OWNER_PASSWORD_HASH='$scrypt$ln=15,r=8,p=3$...'` (single-quoted; reused from `.env`, no plaintext `OWNER_PASSWORD`)
- `SECRETS_KEY=<Fernet key>` (reused from `.env`; **back up separately from DB dumps**)
- `DB_CONTAINER_NAME=eldrion-staging-db`, `ELDRION_PGDATA_VOLUME=eldrion_staging_pgdata`, `DB_PORT=5434`, `POSTGRES_USER=eldrion_staging`, `POSTGRES_DB=eldrion_staging`, `POSTGRES_PASSWORD=<random>`
- `PUBLIC_API_URL=http://localhost:8100`, `PUBLIC_WEB_URL=http://localhost:3100`, `WEB_ORIGINS=http://localhost:3100,http://127.0.0.1:3100`
- `ALLOW_LOCAL_AGENT_URLS=false`, `EXPOSE_API_DOCS=false`, `AUTO_MIGRATE=false`, `JOBS_WORKER=true`, `DATA_DIR=api/data/staging`
- All AI, OAuth, GitHub, Vercel, and Composio keys remain empty (honestly unconfigured)

To generate or repair base secrets in `.env`, use the repository's existing generator:
```powershell
uv run --project api python -m demarly.scripts.init_env
```

---

## 3. Startup Commands

From `C:\Users\saath\Downloads\ELDRION-main\Eldrion-main`:

1. **Start isolated staging PostgreSQL:**
   ```powershell
   docker compose -p eldrion-staging --env-file .env.staging up -d --wait db
   ```
2. **Apply pending migrations explicitly (staging only!):**
   Verify `DATABASE_URL` points to `127.0.0.1:5434/eldrion_staging`, then run `uv run --project api python -m demarly.scripts.migrate` with `.env.staging` loaded and `DEMARLY_NO_ENV_FILE=1`.
3. **Start staging API (`http://127.0.0.1:8100`):**
   Load `.env.staging` into process environment with `DEMARLY_NO_ENV_FILE=1` and run:
   `uv run --project api python -m demarly.scripts.serve --host 127.0.0.1 --port 8100`
4. **Build & start staging Web (`http://localhost:3100`):**
   ```powershell
   Push-Location web
   $env:NEXT_DIST_DIR=".next-staging"
   $env:NEXT_PUBLIC_API_URL="http://localhost:8100/api"
   npm run build
   npm run start -- -H 127.0.0.1 -p 3100
   Pop-Location
   ```
5. **Verify readiness:**
   - `GET http://127.0.0.1:8100/api/live` → `200 {"status": "ok"}`
   - `GET http://127.0.0.1:8100/api/ready` → `200 {"status": "ready"}` (`applied: 36, pending: []`)
   - `GET http://127.0.0.1:8100/api/me` (unauthenticated) → `401`
   - Open `http://localhost:3100` → redirects to `/login?next=%2Fcommand`

---

## 4. Shutdown Commands

- Stop API and Web terminals with `Ctrl+C`.
- Stop staging Postgres **without deleting data**:
  ```powershell
  docker compose -p eldrion-staging --env-file .env.staging down
  ```
- **Never** run `docker compose -p eldrion-staging down -v` unless you intentionally want to destroy `eldrion_staging_pgdata`.

---

## 5. Authentication & Session Procedure

- Open **`http://localhost:3100`** (use `localhost`, matching `PUBLIC_WEB_URL` / `Origin` and Chromium's Secure Context for the `__Host-demarly_session` cookie).
- Sign in with your owner password (`12`+ chars).
- Sessions expire after `12h` (stored as SHA-256 hashes in `owner_sessions`).
- To immediately revoke all active staging sessions:
  ```powershell
  docker exec eldrion-staging-db psql -U eldrion_staging -d eldrion_staging -c "DELETE FROM owner_sessions;"
  ```
- To reset `OWNER_PASSWORD_HASH`: run `uv run --project api python -m demarly.scripts.hash_password` locally (hidden prompt), replace **only** the single-quoted `OWNER_PASSWORD_HASH` line in `.env` and `.env.staging`, and restart the API.

---

## 6. Backup & Restore

- **Backup staging DB + manifest:**
  ```powershell
  uv run --project api python -m demarly.scripts.backup backup --out <backup-dir> --docker-container eldrion-staging-db --db-user eldrion_staging --db-name eldrion_staging
  ```
- **Verify backup SHA-256 integrity:**
  ```powershell
  uv run --project api python -m demarly.scripts.backup verify --dir <backup-dir>
  ```
- **Restore into a separate recovery DB (recommended before switching):**
  ```powershell
  uv run --project api python -m demarly.scripts.backup restore --dir <backup-dir> --docker-container eldrion-staging-db --db-user eldrion_staging --target-db eldrion_staging_restore
  ```
- **Always back up `SECRETS_KEY` separately** from database archives; without it, encrypted credentials in the `secrets` table cannot be decrypted.

---

## 7. Secret Rotation

- **`SECRETS_KEY` (MultiFernet):** Prepend a new Fernet key (`SECRETS_KEY="new_key,old_key"`), restart the API, re-save stored credentials so they re-encrypt under `new_key`, then drop `old_key`.
- **`OWNER_PASSWORD_HASH`:** Generate a new scrypt hash, update `.env` / `.env.staging`, restart the API, and clear `owner_sessions` to revoke old sessions.
- **`POSTGRES_PASSWORD`:** Update inside Postgres (`ALTER USER eldrion_staging WITH PASSWORD '...'`) first, then update `.env.staging` and restart the API.

---

## 8. Activating AI Providers & External Integrations (Later Milestone)

1. Add real credentials to `.env.staging` (never commit them):
   - **LLM (pick one):** `ROUTER_MODEL_BASE_URL` + `ROUTER_MODEL_API_KEY` + `ROUTER_MODEL`, or `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY`.
   - **Email OAuth (requires HTTPS public origin & callback):** `GMAIL_CLIENT_ID` + `GMAIL_CLIENT_SECRET`, or `MICROSOFT_CLIENT_ID` + `MICROSOFT_CLIENT_SECRET`.
   - **Engineering / Connectors:** `GITHUB_TOKEN`, `VERCEL_TOKEN`, `COMPOSIO_API_KEY`.
2. Restart the staging API.
3. In Eldrion HQ → **Executives & Models** → click **Test provider**, or inspect `/settings` and `GET /api/ops-readiness` to run real live verification (do not treat mock tests as live connectivity).

---

## 9. Known Limitations & Recovery

- **AI providers unconfigured:** Executive LLM execution, model-backed routing, and semantic embeddings return honest `unconfigured` / keyword-only fallbacks until credentials are added.
- **Public HTTPS callbacks required for live OAuth:** Gmail/Outlook OAuth live linking is blocked on loopback HTTP.
- **Open upstream advisory:** `pillow==13.0.0` (`CVE-2026-137940`) remains open upstream (no fix release yet; tracked in [ELDRION_SECURITY_OPERATIONS.md](ELDRION_SECURITY_OPERATIONS.md)).
- **Free disk space constraint:** Keep drive `C:` above `15 GB` before running full multi-stage Docker `--profile full --build`.
- **Minor UI copy note (`P3`):** `/settings` displays `"Signed in through your account provider."` even under `AUTH_MODE=password`.
- **Recovery:** If a container fails to start, inspect `docker compose -p eldrion-staging logs db`, verify `eldrion_staging_pgdata` exists with `docker volume ls`, and restore the latest verified backup into a new database if corruption is suspected.
