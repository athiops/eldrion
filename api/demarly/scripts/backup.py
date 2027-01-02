"""Cross-platform PostgreSQL + blob storage backup and restore helper for Eldrion Command Center.

Works on Windows PowerShell, macOS, and Linux using Python stdlib + `pg_dump`/`pg_restore`
(either natively on PATH or via `docker exec <container>`).

Examples (run from repo root):
    uv run --project api python -m demarly.scripts.backup backup --out ./backups/eldrion-2027-01-02
    uv run --project api python -m demarly.scripts.backup restore --from ./backups/eldrion-2027-01-02 --target-url postgresql://...

Never prints DATABASE_URL passwords or SECRETS_KEY values.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_db_label(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname or "unknown"
    port = f":{parsed.port}" if parsed.port else ""
    db = (parsed.path or "/").lstrip("/") or "default"
    return f"{host}{port}/{db}"


def backup(
    *,
    out_dir: Path,
    database_url: str | None,
    docker_container: str | None,
    db_user: str,
    db_name: str,
    data_dir: Path | None,
) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    dump_path = out_dir / "database.dump"

    if database_url and shutil.which("pg_dump"):
        cmd = ["pg_dump", "--format=custom", "--no-owner", "--no-privileges", "-f", str(dump_path), database_url]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        mode = "pg_dump"
        source_label = _safe_db_label(database_url)
    elif docker_container and shutil.which("docker"):
        cmd = ["docker", "exec", docker_container, "pg_dump", "-U", db_user, "-Fc", "--no-owner", db_name]
        with dump_path.open("wb") as out_f:
            proc = subprocess.run(cmd, stdout=out_f, stderr=subprocess.PIPE)
        mode = "docker_pg_dump"
        source_label = f"docker:{docker_container}/{db_name}"
    else:
        print("Error: neither pg_dump on PATH nor docker container backup is available.", file=sys.stderr)
        return 1

    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace") if isinstance(proc.stderr, bytes) else proc.stderr
        print(f"Backup failed (exit {proc.returncode}): {err.strip()}", file=sys.stderr)
        if dump_path.exists():
            dump_path.unlink()
        return proc.returncode

    manifest: dict[str, object] = {
        "created_at": datetime.now(UTC).isoformat(),
        "mode": mode,
        "source": source_label,
        "database_dump": dump_path.name,
        "database_dump_bytes": dump_path.stat().st_size,
        "database_dump_sha256": _sha256_file(dump_path),
        "blobs_archived": False,
        "reminder": (
            "Store SECRETS_KEY separately in a password manager. "
            "Without it, encrypted credentials cannot be decrypted."
        ),
    }

    if data_dir and data_dir.exists():
        archive_base = out_dir / "data_blobs"
        archive_file = Path(shutil.make_archive(str(archive_base), "gztar", root_dir=str(data_dir)))
        manifest["blobs_archived"] = True
        manifest["blobs_archive"] = archive_file.name
        manifest["blobs_archive_sha256"] = _sha256_file(archive_file)

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Backup complete: {out_dir}")
    print(f"Database dump: {dump_path.stat().st_size} bytes (sha256={manifest['database_dump_sha256']})")
    print("Reminder: back up SECRETS_KEY separately alongside this archive.")
    return 0


def verify(backup_dir: Path) -> int:
    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"Error: manifest not found at {manifest_path}", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dump_path = backup_dir / str(manifest["database_dump"])
    if not dump_path.exists():
        print(f"Error: database dump missing at {dump_path}", file=sys.stderr)
        return 1
    actual_sha = _sha256_file(dump_path)
    if actual_sha != manifest["database_dump_sha256"]:
        print("Error: database dump SHA-256 mismatch!", file=sys.stderr)
        return 1
    if manifest.get("blobs_archived"):
        blobs_path = backup_dir / str(manifest["blobs_archive"])
        if not blobs_path.exists() or _sha256_file(blobs_path) != manifest["blobs_archive_sha256"]:
            print("Error: blobs archive missing or SHA-256 mismatch!", file=sys.stderr)
            return 1
    print(f"Backup verified cleanly: {backup_dir} ({manifest['database_dump_bytes']} bytes)")
    return 0


def restore(*, backup_dir: Path, target_url: str) -> int:
    if verify(backup_dir) != 0:
        return 1
    if not shutil.which("pg_restore"):
        print("Error: pg_restore is required on PATH to restore to a target DATABASE_URL.", file=sys.stderr)
        return 1
    dump_path = backup_dir / "database.dump"
    cmd = ["pg_restore", "--clean", "--if-exists", "--no-owner", "--no-privileges", "-d", target_url, str(dump_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"Restore failed (exit {proc.returncode}): {proc.stderr.strip()}", file=sys.stderr)
        return proc.returncode
    print(f"Restore complete into {_safe_db_label(target_url)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Eldrion Command Center backup/verify/restore utility")
    sub = parser.add_subparsers(dest="command", required=True)

    p_bak = sub.add_parser("backup", help="Back up Postgres database and optional blob directory")
    p_bak.add_argument("--out", required=True, type=Path)
    p_bak.add_argument("--database-url", default=None)
    p_bak.add_argument("--docker-container", default="eldrion-db")
    p_bak.add_argument("--db-user", default="demarly")
    p_bak.add_argument("--db-name", default="demarly")
    p_bak.add_argument("--data-dir", default=None, type=Path)

    p_ver = sub.add_parser("verify", help="Verify backup manifest and SHA-256 checksums")
    p_ver.add_argument("--dir", required=True, type=Path)

    p_res = sub.add_parser("restore", help="Verify and restore backup into target Postgres database")
    p_res.add_argument("--dir", required=True, type=Path)
    p_res.add_argument("--target-url", required=True)

    args = parser.parse_args(argv)
    if args.command == "backup":
        return backup(
            out_dir=args.out,
            database_url=args.database_url,
            docker_container=args.docker_container,
            db_user=args.db_user,
            db_name=args.db_name,
            data_dir=args.data_dir,
        )
    if args.command == "verify":
        return verify(args.dir)
    return restore(backup_dir=args.dir, target_url=args.target_url)


if __name__ == "__main__":
    raise SystemExit(main())
