"""Business logic for Eldrion Product Engineering & Innovation.

Reuses `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives`,
`exec_decisions` (mandatory founder approval for production deployments), `work_projects`,
`growth_pipeline_items`, and `activity_log`. Never claims a product is complete without
verified test and security evidence.
"""

from __future__ import annotations

import os
from typing import Any
from uuid import UUID

from asyncpg import CheckViolationError, ForeignKeyViolationError, UniqueViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.executives import service as exec_service
from demarly.ids import new_public_id

from .catalog import PE_DEPARTMENT_NAME, PE_DEPARTMENT_SLUG, PE_SPECIALISTS


def integration_status() -> dict[str, Any]:
    """Honest status of external engineering/deployment integrations."""
    github_set = bool(os.environ.get("GITHUB_TOKEN"))
    vercel_set = bool(os.environ.get("VERCEL_TOKEN"))
    return {
        "github": "configured" if github_set else "blocked_unconfigured",
        "vercel": "configured" if vercel_set else "blocked_unconfigured",
        "github_missing": [] if github_set else ["GITHUB_TOKEN"],
        "vercel_missing": [] if vercel_set else ["VERCEL_TOKEN"],
    }


async def bootstrap_engineering_workforce(tenant_id: UUID, user_id: UUID) -> dict[str, Any]:
    """Idempotently create Product Engineering & Innovation department and 9 specialist agents."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    cto_id = await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cto'",
        tenant_id,
    )
    dept_id = await db.fetchval(
        """
        INSERT INTO dept_departments (tenant_id, slug, name, description, owner_executive_id)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (tenant_id, slug) DO UPDATE SET name = EXCLUDED.name
        RETURNING id
        """,
        tenant_id,
        PE_DEPARTMENT_SLUG,
        PE_DEPARTMENT_NAME,
        "Multi-product strategy, architecture, engineering, AI/ML, QA, AppSec, DevOps, and docs.",
        cto_id,
    )
    seeded: list[dict[str, Any]] = []
    for spec in PE_SPECIALISTS:
        agent_id = await db.fetchval(
            "SELECT id FROM agents WHERE tenant_id = $1 AND lower(name) = lower($2) AND archived_at IS NULL LIMIT 1",
            tenant_id,
            spec["name"],
        )
        if agent_id is None:
            agent_id = await db.fetchval(
                """
                INSERT INTO agents (tenant_id, public_id, name, title, capabilities, adapter_type, status)
                VALUES ($1, $2, $3, $4, $5, 'mailbox', 'offline')
                RETURNING id
                """,
                tenant_id,
                new_public_id("agt"),
                spec["name"],
                spec["title"],
                spec["capabilities"],
            )
        await exec_service.assign_agent_to_department(
            tenant_id,
            user_id,
            dept_id,
            agent_id=agent_id,
            role_label=spec["title"],
            allowed_scopes=list(spec["allowed_scopes"]),
        )
        seeded.append({"agent_id": str(agent_id), "name": spec["name"], "reports_role": spec["reports_role"]})
    return {"department_id": str(dept_id), "department_name": PE_DEPARTMENT_NAME, "specialists": seeded}


async def list_products(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT p.*, e.display_name AS owner_name, e.role_key AS owner_role,
               (SELECT count(*) FROM pe_artifacts a WHERE a.tenant_id = p.tenant_id AND a.product_id = p.id)::int
                   AS artifact_count,
               (SELECT count(*) FROM pe_issues i
                WHERE i.tenant_id = p.tenant_id AND i.product_id = p.id AND i.status = 'open')::int
                   AS open_issues,
               (SELECT count(*) FROM pe_releases r WHERE r.tenant_id = p.tenant_id AND r.product_id = p.id)::int
                   AS release_count
        FROM pe_products p
        LEFT JOIN exec_executives e ON e.tenant_id = p.tenant_id AND e.id = p.owner_executive_id
        WHERE p.tenant_id = $1
        ORDER BY p.created_at DESC
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def create_product(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    owner_exec = data.get("owner_executive_id") or await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cpo'",
        tenant_id,
    )
    try:
        row = await db.fetchrow(
            """
            INSERT INTO pe_products (
                tenant_id, public_id, name, summary, target_users, problem_statement,
                mvp_scope, repo_url, branch_name, owner_executive_id, work_project_id,
                growth_pipeline_item_id, created_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
            RETURNING *
            """,
            tenant_id,
            new_public_id("prd"),
            data["name"].strip(),
            data.get("summary", ""),
            data.get("target_users", ""),
            data.get("problem_statement", ""),
            data.get("mvp_scope", ""),
            data.get("repo_url", ""),
            data.get("branch_name", ""),
            owner_exec,
            data.get("work_project_id"),
            data.get("growth_pipeline_item_id"),
            user_id,
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced executive, project, or pipeline item not found.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="pe.product.created",
        entity_type="product",
        entity_id=row["id"],
        details={"name": row["name"]},
    )
    return dict(row)


async def promote_opportunity_to_product(
    tenant_id: UUID, user_id: UUID, pipeline_item_id: UUID, *, name: str | None = None
) -> dict[str, Any]:
    """Cross-department Workflow A: validated market opportunity -> product idea."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    opp = await db.fetchrow(
        "SELECT * FROM growth_pipeline_items WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        pipeline_item_id,
    )
    if opp is None:
        raise NotFound("Growth pipeline item not found.")
    return await create_product(
        tenant_id,
        user_id,
        {
            "name": (name or opp["title"]).strip()[:200],
            "summary": f"Promoted from market opportunity: {opp['evidence_summary'][:500]}",
            "problem_statement": opp["recommended_next_action"],
            "growth_pipeline_item_id": pipeline_item_id,
        },
    )


