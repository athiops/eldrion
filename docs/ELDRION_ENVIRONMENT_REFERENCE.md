# Eldrion Command Center — Environment Variable Reference

Complete inventory audited directly against `api/demarly/config.py`, `api/demarly/**`, `docker-compose.yml`, and `.env.example`. **Never paste real secret values into chats, issues, or Git.**

---

## 1. Production-Required (API Refuses Public Start Without Them)
| Variable | Purpose | Notes |
|---|---|---|
| `AUTH_MODE` | `local` (dev loopback only) or `password` (production) | `jwt` is `501` placeholder |
| `OWNER_PASSWORD_HASH` | scrypt hash of owner password (12+ chars) | Wrap in single quotes in `.env`; unset `OWNER_PASSWORD` |
| `SECRETS_KEY` | Fernet key(s) encrypting `secrets` table | Comma-separated `new,old` supports safe rotation |
| `PUBLIC_API_URL` | Canonical HTTPS API origin | Must be `https://` off-loopback |
| `PUBLIC_WEB_URL` | Canonical HTTPS web origin | Same origin as API behind Caddy/Worker |
| `DATABASE_URL` | PostgreSQL 17 + `pgvector` DSN | `sslmode=require` on managed Postgres |

## 2. Docker Compose / Database Variables
| Variable | Default | Purpose |
|---|---|---|
| `POSTGRES_USER` | `demarly` | Added to `.env.example` in CP-I.1 |
| `POSTGRES_DB` | `demarly` | Added to `.env.example` in CP-I.1 |
| `POSTGRES_PASSWORD` | `demarly` (local-only!) | Must be changed before creating production volume |
| `DB_BIND` / `DB_PORT` | `127.0.0.1` / `5433` | Never expose Postgres publicly |
| `DB_CONTAINER_NAME` | `eldrion-db` | Compose container name |
| `ELDRION_PGDATA_VOLUME` | `demarly-v2_demarly_v2_pgdata` | Preserves existing Postgres volume |
| `ELDRION_DATA_VOLUME` | `eldrion_data` | API uploaded blobs volume |
| `ELDRION_PUBLIC_URL` / `ELDRION_BIND` / `ELDRION_PORT` | `http://localhost:8080` / `127.0.0.1` / `8080` | Proxy origin/bind (legacy `DEMARLY_*` fallbacks kept) |

## 3. External Integrations (Optional — Leave Empty for Safe Offline Mode)
| Variable | Integration | Added in CP-I.1? |
|---|---|---|
| `OPENAI_API_KEY` | OpenAI provider | Yes |
| `ANTHROPIC_API_KEY` | Anthropic provider | Yes |
| `OPENROUTER_API_KEY` | OpenRouter / managed agents inference | Documented |
| `ROUTER_MODEL_BASE_URL` / `ROUTER_MODEL` / `ROUTER_MODEL_API_KEY` | Workspace/env LLM routing & Executive execution | Existing |
| `EMBEDDINGS_BASE_URL` / `EMBEDDINGS_API_KEY` / `EMBEDDINGS_MODEL` | Optional semantic KB search | Existing |
| `GMAIL_CLIENT_ID` / `GMAIL_CLIENT_SECRET` | Gmail OAuth (`email_intel`) | Yes |
| `MICROSOFT_CLIENT_ID` / `MICROSOFT_CLIENT_SECRET` | Microsoft Graph OAuth (`email_intel`) | Yes |
| `COMPOSIO_API_KEY` | Live app connectors (otherwise offline `FakeProvider`) | Existing |
| `GITHUB_TOKEN` | Read-only GitHub repo/PR/release status (`product_eng`) | Yes |
| `VERCEL_TOKEN` | Read-only Vercel deployment history (`product_eng`) | Yes |
| `CLOUDFLARE_TUNNEL_TOKEN` | Optional free HTTPS named tunnel | Existing |

## 4. Security, Storage & Runtime Tuning
- **Auth/CORS/Proxy:** `WEB_ORIGINS`, `MCP_ORIGINS`, `TRUSTED_CLIENT_IP_HEADER`, `ALLOW_LOCAL_AGENT_URLS` (`false` in prod), `EXPOSE_API_DOCS` (`false` in prod).
- **Storage:** `DATA_DIR`, `STORAGE_BACKEND` (`disk` or `r2`), `R2_BUCKET`, `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`.
- **Database & Jobs:** `DB_POOL_MIN`, `DB_POOL_MAX`, `AUTO_MIGRATE`, `JOBS_WORKER`, `JOBS_CONCURRENCY`, `JOBS_POLL_INTERVAL`, `JOBS_LOCK_TIMEOUT`, `LOG_LEVEL`, `MIGRATIONS_DIR`.
- **Dev/Test-Only:** `OWNER_PASSWORD` (refused off-loopback), `DEMARLY_NO_ENV_FILE`, `TEST_DATABASE_URL`, `CONNECTORS_DEMO`, `DEMARLY_FEATURES`, `UVICORN_HOST` (runtime flag).
- **Dynamic sub-module vars in `.env.example`:** `KB_*`, `MCP_*`, `OAUTH_*`, `DEMARLY_BOAT_*`, `DEMARLY_COMPUTER_PROVIDER`, `DOORBELL_*`, and `FAKE_HERMES_KEY` / `DEMARLY_MAILBOX_*` simulator settings are consumed by their respective sub-packages, tools, and scripts.
