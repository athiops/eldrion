# Free-First Hosting & Safe Upgrade Path for Eldrion

Eldrion runs cleanly at **₹0 / $0 infrastructure cost** locally or on free-tier components, with clear upgrade paths once real customer revenue arrives. **Never enable paid plans without explicit founder approval.**

## Option 1 — Local / Single-Machine Self-Host (Recommended Today — Free)

- **Cost:** $0 (runs on your existing workstation or any spare machine).
- **Components:** `docker compose --profile full up -d --build --wait` (PostgreSQL 17 + pgvector, FastAPI API, Next.js web, Caddy single-origin proxy on `127.0.0.1:8080`).
- **Remote HTTPS access (free):** Cloudflare Named Tunnel (`CLOUDFLARE_TUNNEL_TOKEN`) exposing **only** your `AUTH_MODE=password` proxy over HTTPS. Never expose `AUTH_MODE=local`.
- **Backups:**
  ```sh
  uv run --project api python -m demarly.scripts.backup backup --out ./backups/eldrion-latest --data-dir ./data
  uv run --project api python -m demarly.scripts.backup verify --dir ./backups/eldrion-latest
  ```
  Store `SECRETS_KEY` separately in a password manager.

## Option 2 — Free-Tier Hybrid Cloud (Low-Traffic Testing)

| Layer | Free-Tier Option | Upgrade Path |
|---|---|---|
| PostgreSQL 17 + `pgvector` | Neon Free or Supabase Free (`sslmode=require`, session pooler port 5432, Data API disabled) | Paid compute / PITR backups |
| Private blob storage (`STORAGE_BACKEND=r2`) | Cloudflare R2 Free Tier (10 GB/mo, zero egress) | Pay-as-you-go R2 |
| HTTPS & DNS | Cloudflare Free DNS + Tunnel | Cloudflare Pro / WAF rules |
| API + Web containers | Self-hosted Docker host (home/office machine or existing free VM) | Single VPS (Hetzner/DO/Fly) or Cloudflare Containers (**Workers Paid required**) |

## Option 3 — Fully Managed Cloudflare Kit (`deploy/cloudflare/`)

- Uses Cloudflare Workers + Containers + R2 + external Postgres 17.
- **Requires Cloudflare Workers Paid** (Containers are not available on the free plan). Keep this option deferred until justified by paying customers.

## Pre-Production Security Checklist

- `AUTH_MODE=password` with `OWNER_PASSWORD_HASH` (scrypt, 12+ character password).
- `SECRETS_KEY` generated via Fernet and backed up offline.
- `PUBLIC_API_URL` and `PUBLIC_WEB_URL` use `https://` with no trailing slash.
- `ALLOW_LOCAL_AGENT_URLS=false` and `EXPOSE_API_DOCS=false`.
- `DB_BIND=127.0.0.1` (never expose PostgreSQL publicly).
- Verified backup + restore run against a throwaway database before accepting real customer data.
- `/api/health` returns `status: "ok"`, `db.ok: true`, and zero pending migrations.
