"""Real-Postgres E2E test for Eldrion Product Engineering & Innovation.

Demonstrates a complete workflow from market opportunity promotion -> product PRD/ADR ->
isolated local test git repo branch commit & real test run -> security review -> founder
approval -> release deployment gate verification + migration 2000 idempotency.
"""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from uuid import UUID

import pytest
from asyncpg import CheckViolationError

from demarly import db

MIGRATION_2000 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "2000_eldrion_product_eng.sql"


async def test_product_engineering_end_to_end_local_git_and_release_gates(client, tmp_path):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # Personal workspace blocked.
    await client.post(f"/api/workspaces/{personal_id}/activate")
    assert (await client.get("/api/engineering/products")).status_code == 403

    await client.post(f"/api/workspaces/{company_id}/activate")
    # Honest external integration status.
    integ = (await client.get("/api/engineering/integrations")).json()
    assert integ["github"] in ("configured", "blocked_unconfigured")
    assert integ["vercel"] in ("configured", "blocked_unconfigured")

    # Bootstrap department + 9 specialist agents idempotently.
    boot = (await client.post("/api/engineering/bootstrap")).json()
    assert len(boot["specialists"]) == 9

    # Cross-department Workflow A: market opportunity -> product idea.
    opp = (
        await client.post(
            "/api/growth/pipeline",
            json={
                "title": "Eldrion CLI Helper",
                "stage": "qualified_lead",
                "evidence_summary": "3 customer interviews requested local CLI status check",
                "source_url": "https://example.test/notes",
            },
        )
    ).json()
    prod = (await client.post(f"/api/engineering/products/from-opportunity/{opp['id']}")).json()
    assert prod["growth_pipeline_item_id"] == opp["id"]
    assert prod["lifecycle_stage"] == "idea"

    # PRD & ADR artifacts.
    prd = (
        await client.post(
            f"/api/engineering/products/{prod['id']}/artifacts",
            json={
                "kind": "prd",
                "title": "v1 PRD",
                "body_markdown": "# Goals\nFast local status.",
                "status": "approved",
            },
        )
    ).json()
    assert prd["version"] == 1
    await client.post(
        f"/api/engineering/products/{prod['id']}/artifacts",
        json={"kind": "adr", "title": "ADR-001", "body_markdown": "Use stdlib Python."},
    )

    # Create an isolated local git test repo, commit on a feature branch, run a real test command.
    def _build_and_test_repo() -> str:
        repo = tmp_path / "demo_product"
        repo.mkdir()
        subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "ci@eldrion.local"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Eldrion CI"], cwd=repo, check=True)
        subprocess.run(["git", "checkout", "-b", "feat/v1-status"], cwd=repo, check=True, capture_output=True)
        (repo / "app.py").write_text("def status(): return 'ok'\n", encoding="utf-8")
        (repo / "test_app.py").write_text("from app import status\nassert status() == 'ok'\n", encoding="utf-8")
        subprocess.run(["git", "add", "app.py", "test_app.py"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-m", "feat: add status check"], cwd=repo, check=True, capture_output=True)
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        test_run = subprocess.run(["python", "test_app.py"], cwd=repo, check=True, capture_output=True)
        assert test_run.returncode == 0
        return head

    sha = await asyncio.to_thread(_build_and_test_repo)

    # Release gate: cannot enter release stage without passing release candidate.
    bad_stage = await client.patch(
        f"/api/engineering/products/{prod['id']}", json={"lifecycle_stage": "release"}
    )
    assert bad_stage.status_code == 400

    # Draft release candidate before tests/security review.
    rel = (
        await client.post(
            f"/api/engineering/products/{prod['id']}/releases",
            json={"version": "1.0.0", "branch_name": "feat/v1-status", "commit_sha": sha},
        )
    ).json()
    assert (await client.post(f"/api/engineering/releases/{rel['id']}/submit-approval")).status_code == 400
    assert (await client.post(f"/api/engineering/releases/{rel['id']}/deploy")).status_code == 400

    # Hard DB CHECK blocks direct SQL deploy bypass!
    with pytest.raises(CheckViolationError):
        await db.execute(
            "UPDATE pe_releases SET status = 'deployed' WHERE id = $1",
            UUID(rel["id"]),
        )

    # Record verified test & security evidence.
    await client.patch(
        f"/api/engineering/releases/{rel['id']}",
        json={
            "tests_passed": True,
            "test_evidence_ref": f"local-git:{sha[:8]}:test_app.py:exit=0",
            "security_reviewed": True,
            "security_ref": "appsec:no-secrets-clean",
        },
    )
    # Now release stage allowed, still cannot deploy before founder approval!
    assert (
        await client.patch(f"/api/engineering/products/{prod['id']}", json={"lifecycle_stage": "release"})
    ).status_code == 200
    assert (await client.post(f"/api/engineering/releases/{rel['id']}/deploy")).status_code == 403

    pending = (await client.post(f"/api/engineering/releases/{rel['id']}/submit-approval")).json()
    assert pending["status"] == "pending_approval"
    await client.post(
        f"/api/executives/decisions/{pending['decision_id']}/decide",
        json={"decision": "approved", "founder_rationale": "Tests and security review verified."},
    )
    # Without external deploy transport or explicit manual confirmation, never fabricate deployment!
    awaiting = await client.post(f"/api/engineering/releases/{rel['id']}/deploy")
    assert awaiting.status_code == 200
    assert awaiting.json()["deployed"] is False
    assert awaiting.json()["status"] == "approved_awaiting_deploy"

    # Explicit founder manual deployment confirmation records mode and evidence cleanly.
    deployed = await client.post(
        f"/api/engineering/releases/{rel['id']}/deploy",
        json={
            "confirm_manual_deploy": True,
            "deployment_url": "https://app.eldrion.example",
            "evidence_ref": f"manual:{sha[:8]}",
        },
    )
    assert deployed.status_code == 200
    assert deployed.json()["deployed"] is True
    assert deployed.json()["status"] == "deployed"
    assert deployed.json()["deployment_mode"] == "manual_founder_confirmed"

    # Security finding tracking.
    issue = (
        await client.post(
            f"/api/engineering/products/{prod['id']}/issues",
            json={"kind": "tech_debt", "severity": "low", "title": "Add CLI flags"},
        )
    ).json()
    assert issue["status"] == "open"

    # Migration 2000 is idempotent.
    sql = MIGRATION_2000.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
