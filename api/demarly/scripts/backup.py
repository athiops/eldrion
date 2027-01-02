"""Cross-platform PostgreSQL + blob storage backup and restore helper for Eldrion Command Center.

Works on Windows PowerShell, macOS, and Linux using Python stdlib + `pg_dump`/`pg_restore`
(either natively on PATH or via `docker exec <container>`).

Examples (run from repo root):
    uv run --project api python -m demarly.scripts.backup backup --out ./backups/eldrion-2027-01-02
    uv run --project api python -m demarly.scripts.backup restore --dir ./backups/eldrion --target-db eldrion_r

Never prints DATABASE_URL passwords or SECRETS_KEY values.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

_SAFE_CONTAINER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_SAFE_PG_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,62}$")
_PROTECTED_DB_NAMES = frozenset({"demarly", "demarly_preview", "postgres", "template0", "template1"})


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


def _url_db_name(url: str) -> str:
    return (urlparse(url).path or "/").lstrip("/")


def _validate_container(name: str) -> bool:
    return bool(_SAFE_CONTAINER_RE.fullmatch(name))


def _validate_pg_ident(name: str) -> bool:
    return bool(_SAFE_PG_IDENT_RE.fullmatch(name))


def _safe_member_path(backup_dir: Path, raw_name: object) -> Path | None:
    if not isinstance(raw_name, str) or not raw_name or Path(raw_name).is_absolute():
        return None
    base = backup_dir.resolve()
    candidate = (base / raw_name).resolve()
    if candidate == base or base not in candidate.parents:
        return None
    return candidate


def _load_and_verify(backup_dir: Path) -> tuple[dict[str, object], Path] | None:
    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"Error: manifest not found at {manifest_path}", file=sys.stderr)
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"Error: invalid manifest at {manifest_path}: {exc}", file=sys.stderr)
        return None
    if not isinstance(manifest, dict):
        print("Error: manifest must be a JSON object.", file=sys.stderr)
        return None
    dump_path = _safe_member_path(backup_dir, manifest.get("database_dump"))
    if dump_path is None or not dump_path.is_file():
        print("Error: invalid or missing database dump path in manifest.", file=sys.stderr)
        return None
    if _sha256_file(dump_path) != manifest.get("database_dump_sha256"):
        print("Error: database dump SHA-256 mismatch!", file=sys.stderr)
        return None
    if manifest.get("blobs_archived"):
        blobs_path = _safe_member_path(backup_dir, manifest.get("blobs_archive"))
        if blobs_path is None or not blobs_path.is_file():
            print("Error: invalid or missing blobs archive path in manifest.", file=sys.stderr)
            return None
        if _sha256_file(blobs_path) != manifest.get("blobs_archive_sha256"):
            print("Error: blobs archive missing or SHA-256 mismatch!", file=sys.stderr)
            return None
    return manifest, dump_path


def backup(
    *,
    out_dir: Path,
    database_url: str | None,
    docker_container: str | None,
    db_user: str,
    db_name: str,
    data_dir: Path | None,
) -> int:
    if not _validate_pg_ident(db_user) or not _validate_pg_ident(db_name):
        print("Error: invalid PostgreSQL user or database name.", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    dump_path = out_dir / "database.dump"

    if database_url and shutil.which("pg_dump"):
        cmd = ["pg_dump", "--format=custom", "--no-owner", "--no-privileges", "-f", str(dump_path), database_url]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        mode = "pg_dump"
        source_label = _safe_db_label(database_url)
    elif docker_container and shutil.which("docker"):
        if not _validate_container(docker_container):
            print("Error: invalid Docker container name.", file=sys.stderr)
            return 1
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
    verified = _load_and_verify(backup_dir)
    if verified is None:
        return 1
    manifest, _ = verified
    print(f"Backup verified cleanly: {backup_dir} ({manifest.get('database_dump_bytes')} bytes)")
    return 0


def restore(
    *,
    backup_dir: Path,
    target_url: str | None,
    docker_container: str | None = "eldrion-db",
    db_user: str = "demarly",
    target_db: str | None = None,
    confirm_overwrite: bool = False,
) -> int:
    verified = _load_and_verify(backup_dir)
    if verified is None:
        return 1
    manifest, dump_path = verified

    use_native = bool(target_url and shutil.which("pg_restore"))
    if use_native:
        assert target_url is not None
        dest_db = _url_db_name(target_url)
        label = _safe_db_label(target_url)
    elif docker_container and target_db and shutil.which("docker"):
        if not _validate_container(docker_container) or not _validate_pg_ident(db_user):
            print("Error: invalid Docker container or PostgreSQL user name.", file=sys.stderr)
            return 1
        if not _validate_pg_ident(target_db):
            print("Error: invalid target database name.", file=sys.stderr)
            return 1
        dest_db = target_db
        label = f"docker:{docker_container}/{target_db}"
    else:
        print(
            "Error: pg_restore is required on PATH, or pass --docker-container and --target-db.",
            file=sys.stderr,
        )
        return 1

    active_env_db = _url_db_name(os.environ["DATABASE_URL"]) if os.environ.get("DATABASE_URL") else ""
    source_str = str(manifest.get("source") or "")
    source_db = source_str.rsplit("/", 1)[-1] if "/" in source_str else ""
    if not confirm_overwrite and (
        dest_db in _PROTECTED_DB_NAMES
        or (active_env_db and dest_db == active_env_db)
        or (source_db and dest_db == source_db)
    ):
        print(
            f"Refusing to overwrite protected/active/source database '{dest_db}' "
            "without --confirm-overwrite.",
            file=sys.stderr,
        )
        return 1

    if use_native:
        assert target_url is not None
        cmd = [
            "pg_restore",
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "-d",
            target_url,
            str(dump_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
    else:
        assert docker_container is not None and target_db is not None
        cmd = [
            "docker",
            "exec",
            "-i",
            docker_container,
            "pg_restore",
            "-U",
            db_user,
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "-d",
            target_db,
        ]
        with dump_path.open("rb") as in_f:
            proc = subprocess.run(cmd, stdin=in_f, capture_output=True)

    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace") if isinstance(proc.stderr, bytes) else proc.stderr
        print(f"Restore failed (exit {proc.returncode}): {err.strip()}", file=sys.stderr)
        return proc.returncode
    print(f"Restore complete into {label}")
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
    p_res.add_argument("--target-url", default=None)
    p_res.add_argument("--docker-container", default="eldrion-db")
    p_res.add_argument("--db-user", default="demarly")
    p_res.add_argument("--target-db", default=None)
    p_res.add_argument(
        "--confirm-overwrite",
        action="store_true",
        help="Explicitly allow overwriting a protected, active DATABASE_URL, or source database.",
    )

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
    return restore(
        backup_dir=args.dir,
        target_url=args.target_url,
        docker_container=args.docker_container,
        db_user=args.db_user,
        target_db=args.target_db,
        confirm_overwrite=args.confirm_overwrite,
    )


if __name__ == "__main__":
    raise SystemExit(main())
