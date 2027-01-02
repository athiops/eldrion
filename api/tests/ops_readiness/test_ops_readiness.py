"""Real-Postgres acceptance tests for Phase 7 Checkpoint 5 — Live Operations Readiness.

Strictly separates automated/mocked tests from real live provider verification!
Verifies zero secret leakage, honest blocked status, priority-5 reporting,
Personal vs Company tenant isolation, and end-to-end workforce handoff chain.
"""

from __future__ import annotations

from uuid import UUID

from demarly import secrets


async def test_ops_readiness_zero_secret_leak_isolation_and_e2e_workforce_chain(client):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # 1. Store a secret in Personal mailbox (must NEVER leak in API response or into Company!).
    await client.post(f"/api/workspaces/{personal_id}/activate")
    await secrets.put_secret(personal_id, "test/sensitive-token", "SUPER-SECRET-NEVER-LEAK-999")
    await client.post(
        "/api/email/accounts",
        json={
            "provider": "gmail",
            "address": "personal.secret@example.com",
            "oauth_token": "OAUTH-PERSONAL-TOKEN-XYZ",
        },
    )

    # 2. Check Company workspace ops-readiness (must isolate Personal mailbox & leak ZERO secrets!).
    await client.post(f"/api/workspaces/{company_id}/activate")
    res = await client.get("/api/ops-readiness")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    raw = res.text
    assert "OAUTH-PERSONAL-TOKEN-XYZ" not in raw
    assert "SUPER-SECRET-NEVER-LEAK-999" not in raw
    assert "oauth_secret_key" not in raw
    assert "personal.secret@example.com" not in raw

    data = res.json()
    assert data["verification_matrix"]["live_llm_verified"] is False
    assert data["verification_matrix"]["live_email_verified"] is False
    assert data["verification_matrix"]["live_external_agent_verified"] is False
    assert data["llm_provider"]["status"] == "blocked_unconfigured"
    assert len(data["external_agents"]["priority_five"]) == 5
    p_keys = [p["provider_key"] for p in data["external_agents"]["priority_five"]]
    assert p_keys == ["openai_dot", "codex", "claude_code", "hermes", "openclaw"]
    assert len(data["blocked_integrations"]) >= 2
    assert len(data["required_founder_actions"]) >= 2

    # 3. End-to-end workforce chain (MOCKED/LOCAL FIXTURE ONLY — NOT live vendor execution!):
    #    Executive (CRO) -> Specialist -> External Agent (handoff) -> Untrusted Result -> Audit trail.
    await client.post("/api/executives/bootstrap")
    await client.post("/api/growth/bootstrap")
    link = (
        await client.post(
            "/api/links",
            json={"kind": "custom", "label": "Local Test Harness", "scopes": ["handoffs:work", "kb:read"]},
        )
    ).json()
    ext = (
        await client.post(
            "/api/agents",
            json={"name": "CP5 Test Worker", "adapter_type": "mailbox", "link_id": link["id"]},
        )
    ).json()
    await client.post(
        f"/api/external-agents/{ext['id']}/policy",
        json={
            "provider_key": "claude_code",
            "allowed_departments": ["sales"],
            "allowed_revenue_tasks": ["prospect_research"],
            "permission_scopes": ["handoffs:work"],
        },
    )
    disp = (
        await client.post(
            f"/api/external-agents/{ext['id']}/dispatch",
            json={
                "task_kind": "prospect_research",
                "title": "CP5 test-fixture research handoff",
                "brief": "Fixture verification only (not live vendor call).",
                "department": "sales",
            },
        )
    ).json()
    assert disp["handoff_id"]
    ing = (
        await client.post(
            f"/api/external-agents/{ext['id']}/ingest-result",
            json={
                "event_id": "cp5-test-result-001",
                "handoff_id": disp["handoff_id"],
                "summary": "Structured test result received (no external email sent).",
            },
        )
    ).json()
    assert ing["event_id"] == "cp5-test-result-001"

    # Re-check readiness: unverified link MUST STILL NOT claim live_external_agent_verified!
    after = (await client.get("/api/ops-readiness")).json()
    assert after["verification_matrix"]["live_external_agent_verified"] is False
    assert after["external_agents"]["total_registered"] >= 1

    # Persisted LLM provider verification: respects fingerprint, rejects override, clears on config change.
    from demarly.features.executives import llm_executor

    await llm_executor.record_provider_verification(
        company_id,
        base_url="https://api.example.test/v1",
        model="model-a",
        api_key="k1",
        verified=True,
        status="ok",
        via_override=True,
    )
    ov = await llm_executor.load_provider_verification(
        company_id, base_url="https://api.example.test/v1", model="model-a", api_key="k1"
    )
    assert ov["verified"] is False

    await llm_executor.record_provider_verification(
        company_id,
        base_url="https://api.example.test/v1",
        model="model-a",
        api_key="k1",
        verified=True,
        status="ok",
        latency_ms=120,
        via_override=False,
    )
    ok_ver = await llm_executor.load_provider_verification(
        company_id, base_url="https://api.example.test/v1", model="model-a", api_key="k1"
    )
    assert ok_ver["verified"] is True
    assert ok_ver["latency_ms"] == 120

    stale = await llm_executor.load_provider_verification(
        company_id, base_url="https://api.example.test/v1", model="model-b", api_key="k1"
    )
    assert stale["verified"] is False
    assert stale["status"] == "stale_config_changed"
