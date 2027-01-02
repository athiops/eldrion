"""Checkpoint I production-readiness tests: probes, provider states, and tenant-isolated jobs."""

from __future__ import annotations

from uuid import UUID

from demarly import db


async def test_liveness_and_readiness_probes(client) -> None:
    live = await client.get("/api/live")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = await client.get("/api/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["db"]["ok"] is True
    assert body["migrations"]["pending"] == []


async def test_ops_readiness_standardized_provider_states_and_job_isolation(client) -> None:
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # Seed a failed job inside Personal — MUST NOT leak into Company ops readiness!
    await db.execute(
        """
        INSERT INTO jobs (tenant_id, kind, payload, status, attempts, max_attempts, last_error)
        VALUES ($1, 'personal.secret_job', '{}'::jsonb, 'failed', 3, 3, 'personal-only-failure')
        """,
        personal_id,
    )

    await client.post(f"/api/workspaces/{company_id}/activate")
    res = await client.get("/api/ops-readiness")
    assert res.status_code == 200
    raw = res.text
    assert "personal-only-failure" not in raw
    assert "personal.secret_job" not in raw

    data = res.json()
    states = data["provider_states"]
    valid = {"unconfigured", "configured_unverified", "verified", "degraded", "disabled"}
    for key in ("openai", "anthropic", "openrouter", "gmail", "outlook", "github", "vercel"):
        assert states[key] in valid
        assert states[key] == "unconfigured"
    assert data["jobs"]["failed"] == 0
