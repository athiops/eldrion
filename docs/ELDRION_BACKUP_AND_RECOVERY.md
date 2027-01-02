# Eldrion Command Center — Backup & Recovery Guide

**Tool:** [backup.py](file:///C:/Users/saath/Downloads/ELDRION-main/Eldrion-main/api/demarly/scripts/backup.py) (cross-platform Python stdlib + `pg_dump`/`pg_restore`, with automatic `docker exec` fallback).  
**Tests:** [test_backup.py](file:///C:/Users/saath/Downloads/ELDRION-main/Eldrion-main/api/tests/scripts/test_backup.py) (`5/5` passed).

---

## 1. What Must Be Backed Up Together
1. **PostgreSQL database dump** (`database.dump`, custom format `-Fc`).
2. **Uploaded blob storage** (`data/` or R2 bucket contents).
3. **`SECRETS_KEY`** — store **separately** in a password manager. Without `SECRETS_KEY`, encrypted credentials in the `secrets` table cannot be decrypted after restore.

## 2. Create a Backup
```sh
uv run --project api python -m demarly.scripts.backup backup \
  --out ./backups/eldrion-YYYY-MM-DD \
  --docker-container eldrion-db \
  --db-user demarly \
  --db-name demarly \
  --data-dir ./data
```
*(Or pass `--database-url postgresql://...` when `pg_dump` is installed on host PATH.)*

## 3. Verify Manifest & SHA-256 Integrity
```sh
uv run --project api python -m demarly.scripts.backup verify --dir ./backups/eldrion-YYYY-MM-DD
```
Checks performed:
- Manifest is valid JSON object.
- `database_dump` and `blobs_archive` resolve strictly inside `backup_dir` (path-traversal rejected).
- SHA-256 checksums match disk bytes.

## 4. Restore to an Isolated Throwaway Database (Recommended Test)
```sh
docker exec eldrion-db psql -U demarly -d postgres -c "CREATE DATABASE eldrion_restore_check OWNER demarly;"
uv run --project api python -m demarly.scripts.backup restore \
  --dir ./backups/eldrion-YYYY-MM-DD \
  --docker-container eldrion-db \
  --db-user demarly \
  --target-db eldrion_restore_check
```
**Built-in overwrite protection:** `restore()` refuses to run `--clean --if-exists` against `demarly`, `demarly_preview`, `postgres`, `template0`, `template1`, the active `DATABASE_URL` database, or the backup's own source database unless `--confirm-overwrite` is explicitly passed.

## 5. Verified Recovery Evidence (Checkpoint G)
- Backed up throwaway `eldrion_cpg_e2e` (`477,725` bytes, `sha256` verified).
- Restored into fresh throwaway `eldrion_cpg_restore` via `docker exec pg_restore`.
- Verified parity: `migrations=36`, `tables=105` matched identically; throwaway DBs dropped cleanly.
- Existing volume `demarly-v2_demarly_v2_pgdata` and `demarly_preview` remained untouched.
