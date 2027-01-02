"""Checkpoint H deterministic mocked-HTTP integration tests.

Validates OpenAI, Anthropic, OpenRouter, Gmail API, Microsoft Graph, GitHub, and Vercel adapters
against real PostgreSQL + Fernet `demarly.secrets` using `httpx.MockTransport` — zero live external
calls, zero real emails sent, zero external deployments, zero fabricated live connectivity.
"""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import httpx

from demarly import db, secrets
from demarly.features.email_intel import providers as email_providers
from demarly.features.executives import llm_executor
from demarly.features.orchestrator import schemas as orch_schemas
from demarly.features.orchestrator import settings as orch_settings
from demarly.features.product_eng import providers as eng_providers


async def test_ai_providers_openai_anthropic_openrouter_and_redaction(client) -> None:
    ws = (await client.get("/api/workspaces")).json()
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))
    await client.post(f"/api/workspaces/{company_id}/activate")

    seen: list[dict[str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(
            {
                "url": str(req.url),
                "auth": req.headers.get("authorization", ""),
                "x_api": req.headers.get("x-api-key", ""),
                "x_title": req.headers.get("x-title", ""),
            }
        )
        if "rate-limit" in str(req.url):
            return httpx.Response(429, json={"error": "rate limited"})
        if "anthropic" in str(req.url):
            return httpx.Response(500, text="failed with key sk-ant-SECRET-TOKEN-999")
        return httpx.Response(200, json={"choices": [{"message": {"content": "pong"}}]})

    llm_executor.set_transport_override(httpx.MockTransport(handler))
    try:
        # 1. OpenAI-compatible check
        await orch_settings.save(
            company_id,
            orch_schemas.SettingsUpdate(
                mode="model",
                base_url="https://api.openai.com/v1",
                model="gpt-4o-mini",
                api_key="sk-openai-mock-key-1234",
            ),
        )
        res_oai = await llm_executor.test_provider_connection(company_id)
        assert res_oai["ok"] is True
        assert res_oai["via_override"] is True
        assert seen[-1]["url"].endswith("/chat/completions")
        assert seen[-1]["auth"] == "Bearer sk-openai-mock-key-1234"

        # Mocked check must NEVER flip live_llm_verified=True!
        ops = (await client.get("/api/ops-readiness")).json()
        assert ops["verification_matrix"]["live_llm_verified"] is False
        assert "engineering" in ops
        assert "rotation_guidance" in ops
        assert "sk-openai-mock-key-1234" not in json.dumps(ops)

        # 2. OpenRouter sends X-Title header
        await orch_settings.save(
            company_id,
            orch_schemas.SettingsUpdate(
                mode="model",
                base_url="https://openrouter.ai/api/v1",
                model="openai/gpt-4o-mini",
                api_key="sk-or-mock-key-1234",
            ),
        )
        res_or = await llm_executor.test_provider_connection(company_id, {"provider_kind": "openrouter"})
        assert res_or["ok"] is True
        assert seen[-1]["x_title"] == "Eldrion Command Center"

        # 3. Anthropic headers + secret redaction on error
        await orch_settings.save(
            company_id,
            orch_schemas.SettingsUpdate(
                mode="model",
                base_url="https://api.anthropic.com/v1",
                model="claude-3-5-sonnet-latest",
                api_key="sk-ant-SECRET-TOKEN-999",
            ),
        )
        res_ant = await llm_executor.test_provider_connection(
            company_id, {"provider_kind": "anthropic_compatible"}
        )
        assert res_ant["ok"] is False
        assert seen[-1]["url"].endswith("/messages")
        assert seen[-1]["x_api"] == "sk-ant-SECRET-TOKEN-999"
        assert "sk-ant-SECRET-TOKEN-999" not in json.dumps(res_ant)
    finally:
        llm_executor.set_transport_override(None)


async def test_email_oauth_csrf_refresh_sync_and_approval_gated_send(client, monkeypatch) -> None:
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))
    await client.post(f"/api/workspaces/{company_id}/activate")

    monkeypatch.setenv("GMAIL_CLIENT_ID", "gmail-cid-test")
    monkeypatch.setenv("GMAIL_CLIENT_SECRET", "gmail-csec-SUPERSECRET")
    monkeypatch.setenv("MICROSOFT_CLIENT_ID", "ms-cid-test")
    monkeypatch.setenv("MICROSOFT_CLIENT_SECRET", "ms-csec-SUPERSECRET")

    refresh_called = 0
    gmail_sent = 0
    graph_sent = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal refresh_called, gmail_sent, graph_sent
        url = str(req.url)
        if url == email_providers.GMAIL_TOKEN_URL:
            body = req.content.decode("utf-8")
            if "grant_type=refresh_token" in body:
                refresh_called += 1
                return httpx.Response(200, json={"access_token": "gmail-refreshed-tok", "expires_in": 3600})
            return httpx.Response(
                200,
                json={
                    "access_token": "gmail-access-tok",
                    "refresh_token": "gmail-refresh-tok",
                    "expires_in": 3600,
                    "scope": "gmail.readonly gmail.compose",
                },
            )
        if url.startswith(f"{email_providers.GMAIL_API_BASE}/users/me/messages/send"):
            gmail_sent += 1
            return httpx.Response(200, json={"id": "gm_msg_sent_1"})
        if url.startswith(f"{email_providers.GMAIL_API_BASE}/users/me/messages"):
            if req.headers.get("authorization") == "Bearer gmail-expired":
                return httpx.Response(401, json={"error": "expired"})
            if url.endswith("/messages/m1"):
                return httpx.Response(
                    200,
                    json={
                        "id": "m1",
                        "threadId": "t1",
                        "snippet": "Can we discuss a pilot next week?",
                        "payload": {
                            "headers": [
                                {"name": "From", "value": "buyer@acme.test"},
                                {"name": "To", "value": "hello@eldrion.test"},
                                {"name": "Subject", "value": "Pilot request"},
                            ]
                        },
                    },
                )
            return httpx.Response(200, json={"messages": [{"id": "m1"}]})
        if url == email_providers.GRAPH_TOKEN_URL:
            return httpx.Response(
                200,
                json={"access_token": "ms-access-tok", "refresh_token": "ms-refresh-tok", "expires_in": 3600},
            )
        if url == f"{email_providers.GRAPH_API_BASE}/me/sendMail":
            graph_sent += 1
            return httpx.Response(202, headers={"request-id": "graph_req_1"})
        return httpx.Response(404)

    email_providers.set_transport_override(httpx.MockTransport(handler))
    try:
        # Unsafe redirect_uri rejected before creating OAuth state.
        bad_redir = await client.get(
            "/api/email/oauth/gmail/authorize",
            params={"redirect_uri": "javascript:alert(1)", "address_hint": "hello@eldrion.test"},
        )
        assert bad_redir.status_code == 400

        # 1. Start OAuth & validate single-use CSRF state + cross-tenant rejection!
        auth = (
            await client.get(
                "/api/email/oauth/gmail/authorize",
                params={"redirect_uri": "https://app.eldrion.example/email", "address_hint": "hello@eldrion.test"},
            )
        ).json()
        state = parse_qs(urlparse(auth["authorization_url"]).query)["state"][0]

        # Personal workspace cannot consume Company's OAuth state!
        await client.post(f"/api/workspaces/{personal_id}/activate")
        bad_cross = await client.post(
            "/api/email/oauth/gmail/callback",
            json={"code": "auth-code-1", "state": state},
        )
        assert bad_cross.status_code == 403

        # Switch back to Company -> concurrent callbacks: EXACTLY ONE succeeds (atomic DELETE ... RETURNING)!
        await client.post(f"/api/workspaces/{company_id}/activate")
        r1, r2 = await asyncio.gather(
            client.post("/api/email/oauth/gmail/callback", json={"code": "auth-code-1", "state": state}),
            client.post("/api/email/oauth/gmail/callback", json={"code": "auth-code-1", "state": state}),
        )
        statuses = sorted([r1.status_code, r2.status_code])
        assert statuses == [201, 403]
        connected = r1 if r1.status_code == 201 else r2
        acc = connected.json()
        assert acc["has_credentials"] is True
        assert "gmail-refresh-tok" not in connected.text
        assert "gmail-access-tok" not in connected.text

        replay = await client.post(
            "/api/email/oauth/gmail/callback",
            json={"code": "auth-code-1", "state": state},
        )
        assert replay.status_code == 403

        # Expired OAuth state with matching tenant, provider, AND user_id must hit the expiry branch specifically!
        me = (await client.get("/api/me")).json()
        real_user_id = str(me["user"]["id"])
        exp_state = "expired_state_token_123456789"
        await secrets.put_secret(
            company_id,
            email_providers._state_secret_key(email_providers._hash_state(exp_state)),
            json.dumps(
                {
                    "provider": "gmail",
                    "tenant_id": str(company_id),
                    "user_id": real_user_id,
                    "redirect_uri": "https://app.eldrion.example/email",
                    "address_hint": "exp@eldrion.test",
                    "state": exp_state,
                    "expires_at": (datetime.now(UTC) - timedelta(seconds=660)).isoformat(),
                }
            ),
        )
        exp_res = await client.post(
            "/api/email/oauth/gmail/callback",
            json={"code": "late-code", "state": exp_state},
        )
        assert exp_res.status_code == 403
        assert exp_res.json().get("error", {}).get("code") == "invalid_oauth_state"
        assert "expired" in exp_res.json().get("error", {}).get("message", "").lower()

        # 2. Force expired access token -> verify automatic 401 refresh + sync idempotency!
        secret_key = await db.fetchval("SELECT oauth_secret_key FROM email_accounts WHERE id = $1", UUID(acc["id"]))
        await secrets.put_secret(
            company_id,
            secret_key,
            json.dumps(
                {
                    "access_token": "gmail-expired",
                    "refresh_token": "gmail-refresh-tok",
                    "expires_at": (datetime.now(UTC) + timedelta(minutes=10)).isoformat(),
                }
            ),
        )
        sync1 = (await client.post(f"/api/email/accounts/{acc['id']}/sync")).json()
        sync2 = (await client.post(f"/api/email/accounts/{acc['id']}/sync")).json()
        assert sync1["synced"] == 1
        assert sync2["synced"] == 0 and sync2["skipped_duplicates"] == 1
        assert refresh_called == 1

        # 3. Draft send strictly requires approval, then sends via Gmail mock exactly once!
        draft = (
            await client.post(
                "/api/email/drafts",
                json={"account_id": acc["id"], "recipient": "buyer@acme.test", "subject": "Re: Pilot request"},
            )
        ).json()
        assert (await client.post(f"/api/email/drafts/{draft['id']}/send")).status_code == 403
        sub = (await client.post(f"/api/email/drafts/{draft['id']}/submit-approval")).json()
        await db.execute("UPDATE approvals SET status = 'approved' WHERE id = $1", UUID(sub["approval_id"]))
        sent1 = (await client.post(f"/api/email/drafts/{draft['id']}/send")).json()
        sent2 = (await client.post(f"/api/email/drafts/{draft['id']}/send")).json()
        assert sent1["sent"] is True and sent1["transport"] == "gmail_api"
        assert "sending_secret_key" not in sent1
        assert sent2.get("duplicate_prevented") is True
        assert "sending_secret_key" not in sent2
        assert gmail_sent == 1

        # 4. Microsoft Graph send after approval
        ms_auth = (
            await client.get(
                "/api/email/oauth/outlook/authorize",
                params={"redirect_uri": "https://app.eldrion.example/email", "address_hint": "ops@eldrion.test"},
            )
        ).json()
        ms_state = parse_qs(urlparse(ms_auth["authorization_url"]).query)["state"][0]
        ms_acc = (
            await client.post("/api/email/oauth/outlook/callback", json={"code": "ms-code", "state": ms_state})
        ).json()
        ms_draft = (
            await client.post(
                "/api/email/drafts",
                json={"account_id": ms_acc["id"], "recipient": "partner@acme.test", "subject": "Hello"},
            )
        ).json()
        ms_sub = (await client.post(f"/api/email/drafts/{ms_draft['id']}/submit-approval")).json()
        await db.execute("UPDATE approvals SET status = 'approved' WHERE id = $1", UUID(ms_sub["approval_id"]))
        ms_sent = (await client.post(f"/api/email/drafts/{ms_draft['id']}/send")).json()
        assert ms_sent["sent"] is True and ms_sent["transport"] == "microsoft_graph"
        assert graph_sent == 1
    finally:
        email_providers.set_transport_override(None)


