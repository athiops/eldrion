"""Product Engineering & Innovation specialist workforce definitions (9 roles)."""

from __future__ import annotations

from typing import Any

PE_DEPARTMENT_SLUG = "product-engineering"
PE_DEPARTMENT_NAME = "Product Engineering & Innovation"

PE_SPECIALISTS: tuple[dict[str, Any], ...] = (
    {
        "name": "Product Strategy Agent",
        "title": "PRD & Market Validation Specialist",
        "reports_role": "cpo",
        "capabilities": "PRDs, MVP scoping, roadmaps, build-vs-buy, market validation.",
        "allowed_scopes": ["research:read", "docs:draft", "work:draft"],
    },
    {
        "name": "Product Architect Agent",
        "title": "System & Data Architect",
        "reports_role": "cto",
        "capabilities": "Architecture design, ADRs, schema & API boundaries, scalability reviews.",
        "allowed_scopes": ["repo:read", "docs:draft"],
    },
    {
        "name": "UI/UX Design Agent",
        "title": "Interface & Experience Specialist",
        "reports_role": "cpo",
        "capabilities": "Design specs, workflows, accessibility & component consistency.",
        "allowed_scopes": ["docs:draft", "design:draft"],
    },
    {
        "name": "Software Engineering Agent",
        "title": "Implementation Specialist",
        "reports_role": "cto",
        "capabilities": "Branch-isolated feature engineering, code review & refactoring.",
        "allowed_scopes": ["repo:read", "repo:branch_write"],
    },
    {
        "name": "AI/ML Research & Engineering Agent",
        "title": "Model & Pipeline Specialist",
        "reports_role": "cto",
        "capabilities": "Prompt/model evaluation, RAG/embeddings, agent workflow reliability.",
        "allowed_scopes": ["repo:read", "repo:branch_write", "eval:run"],
    },
    {
        "name": "QA & Testing Agent",
        "title": "Verification & Regression Specialist",
        "reports_role": "cto",
        "capabilities": "Unit, integration, E2E, lint, typecheck & build verification gates.",
        "allowed_scopes": ["repo:read", "tests:run"],
    },
    {
        "name": "Product Security Agent",
        "title": "AppSec & Compliance Reviewer",
        "reports_role": "cso",
        "capabilities": "Security reviews, dependency checks, authz audits & secret scanning.",
        "allowed_scopes": ["repo:read", "security:audit"],
    },
    {
        "name": "DevOps & Release Agent",
        "title": "Build & Release Coordinator",
        "reports_role": "cto",
        "capabilities": "Release candidates, changelogs, health monitoring & rollback prep.",
        "allowed_scopes": ["repo:read", "release:prepare"],
    },
    {
        "name": "Documentation Agent",
        "title": "Technical Writer",
        "reports_role": "cpo",
        "capabilities": "API docs, architecture guides, user manuals & changelogs.",
        "allowed_scopes": ["repo:read", "docs:draft"],
    },
)