async def update_product(tenant_id: UUID, user_id: UUID, product_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    if patch.get("lifecycle_stage") == "release":
        has_passing_rel = await db.fetchval(
            """
            SELECT 1 FROM pe_releases
            WHERE tenant_id = $1 AND product_id = $2
              AND tests_passed = true AND security_reviewed = true
            LIMIT 1
            """,
            tenant_id,
            product_id,
        )
        if not has_passing_rel:
            raise BadRequest(
                "Cannot enter release stage without a release candidate passing tests and security review."
            )
    sets, args = [], [tenant_id, product_id]
    for col in ("lifecycle_stage", "health_status", "summary", "mvp_scope", "repo_url", "branch_name"):
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow("SELECT * FROM pe_products WHERE tenant_id = $1 AND id = $2", tenant_id, product_id)
    else:
        row = await db.fetchrow(
            f"UPDATE pe_products SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Product not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="pe.product.updated",
        entity_type="product",
        entity_id=product_id,
        details={"stage": row["lifecycle_stage"], "health": row["health_status"]},
    )
    return dict(row)


async def list_artifacts(tenant_id: UUID, product_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            "SELECT * FROM pe_artifacts WHERE tenant_id = $1 AND product_id = $2 ORDER BY created_at DESC",
            tenant_id,
            product_id,
        )
    ]


async def create_artifact(
    tenant_id: UUID, user_id: UUID, product_id: UUID, data: dict[str, Any]
) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    ver = int(
        await db.fetchval(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM pe_artifacts "
            "WHERE tenant_id = $1 AND product_id = $2 AND kind = $3",
            tenant_id,
            product_id,
            data["kind"],
        )
    )
    try:
        row = await db.fetchrow(
            """
            INSERT INTO pe_artifacts (
                tenant_id, product_id, kind, version, title, body_markdown, evidence_ref, status, created_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING *
            """,
            tenant_id,
            product_id,
            data["kind"],
            ver,
            data["title"].strip(),
            data.get("body_markdown", ""),
            data.get("evidence_ref", ""),
            data.get("status", "draft"),
            user_id,
        )
    except ForeignKeyViolationError as exc:
        raise NotFound("Product not found.") from exc
    return dict(row)


async def list_issues(tenant_id: UUID, product_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            "SELECT * FROM pe_issues WHERE tenant_id = $1 AND product_id = $2 ORDER BY created_at DESC",
            tenant_id,
            product_id,
        )
    ]


