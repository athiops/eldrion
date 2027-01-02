# Eldrion Command Center — Deployment Runbook

**Target:** Repeatable free-first deployment using the existing Docker Compose stack (`docker-compose.yml`) or optional paid Cloudflare Containers kit (`deploy/cloudflare/`). **No public deployment or paid resources have been provisioned.**

---

## 1. Prerequisites
- Docker Engine / Docker Desktop with Compose v2.23+
- `uv` + Python 3.12 (for generating password hashes, Fernet keys, and running backups)
- Free HTTPS option: Cloudflare Named Tunnel (`CLOUDFLARE_TUNNEL_TOKEN`) forwarding to `127.0.0.1:8080`

## 2. Prepare `.env` (Never Commit `.env`)
```sh
uv run --project api python -m demarly.scripts.init_env
```
Verify these production-required fields inside `.env`:
- `AUTH_MODE=password`
- `OWNER_PASSWORD_HASH='$scrypt$...'` (single-quoted; 12+ character password; unset `OWNER_PASSWORD`)
- `SECRETS_KEY=<Fernet key>` (back up offline separately from DB dumps)
- `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD` (set strong random password before creating volume)
- `ELDRION_PUBLIC_URL=https://your-host.example` (no trailing slash)
- `ALLOW_LOCAL_AGENT_URLS=false`
- `EXPOSE_API_DOCS=false`

## 3. Pre-Flight Validation
```sh
docker compose --profile full config --quiet
```

## 4. Controlled Start / Upgrade
1. **Back up first** before any upgrade ([ELDRION_BACKUP_AND_RECOVERY.md](ELDRION_BACKUP_AND_RECOVERY.md)).
2. **Pull & start:**
   ```sh
   docker compose --profile full up -d --build --wait
   ```
   Startup order enforced by `depends_on` + health checks: `db` → `api` (applies migrations under advisory lock when `AUTO_MIGRATE=true`) → `web` → `proxy` (Caddy on `127.0.0.1:8080`).
3. **Verify health probes:**
   - Liveness: `GET /api/live` → `200 {"status": "ok"}`
   - Readiness: `GET /api/ready` → `200 {"status": "ready"}` (`503` if DB unreachable or migrations pending)
   - Full diagnostics: `GET /api/health` → `db.ok: true`, `migrations.pending: []`

## 5. Graceful Shutdown & Rollback
- **Stop (preserves DB & blob volumes):** `docker compose --profile full down`
- **Never run `docker compose down -v`** on a host holding live data.
- **Rollback:**
  1. Check out the previous verified Git commit (`git checkout <sha>`).
  2. Rebuild/restart: `docker compose --profile full up -d --build --wait`.
  3. Confirm schema compatibility; if reverting a destructive schema change, restore the pre-upgrade backup into a **new** database first and verify before switching `DATABASE_URL`.

## 6. Note on `demarly_preview`
`demarly_preview` currently holds **`32` migrations (`0001`–`2200`)**. Migrations `2300`–`2600` (Phase 7 tables) are additive and verified on fresh throwaway databases (`36` migrations, `105` tables). Back up `demarly_preview` before migrating it.
