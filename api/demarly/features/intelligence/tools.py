"""MCP tool exposing scoped Eldrion intelligence & explicit shares via existing Demarly MCP gateway."""

from __future__ import annotations

from pydantic import BaseModel, Field

from demarly.core.links import LinkContext
from demarly.errors import ApiError
from demarly.features.knowledge import agent as kb_agent
from demarly.mcp.registry import McpContext, McpToolError, ToolSpec, mcp_tool

from . import service


class IntelSearchArgs(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=6, ge=1, le=20)
    include_shared: bool = Field(
        default=False,
        description="Include explicitly shared read-only items from another workspace when authorized.",
    )


async def _explicitly_granted(link: LinkContext) -> bool:
    """Fail-closed opt-in: a link sees `intel_search` only when explicitly granted."""
    grant = await kb_agent.get_grant(link)
    return bool(grant is not None and grant["mode"] == "custom" and "intel_search" in (grant["tools"] or []))


async def _discover(link: LinkContext, candidates: list[ToolSpec]) -> set[str]:
    if not await _explicitly_granted(link):
        return set()
    return {tool.name for tool in candidates}


@mcp_tool(
    name="intel_search",
    scope="kb:read",
    discovery_filter=_discover,
    read_only=True,
    description=(
        "Search authorized workspace memories and knowledge with provenance labels. "
        "Explicitly shared items from another workspace appear only when include_shared=true."
    ),
)
async def intel_search(ctx: McpContext, args: IntelSearchArgs) -> dict:
    try:
        ctx.link.require_scope("kb:read")
        if not await _explicitly_granted(ctx.link):
            raise McpToolError("forbidden", "This link has not been explicitly granted intel_search.")
    except ApiError as exc:
        raise McpToolError(exc.code, exc.message, data=exc.details) from exc
    hits = await service.scoped_search(
        ctx.tenant_id,
        args.query,
        limit=args.limit,
        include_shared=args.include_shared,
    )
    return {"query": args.query, "include_shared": args.include_shared, "hits": hits}
