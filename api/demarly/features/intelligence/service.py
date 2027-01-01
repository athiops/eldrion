"""Tenant-scoped Intelligence Core: memories, provenance, explicit shares, and context assembly.

Reuses Demarly's existing `knowledge.service.search` for `kb_records`, `activity.log_activity`
for auditability, and `safety.wrap_untrusted` for prompt-injection defense.
"""

from __future__ import annotations

from collections import Counter
from typing import Any
from uuid import UUID

from asyncpg import ForeignKeyViolationError, UniqueViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.knowledge import service as kb_service
from demarly.ids import new_public_id
from demarly.safety import sanitize_inline, wrap_untrusted

_PROVENANCE_VERIFIED = {"verified", "approved_decision"}


def _clean_tags(tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in tags:
        val = raw.strip().lower()[:40]
        if val and val not in cleaned:
            cleaned.append(val)
    return cleaned[:20]


async def _tenant_info(tenant_id: UUID) -> dict[str, Any]:
    row = await db.fetchrow(
        "SELECT id, organization_id, kind, name, owner_user_id FROM tenants WHERE id = $1",
        tenant_id,
    )
    if row is None:
        raise NotFound("Workspace not found.")
    return dict(row)


# ---------------------------------------------------------------------------------------------
# Memories (scope always derived from owning tenant's kind — never client-trusted)
# ---------------------------------------------------------------------------------------------


async def list_memories(tenant_id: UUID, *, limit: int = 100) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT * FROM intel_memories
        WHERE tenant_id = $1 AND archived_at IS NULL
        ORDER BY created_at DESC
        LIMIT $2
        """,
        tenant_id,
        limit,
    )
    return [dict(r) for r in rows]


async def get_memory(tenant_id: UUID, memory_id: UUID) -> dict[str, Any]:
    row = await db.fetchrow(
        "SELECT * FROM intel_memories WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL",
        tenant_id,
        memory_id,
    )
    if row is None:
        raise NotFound("Memory not found.")
    return dict(row)


async def create_memory(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    tenant = await _tenant_info(tenant_id)
    provenance = data["provenance"]
    verified_by = user_id if provenance in _PROVENANCE_VERIFIED else None
    try:
        row = await db.fetchrow(
            """
            INSERT INTO intel_memories (
                tenant_id, public_id, scope, provenance, confidence, title, body, tags,
                source_page_id, source_task_id, source_ref, created_by_type, created_by_id,
                verified_by, verified_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8,
                $9, $10, $11, 'user', $12,
                $13, CASE WHEN $13::uuid IS NOT NULL THEN now() END
            )
            RETURNING *
            """,
            tenant_id,
            new_public_id("mem"),
            tenant["kind"],
            provenance,
            data.get("confidence"),
            data["title"].strip(),
            data["body"].strip(),
            _clean_tags(data.get("tags") or []),
            data.get("source_page_id"),
            data.get("source_task_id"),
            data.get("source_ref"),
            user_id,
            verified_by,
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced page or task does not exist in this workspace.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="intel.memory.created",
        entity_type="memory",
        entity_id=row["id"],
        details={"title": row["title"], "scope": row["scope"], "provenance": row["provenance"]},
    )
    return dict(row)


async def update_memory(tenant_id: UUID, user_id: UUID, memory_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    allowed = ("title", "body", "provenance", "confidence", "tags", "source_ref")
    sets, args = [], [tenant_id, memory_id]
    for col in allowed:
        if col not in patch:
            continue
        val = patch[col]
        if col in ("title", "body") and val is not None:
            val = val.strip()
        elif col == "tags" and val is not None:
            val = _clean_tags(val)
        args.append(val)
        sets.append(f"{col} = ${len(args)}")
    if "provenance" in patch and patch["provenance"] is not None:
        if patch["provenance"] in _PROVENANCE_VERIFIED:
            args.append(user_id)
            sets.append(f"verified_by = ${len(args)}, verified_at = now()")
        else:
            sets.append("verified_by = NULL, verified_at = NULL")
    if not sets:
        return await get_memory(tenant_id, memory_id)
    row = await db.fetchrow(
        f"""
        UPDATE intel_memories SET {', '.join(sets)}
        WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL
        RETURNING *
        """,
        *args,
    )
    if row is None:
        raise NotFound("Memory not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="intel.memory.updated",
        entity_type="memory",
        entity_id=memory_id,
        details={"provenance": row["provenance"]},
    )
    return dict(row)


async def delete_memory(tenant_id: UUID, user_id: UUID, memory_id: UUID) -> None:
    deleted = await db.execute_count(
        "UPDATE intel_memories SET archived_at = now() WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL",
        tenant_id,
        memory_id,
    )
    if deleted == 0:
        raise NotFound("Memory not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="intel.memory.archived",
        entity_type="memory",
        entity_id=memory_id,
    )


# ---------------------------------------------------------------------------------------------
# Provenance tagging on existing kb_pages
# ---------------------------------------------------------------------------------------------


async def set_page_provenance(
    tenant_id: UUID,
    user_id: UUID,
    page_id: UUID,
    *,
    provenance: str,
    confidence: str | None = None,
    source_ref: str | None = None,
) -> dict[str, Any]:
    verified_by = user_id if provenance in _PROVENANCE_VERIFIED else None
    row = await db.fetchrow(
        """
        UPDATE kb_pages
        SET provenance = $3,
            confidence = $4,
            source_ref = $5,
            verified_by = $6,
            verified_at = CASE WHEN $6::uuid IS NOT NULL THEN now() ELSE NULL END
        WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL
        RETURNING id, public_id, title, provenance, confidence, source_ref, verified_by, verified_at
        """,
        tenant_id,
        page_id,
        provenance,
        confidence,
        source_ref,
        verified_by,
    )
    if row is None:
        raise NotFound("Knowledge page not found in this workspace.")
    await db.execute(
        "UPDATE kb_records SET provenance = $3, source_ref = $4 WHERE tenant_id = $1 AND page_id = $2",
        tenant_id,
        page_id,
        provenance,
        source_ref,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="intel.page.provenance_updated",
        entity_type="kb_page",
        entity_id=page_id,
        details={"provenance": provenance, "confidence": confidence},
    )
    return dict(row)


# ---------------------------------------------------------------------------------------------
# Explicit read-only cross-workspace sharing
# ---------------------------------------------------------------------------------------------


async def create_share(
    source_tenant_id: UUID,
    user_id: UUID,
    *,
    target_tenant_id: UUID,
    resource_type: str,
    resource_id: UUID,
    reason: str = "",
    expires_at=None,
) -> dict[str, Any]:
    if source_tenant_id == target_tenant_id:
        raise BadRequest("Cannot share a resource with its own workspace.")
    source = await _tenant_info(source_tenant_id)
    target = await _tenant_info(target_tenant_id)
    if source["organization_id"] is None or source["organization_id"] != target["organization_id"]:
        raise Forbidden("Cross-organization sharing is not allowed.", code="cross_org_share_denied")
    # Strict founder/owner gate: user must own source workspace AND belong to target workspace.
    if source["owner_user_id"] != user_id:
        raise Forbidden("Only the workspace owner can share items outward.", code="share_owner_required")
    target_access = await db.fetchval(
        """
        SELECT 1 FROM workspace_memberships m
        JOIN tenants t ON t.id = m.tenant_id
        WHERE m.tenant_id = $1 AND m.user_id = $2 AND m.status = 'active'
          AND (t.kind <> 'personal' OR t.owner_user_id = $2)
        """,
        target_tenant_id,
        user_id,
    )
    if target_access is None:
        raise Forbidden("You do not have access to the target workspace.", code="target_workspace_forbidden")

    if resource_type == "kb_page":
        title = await db.fetchval(
            "SELECT title FROM kb_pages WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL",
            source_tenant_id,
            resource_id,
        )
    else:
        title = await db.fetchval(
            "SELECT title FROM intel_memories WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL",
            source_tenant_id,
            resource_id,
        )
    if title is None:
        raise NotFound("Resource not found in the active workspace.")

    try:
        row = await db.fetchrow(
            """
            INSERT INTO intel_resource_shares (
                organization_id, source_tenant_id, target_tenant_id,
                resource_type, resource_id, mode, granted_by, reason, expires_at
            )
            VALUES ($1, $2, $3, $4, $5, 'read', $6, $7, $8)
            RETURNING *
            """,
            source["organization_id"],
            source_tenant_id,
            target_tenant_id,
            resource_type,
            resource_id,
            user_id,
            reason.strip(),
            expires_at,
        )
    except UniqueViolationError as exc:
        raise Conflict("An active share already exists for this resource and target workspace.") from exc

    details = {
        "share_id": str(row["id"]),
        "resource_type": resource_type,
        "resource_id": str(resource_id),
        "title": title,
        "source_kind": source["kind"],
        "target_kind": target["kind"],
    }
    await log_activity(
        source_tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="intel.share.created",
        entity_type="share",
        entity_id=row["id"],
        details=details,
    )
    await log_activity(
        target_tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="intel.share.received",
        entity_type="share",
        entity_id=row["id"],
        details=details,
    )
    return {
        **dict(row),
        "source_tenant_name": source["name"],
        "source_tenant_kind": source["kind"],
        "target_tenant_name": target["name"],
        "target_tenant_kind": target["kind"],
        "resource_title": title,
        "direction": "outbound",
    }


async def list_shares(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT s.*,
               st.name AS source_tenant_name, st.kind AS source_tenant_kind,
               tt.name AS target_tenant_name, tt.kind AS target_tenant_kind,
               COALESCE(
                   CASE WHEN s.resource_type = 'kb_page' THEN p.title ELSE m.title END,
                   '(archived or removed)'
               ) AS resource_title,
               CASE WHEN s.source_tenant_id = $1 THEN 'outbound' ELSE 'inbound' END AS direction
        FROM intel_resource_shares s
        JOIN tenants st ON st.id = s.source_tenant_id
        JOIN tenants tt ON tt.id = s.target_tenant_id
        LEFT JOIN kb_pages p
          ON s.resource_type = 'kb_page' AND p.tenant_id = s.source_tenant_id AND p.id = s.resource_id
        LEFT JOIN intel_memories m
          ON s.resource_type = 'memory' AND m.tenant_id = s.source_tenant_id AND m.id = s.resource_id
        WHERE (s.source_tenant_id = $1 OR s.target_tenant_id = $1)
        ORDER BY (s.revoked_at IS NOT NULL), s.created_at DESC
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def revoke_share(tenant_id: UUID, user_id: UUID, share_id: UUID) -> None:
    row = await db.fetchrow(
        """
        UPDATE intel_resource_shares
        SET revoked_at = now()
        WHERE id = $1
          AND (source_tenant_id = $2 OR target_tenant_id = $2)
          AND revoked_at IS NULL
        RETURNING id, source_tenant_id, target_tenant_id, resource_type, resource_id
        """,
        share_id,
        tenant_id,
    )
    if row is None:
        raise NotFound("Active share not found in this workspace.")
    details = {
        "share_id": str(row["id"]),
        "resource_type": row["resource_type"],
        "resource_id": str(row["resource_id"]),
    }
    for tid in (row["source_tenant_id"], row["target_tenant_id"]):
        await log_activity(
            tid,
            actor_type="user",
            actor_id=user_id,
            action="intel.share.revoked",
            entity_type="share",
            entity_id=row["id"],
            details=details,
        )


# ---------------------------------------------------------------------------------------------
# Unified Scoped Search & Context Assembly
# ---------------------------------------------------------------------------------------------


async def scoped_search(
    tenant_id: UUID,
    query: str,
    *,
    limit: int = 8,
    include_shared: bool = False,
) -> list[dict[str, Any]]:
    clean_q = query.strip()
    if not clean_q:
        return []
    hits: list[dict[str, Any]] = []
    like_q = f"%{clean_q}%"

    # 1. Existing Demarly KB retrieval (strictly tenant_id-scoped)
    kb_hits = await kb_service.search(tenant_id, clean_q, limit=limit)
    if kb_hits:
        page_ids = list({h.page_id for h in kb_hits})
        meta_rows = await db.fetch(
            "SELECT id, provenance, source_ref FROM kb_pages WHERE tenant_id = $1 AND id = ANY($2::uuid[])",
            tenant_id,
            page_ids,
        )
        meta_by_page = {r["id"]: r for r in meta_rows}
        for h in kb_hits:
            meta = meta_by_page.get(h.page_id, {})
            hits.append(
                {
                    "source_type": "kb_record",
                    "resource_id": str(h.page_id),
                    "citation_id": h.citation_id,
                    "title": h.page_title,
                    "snippet": h.text[:800],
                    "provenance": meta.get("provenance", "user_provided"),
                    "source_ref": meta.get("source_ref"),
                    "shared": False,
                    "shared_from_kind": None,
                    "shared_from_name": None,
                }
            )

    # 2. Tenant-scoped memories (strictly tenant_id-scoped)
    mem_rows = await db.fetch(
        """
        SELECT id, public_id, title, body, provenance, source_ref
        FROM intel_memories
        WHERE tenant_id = $1
          AND archived_at IS NULL
          AND (
              tsv @@ websearch_to_tsquery('english', $2)
              OR title ILIKE $3
              OR body ILIKE $3
          )
        ORDER BY ts_rank_cd(tsv, websearch_to_tsquery('english', $2)) DESC, created_at DESC
        LIMIT $4
        """,
        tenant_id,
        clean_q,
        like_q,
        limit,
    )
    for m in mem_rows:
        hits.append(
            {
                "source_type": "memory",
                "resource_id": str(m["id"]),
                "citation_id": m["public_id"],
                "title": m["title"],
                "snippet": m["body"][:800],
                "provenance": m["provenance"],
                "source_ref": m["source_ref"],
                "shared": False,
                "shared_from_kind": None,
                "shared_from_name": None,
            }
        )

    # 3. Explicitly shared items (ONLY when requested AND active/unrevoked/unexpired)
    if include_shared:
        shared_pages = await db.fetch(
            """
            SELECT p.id, p.public_id, p.title, p.body, p.provenance, p.source_ref,
                   st.kind AS from_kind, st.name AS from_name
            FROM intel_resource_shares s
            JOIN tenants st ON st.id = s.source_tenant_id
            JOIN kb_pages p
              ON p.tenant_id = s.source_tenant_id AND p.id = s.resource_id AND p.archived_at IS NULL
            WHERE s.target_tenant_id = $1
              AND s.resource_type = 'kb_page'
              AND s.revoked_at IS NULL
              AND (s.expires_at IS NULL OR s.expires_at > now())
              AND (p.title ILIKE $2 OR p.body ILIKE $2)
            ORDER BY s.created_at DESC
            LIMIT $3
            """,
            tenant_id,
            like_q,
            limit,
        )
        for p in shared_pages:
            hits.append(
                {
                    "source_type": "shared_kb_page",
                    "resource_id": str(p["id"]),
                    "citation_id": p["public_id"],
                    "title": p["title"],
                    "snippet": p["body"][:800],
                    "provenance": p["provenance"],
                    "source_ref": p["source_ref"],
                    "shared": True,
                    "shared_from_kind": p["from_kind"],
                    "shared_from_name": p["from_name"],
                }
            )
        shared_mems = await db.fetch(
            """
            SELECT m.id, m.public_id, m.title, m.body, m.provenance, m.source_ref,
                   st.kind AS from_kind, st.name AS from_name
            FROM intel_resource_shares s
            JOIN tenants st ON st.id = s.source_tenant_id
            JOIN intel_memories m
              ON m.tenant_id = s.source_tenant_id AND m.id = s.resource_id AND m.archived_at IS NULL
            WHERE s.target_tenant_id = $1
              AND s.resource_type = 'memory'
              AND s.revoked_at IS NULL
              AND (s.expires_at IS NULL OR s.expires_at > now())
              AND (m.title ILIKE $2 OR m.body ILIKE $2)
            ORDER BY s.created_at DESC
            LIMIT $3
            """,
            tenant_id,
            like_q,
            limit,
        )
        for m in shared_mems:
            hits.append(
                {
                    "source_type": "shared_memory",
                    "resource_id": str(m["id"]),
                    "citation_id": m["public_id"],
                    "title": m["title"],
                    "snippet": m["body"][:800],
                    "provenance": m["provenance"],
                    "source_ref": m["source_ref"],
                    "shared": True,
                    "shared_from_kind": m["from_kind"],
                    "shared_from_name": m["from_name"],
                }
            )

    return hits[:limit]


def _safe_header_field(value: str | None, max_length: int = 160) -> str:
    """Clean header metadata and strip delimiter brackets so titles cannot spoof tags."""
    cleaned = sanitize_inline(value, max_length=max_length)
    return cleaned.replace("<", "(").replace(">", ")").replace("[", "(").replace("]", ")")


async def assemble_context(
    tenant_id: UUID,
    query: str,
    *,
    limit: int = 6,
    max_chars: int = 6000,
    include_shared: bool = False,
) -> dict[str, Any]:
    """Assemble bounded, provenance-tagged, prompt-safe context strictly for one workspace."""
    hits = await scoped_search(tenant_id, query, limit=limit, include_shared=include_shared)
    blocks: list[str] = []
    used = 0
    selected: list[dict[str, Any]] = []
    prov_counts: Counter[str] = Counter()

    for hit in hits:
        safe_title = _safe_header_field(hit["title"], max_length=160)
        cite = _safe_header_field(hit.get("citation_id") or hit["resource_id"], max_length=64)
        origin = f"shared_from:{hit['shared_from_kind']}" if hit["shared"] else hit["source_type"]
        header = f"[source={cite} | origin={origin} | provenance={hit['provenance']} | title={safe_title}]"
        wrapped_body = wrap_untrusted(hit["snippet"], tag="untrusted_source", max_length=1200)
        block = f"{header}\n{wrapped_body}"
        if used + len(block) > max_chars and selected:
            break
        blocks.append(block)
        selected.append(hit)
        prov_counts[hit["provenance"]] += 1
        used += len(block) + 2

    return {
        "tenant_id": tenant_id,
        "query": query,
        "include_shared": include_shared,
        "item_count": len(selected),
        "provenance_summary": dict(prov_counts),
        "context_text": "\n\n".join(blocks),
        "sources": selected,
    }
