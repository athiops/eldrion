"""Graduated autonomy levels (0-4) and server-side founder-approval governance (Phase 5E).

Levels:
- Level 0: Observe and report.
- Level 1: Research, analyze, and recommend.
- Level 2: Execute reversible internal tasks within delegated permissions.
- Level 3: Coordinate multi-agent workflows within predefined limits.
- Level 4: Sensitive or externally consequential — explicit founder approval ALWAYS required.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from demarly import db
from demarly.activity import log_activity
from demarly.errors import Forbidden

from .catalog import SENSITIVE_CATEGORIES

AUTONOMY_LABELS: dict[int, str] = {
    0: "Observe & report",
    1: "Research & recommend",
    2: "Reversible internal tasks",
    3: "Multi-agent coordination",
    4: "Founder approval required",
}

MANDATORY_FOUNDER_CATEGORIES: frozenset[str] = SENSITIVE_CATEGORIES


def is_sensitive_domain(domain: str) -> bool:
    return domain in MANDATORY_FOUNDER_CATEGORIES


async def evaluate_autonomy_gate(
    tenant_id: UUID,
    *,
    executive_id: UUID | None = None,
    domain: str = "general",
    action_kind: str = "execute",
    required_level: int = 1,
) -> dict[str, Any]:
    """Evaluate whether an action is permitted autonomously or requires explicit founder approval.

    Combines DB-level `workspace_policies` lock/level and the executive's active revision level.
    """
    policy = await db.fetchrow(
        """
        SELECT id, key, autonomy_level, requires_human_approval, locked_approval
        FROM workspace_policies
        WHERE tenant_id = $1 AND domain = $2
        ORDER BY locked_approval DESC, autonomy_level ASC
        LIMIT 1
        """,
        tenant_id,
        domain,
    )
    exec_level = 1
    exec_role: str | None = None
    if executive_id is not None:
        row = await db.fetchrow(
            """
            SELECT e.role_key, COALESCE(r.autonomy_level, 1) AS autonomy_level
            FROM exec_executives e
            LEFT JOIN exec_revisions r ON r.tenant_id = e.tenant_id AND r.id = e.active_revision_id
            WHERE e.tenant_id = $1 AND e.id = $2
            """,
            tenant_id,
            executive_id,
        )
        if row is not None:
            exec_role = row["role_key"]
            exec_level = int(row["autonomy_level"])

    policy_level = int(policy["autonomy_level"]) if policy else 1
    locked = bool(policy["locked_approval"]) if policy else False
    policy_req_approval = bool(policy["requires_human_approval"]) if policy else False
    sensitive = is_sensitive_domain(domain) or locked or required_level >= 4

    if sensitive:
        return {
            "allowed": False,
            "requires_founder_approval": True,
            "reason_code": "founder_approval_required",
            "reason": (
                f"Domain '{domain}' or action '{action_kind}' requires explicit founder approval "
                "(Level 4 governance lock)."
            ),
            "effective_level": min(exec_level, policy_level),
            "required_level": max(required_level, 4),
            "executive_role": exec_role,
            "policy_key": policy["key"] if policy else None,
        }

    # Level 4 on an executive or policy explicitly opts into founder approval for non-sensitive actions.
    if policy_req_approval and required_level >= 2:
        return {
            "allowed": False,
            "requires_founder_approval": True,
            "reason_code": "policy_approval_required",
            "reason": f"Workspace policy '{policy['key']}' requires founder approval before '{action_kind}'.",
            "effective_level": min(exec_level, policy_level),
            "required_level": required_level,
            "executive_role": exec_role,
            "policy_key": policy["key"] if policy else None,
        }

    effective = min(exec_level, policy_level) if policy else exec_level
    if effective < required_level:
        return {
            "allowed": False,
            "requires_founder_approval": True,
            "reason_code": "autonomy_level_insufficient",
            "reason": (
                f"Effective autonomy Level {effective} ({AUTONOMY_LABELS.get(effective, 'Unknown')}) "
                f"is below required Level {required_level} ({AUTONOMY_LABELS.get(required_level, 'Unknown')})."
            ),
            "effective_level": effective,
            "required_level": required_level,
            "executive_role": exec_role,
            "policy_key": policy["key"] if policy else None,
        }

    return {
        "allowed": True,
        "requires_founder_approval": False,
        "reason_code": "allowed",
        "reason": f"Permitted at Level {effective} ({AUTONOMY_LABELS.get(effective, 'Unknown')}).",
        "effective_level": effective,
        "required_level": required_level,
        "executive_role": exec_role,
        "policy_key": policy["key"] if policy else None,
    }


async def enforce_autonomy_gate(
    tenant_id: UUID,
    user_id: UUID,
    *,
    executive_id: UUID | None = None,
    domain: str = "general",
    action_kind: str = "execute",
    required_level: int = 1,
) -> dict[str, Any]:
    """Server-side enforcement with immutable activity audit logging."""
    verdict = await evaluate_autonomy_gate(
        tenant_id,
        executive_id=executive_id,
        domain=domain,
        action_kind=action_kind,
        required_level=required_level,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="autonomy.gate.allowed" if verdict["allowed"] else "autonomy.gate.blocked",
        entity_type="executive" if executive_id else "policy",
        entity_id=executive_id,
        details={
            "domain": domain,
            "action_kind": action_kind,
            "required_level": required_level,
            "effective_level": verdict["effective_level"],
            "reason_code": verdict["reason_code"],
        },
    )
    if not verdict["allowed"]:
        raise Forbidden(verdict["reason"], code=verdict["reason_code"])
    return verdict
