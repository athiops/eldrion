"""Tests for `demarly.scripts.backup` manifest verification, safety guards, and restore fallback."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from demarly.scripts import backup as backup_mod


def _write_backup(
    directory: Path,
    content: bytes = b"pg-dump-sample-content",
    source: str = "docker:eldrion-db/src_db",
) -> None:
    dump = directory / "database.dump"
    dump.write_bytes(content)
    manifest = {
        "created_at": "2027-01-02T00:00:00+00:00",
        "mode": "docker_pg_dump",
        "source": source,
        "database_dump": "database.dump",
        "database_dump_bytes": dump.stat().st_size,
        "database_dump_sha256": backup_mod._sha256_file(dump),
        "blobs_archived": False,
    }
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_verify_accepts_valid_manifest_and_rejects_tampered_dump(tmp_path: Path) -> None:
    _write_backup(tmp_path)
    assert backup_mod.verify(tmp_path) == 0

    (tmp_path / "database.dump").write_bytes(b"tampered-content")
    assert backup_mod.verify(tmp_path) == 1


def test_verify_rejects_path_traversal_in_manifest(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}_outside.dump"
    outside.write_bytes(b"escape")
    try:
        manifest = {
            "database_dump": f"../{outside.name}",
            "database_dump_bytes": 6,
            "database_dump_sha256": backup_mod._sha256_file(outside),
            "blobs_archived": False,
        }
        (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        assert backup_mod.verify(tmp_path) == 1
    finally:
        outside.unlink(missing_ok=True)


def test_restore_rejects_missing_target_db_when_pg_restore_missing(tmp_path: Path, monkeypatch) -> None:
    _write_backup(tmp_path)
    monkeypatch.setattr(backup_mod.shutil, "which", lambda name: None)
    assert backup_mod.restore(backup_dir=tmp_path, target_url=None, target_db=None) == 1


def test_restore_refuses_protected_active_and_source_databases_without_confirm(
    tmp_path: Path, monkeypatch
) -> None:
    _write_backup(tmp_path, source="docker:eldrion-db/origin_db")
    monkeypatch.setattr(backup_mod.shutil, "which", lambda name: "docker" if name == "docker" else None)
    monkeypatch.setenv("DATABASE_URL", "postgresql://demarly:demarly@127.0.0.1:5433/active_db")

    for forbidden_target in ("demarly", "demarly_preview", "active_db", "origin_db"):
        assert (
            backup_mod.restore(backup_dir=tmp_path, target_url=None, target_db=forbidden_target) == 1
        )


def test_restore_rejects_invalid_identifiers_and_allows_safe_docker_fallback(
    tmp_path: Path, monkeypatch
) -> None:
    _write_backup(tmp_path)
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(backup_mod.shutil, "which", lambda name: "docker" if name == "docker" else None)
    monkeypatch.setattr(backup_mod.subprocess, "run", fake_run)

    assert backup_mod.restore(backup_dir=tmp_path, target_url=None, target_db="--bad-flag") == 1
    assert backup_mod.restore(backup_dir=tmp_path, target_url=None, target_db="eldrion_restore_test") == 0
    assert calls and calls[0][:5] == ["docker", "exec", "-i", "eldrion-db", "pg_restore"]