async def test_engineering_github_and_vercel_adapters_and_isolation(client, monkeypatch) -> None:
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # Personal workspace blocked from engineering integrations!
    await client.post(f"/api/workspaces/{personal_id}/activate")
    assert (
        await client.get("/api/engineering/integrations/github/repo", params={"owner": "athiops", "repo": "eldrion"})
    ).status_code == 403

    await client.post(f"/api/workspaces/{company_id}/activate")
    # Invalid path-traversal repository identifiers rejected!
    bad_gh = await client.get(
        "/api/engineering/integrations/github/repo",
        params={"owner": "athiops", "repo": "..bad"},
    )
    assert bad_gh.status_code == 400

    # Unconfigured returns honest blocked_unconfigured with missing env var names!
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_TOKEN", raising=False)
    gh_unconf = (
        await client.get("/api/engineering/integrations/github/repo", params={"owner": "athiops", "repo": "eldrion"})
    ).json()
    assert gh_unconf["status"] == "blocked_unconfigured"
    assert "GITHUB_TOKEN" in gh_unconf["missing"]

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if url.endswith("/repos/athiops/eldrion"):
            return httpx.Response(
                200,
                json={
                    "full_name": "athiops/eldrion",
                    "default_branch": "main",
                    "private": True,
                    "open_issues_count": 2,
                },
            )
        if "/branches" in url:
            return httpx.Response(200, json=[{"name": "main"}])
        if "/pulls" in url:
            return httpx.Response(200, json=[{"number": 42, "title": "Update deps", "state": "open"}])
        if "/releases" in url:
            return httpx.Response(200, json=[{"tag_name": "v0.1.0", "name": "Initial"}])
        if "/v9/projects/" in url:
            return httpx.Response(200, json={"id": "prj_123", "name": "eldrion-web", "framework": "nextjs"})
        if "/v6/deployments" in url:
            return httpx.Response(
                200,
                json={"deployments": [{"uid": "dpl_1", "url": "eldrion.vercel.app", "state": "READY"}]},
            )
        return httpx.Response(404)

    eng_providers.set_transport_override(httpx.MockTransport(handler))
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_mock_SECRET_123")
    monkeypatch.setenv("VERCEL_TOKEN", "vcl_mock_SECRET_123")
    try:
        gh = (
            await client.get(
                "/api/engineering/integrations/github/repo",
                params={"owner": "athiops", "repo": "eldrion"},
            )
        ).json()
        assert gh["status"] == "ok"
        assert gh["repository"]["default_branch"] == "main"
        assert gh["open_pull_requests"][0]["number"] == 42
        assert "ghp_mock_SECRET_123" not in json.dumps(gh)

        vc = (
            await client.get("/api/engineering/integrations/vercel/deployments", params={"project_id": "prj_123"})
        ).json()
        assert vc["status"] == "ok"
        assert vc["deployments"][0]["state"] == "READY"
        assert "vcl_mock_SECRET_123" not in json.dumps(vc)

        # Ensure ops-readiness never leaks tokens while showing configured state.
        ops_raw = (await client.get("/api/ops-readiness")).text
        assert "ghp_mock_SECRET_123" not in ops_raw
        assert "vcl_mock_SECRET_123" not in ops_raw
        ops = json.loads(ops_raw)
        assert ops["engineering"]["github"] == "configured"
        assert ops["engineering"]["vercel"] == "configured"
        assert os.environ.get("GITHUB_TOKEN") == "ghp_mock_SECRET_123"
    finally:
        eng_providers.set_transport_override(None)