async def create_issue(tenant_id: UUID, product_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    try:
        row = await db.fetchrow(
            """
            INSERT INTO pe_issues (
                tenant_id, product_id, kind, severity, title, description, evidence_ref, linked_task_id
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            RETURNING *
            """,
            tenant_id,
            product_id,
            data["kind"],
            data["severity"],
            data["title"].strip(),
            data.get("description", ""),
            data.get("evidence_ref", ""),
            data.get("linked_task_id"),
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Product or linked task not found.") from exc
    return dict(row)


async def update_issue(tenant_id: UUID, issue_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    sets, args = [], [tenant_id, issue_id]
    for col in ("status", "severity", "evidence_ref"):
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow("SELECT * FROM pe_issues WHERE tenant_id = $1 AND id = $2", tenant_id, issue_id)
    else:
        row = await db.fetchrow(
            f"UPDATE pe_issues SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Issue not found.")
    return dict(row)


async def list_releases(tenant_id: UUID, product_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            """
            SELECT r.*, d.status AS decision_status
            FROM pe_releases r
            LEFT JOIN exec_decisions d ON d.tenant_id = r.tenant_id AND d.id = r.decision_id
            WHERE r.tenant_id = $1 AND r.product_id = $2
            ORDER BY r.created_at DESC
            """,
            tenant_id,
            product_id,
        )
    ]


async def create_release(tenant_id: UUID, product_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    try:
        row = await db.fetchrow(
            """
            INSERT INTO pe_releases (
                tenant_id, product_id, version, branch_name, commit_sha, changelog_markdown,
                tests_passed, test_evidence_ref, security_reviewed, security_ref
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            RETURNING *
            """,
            tenant_id,
            product_id,
            data["version"].strip(),
            data.get("branch_name", ""),
            data.get("commit_sha", ""),
            data.get("changelog_markdown", ""),
            bool(data.get("tests_passed", False)),
            data.get("test_evidence_ref", ""),
            bool(data.get("security_reviewed", False)),
            data.get("security_ref", ""),
        )
    except UniqueViolationError as exc:
        raise Conflict(f"Release version {data['version']} already exists.") from exc
    except ForeignKeyViolationError as exc:
        raise NotFound("Product not found.") from exc
    return dict(row)


async def update_release(tenant_id: UUID, release_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    sets, args = [], [tenant_id, release_id]
    for col in ("tests_passed", "test_evidence_ref", "security_reviewed", "security_ref", "commit_sha"):
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow("SELECT * FROM pe_releases WHERE tenant_id = $1 AND id = $2", tenant_id, release_id)
    else:
        row = await db.fetchrow(
            f"UPDATE pe_releases SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Release not found.")
    return dict(row)


async def submit_release_for_approval(tenant_id: UUID, user_id: UUID, release_id: UUID) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    rel = await db.fetchrow("SELECT * FROM pe_releases WHERE tenant_id = $1 AND id = $2", tenant_id, release_id)
    if rel is None:
        raise NotFound("Release not found.")
    if not rel["tests_passed"] or not rel["security_reviewed"]:
        raise BadRequest(
            "Release candidate must pass automated tests and security review before approval submission."
        )
    if rel["decision_id"] is not None:
        return dict(rel)
    cto_id = await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cto'", tenant_id
    )
    dec = await exec_service.create_decision(
        tenant_id,
        user_id,
        {
            "requesting_executive_id": cto_id,
            "category": "publishing",
            "title": f"Approve production release {rel['version']}",
            "summary": rel["changelog_markdown"][:1000] or f"Commit {rel['commit_sha']}",
            "justification": f"Tests: {rel['test_evidence_ref']}; Security: {rel['security_ref']}",
            "evidence_refs": [rel["test_evidence_ref"], rel["security_ref"]],
            "assumptions": [],
            "expected_benefits": "Ship verified release to production.",
            "risks": "Production deployment impact.",
            "conflicting_positions": [],
            "required_action": "Approve or reject production deployment.",
            "requires_founder_approval": True,
        },
    )
    updated = await db.fetchrow(
        "UPDATE pe_releases SET status = 'pending_approval', decision_id = $3 "
        "WHERE tenant_id = $1 AND id = $2 RETURNING *",
        tenant_id,
        release_id,
        dec["id"],
    )
    return dict(updated)


async def deploy_release(
    tenant_id: UUID,
    user_id: UUID,
    release_id: UUID,
    *,
    confirm_manual_deploy: bool = False,
    deployment_url: str = "",
    evidence_ref: str = "",
) -> dict[str, Any]:
    """Enforce test, security, AND founder-approval gates before marking release deployed.

    Never fabricates an external GitHub/Vercel deployment. Without live deploy transport,
    either returns `deployed=False` with `status='approved_awaiting_deploy'`, or requires
    explicit `confirm_manual_deploy=True` recorded in the audit log.
    """
    await exec_service._require_company_tenant(tenant_id)
    rel = await db.fetchrow("SELECT * FROM pe_releases WHERE tenant_id = $1 AND id = $2", tenant_id, release_id)
    if rel is None:
        raise NotFound("Release not found.")
    if not rel["tests_passed"] or not rel["security_reviewed"]:
        raise BadRequest("Cannot deploy untested or unreviewed code.")
    if rel["decision_id"] is None:
        raise Forbidden(
            "Production deployment requires explicit founder approval.",
            code="founder_approval_required",
        )
    dec_status = await db.fetchval(
        "SELECT status FROM exec_decisions WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        rel["decision_id"],
    )
    if dec_status != "approved":
        raise Forbidden(
            f"Founder deployment approval not granted (status: {dec_status}).",
            code="founder_approval_required",
        )
    external = integration_status()
    if not confirm_manual_deploy:
        ext_state = (
            "transport_not_implemented"
            if external["github"] == "configured" or external["vercel"] == "configured"
            else "blocked_unconfigured"
        )
        return {
            **dict(rel),
            "deployed": False,
            "status": "approved_awaiting_deploy",
            "external_deploy_status": ext_state,
            "external_deploy": external,
            "message": (
                "Founder approved this release, but no live GitHub/Vercel deploy transport ran. "
                "Deploy via your authorized infrastructure and re-submit with confirm_manual_deploy=true "
                "and deployment evidence to record it as deployed."
            ),
        }
    try:
        updated = await db.fetchrow(
            """
            UPDATE pe_releases
            SET status = 'deployed', approved_by = $3, deployed_at = now()
            WHERE tenant_id = $1 AND id = $2
            RETURNING *
            """,
            tenant_id,
            release_id,
            user_id,
        )
    except CheckViolationError as exc:
        raise BadRequest("Release deploy gate check failed.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="pe.release.deployed",
        entity_type="release",
        entity_id=release_id,
        details={
            "version": rel["version"],
            "commit_sha": rel["commit_sha"],
            "deployment_mode": "manual_founder_confirmed",
            "deployment_url": deployment_url.strip()[:500],
            "evidence_ref": evidence_ref.strip()[:500],
        },
    )
    return {
        **dict(updated),
        "deployed": True,
        "deployment_mode": "manual_founder_confirmed",
        "external_deploy": external,
    }
