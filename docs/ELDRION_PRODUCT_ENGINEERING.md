# Eldrion — Product Engineering & Innovation Department

**Feature package:** `api/demarly/features/product_eng/`
**Migration:** `db/migrations/2000_eldrion_product_eng.sql`
**Reused infrastructure:** `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives`, `exec_decisions` (`publishing` founder lock), `work_projects`, `work_tasks`, `growth_pipeline_items`, `activity_log`.

## 1. Specialist Workforce (9 agents)

Bootstrapped idempotently via `POST /api/engineering/bootstrap` into department `product-engineering` (owned by CTO, cross-oversight from CPO & CSO):
1. Product Strategy Agent (CPO)
2. Product Architect Agent (CTO)
3. UI/UX Design Agent (CPO)
4. Software Engineering Agent (CTO)
5. AI/ML Research & Engineering Agent (CTO)
6. QA & Testing Agent (CTO)
7. Product Security Agent (CSO)
8. DevOps & Release Agent (CTO)
9. Documentation Agent (CPO)

## 2. 11-Stage Product Lifecycle

`idea` → `market_validation` → `requirements` → `architecture` → `design` → `development` → `testing` → `security_review` → `release` → `monitoring` → `iteration`.

## 3. Hard Release & Governance Gates

- `pe_releases` enforces at **PostgreSQL CHECK level**: `status <> 'deployed' OR (tests_passed = true AND security_reviewed = true AND approved_by IS NOT NULL)`.
- Entering the `release` lifecycle stage requires a release candidate with passing tests and security review.
- `POST /api/engineering/releases/{id}/submit-approval` creates a locked `publishing` founder decision.
- `POST /api/engineering/releases/{id}/deploy` returns `403 founder_approval_required` until the linked founder decision is `approved`.
- Cross-department Workflow A: `POST /api/engineering/products/from-opportunity/{pipeline_item_id}` converts a validated Growth opportunity into a product idea with linked provenance.

## 4. API Endpoints (`/api/engineering/*`)

- `GET /integrations`, `POST /bootstrap`
- `GET/POST /products`, `POST /products/from-opportunity/{pipeline_item_id}`, `PATCH /products/{id}`
- `GET/POST /products/{id}/artifacts` (`prd`, `tech_spec`, `adr`, `design_spec`, `roadmap`, `test_report`, `security_review`, `changelog`, `build_evidence`)
- `GET/POST /products/{id}/issues`, `PATCH /issues/{id}`
- `GET/POST /products/{id}/releases`, `PATCH /releases/{id}`, `POST /releases/{id}/submit-approval`, `POST /releases/{id}/deploy`

## 5. Honest Limitations & Blocked Live Integrations

- External GitHub/Vercel deployments require `GITHUB_TOKEN` and `VERCEL_TOKEN` (currently **UNSET / `BLOCKED`**). `GET /api/engineering/integrations` reports live status honestly.
- Local automated acceptance test (`api/tests/product_eng/test_product_eng.py`) exercises a real isolated temporary Git branch, real test execution, DB release-gate enforcement, and founder approval.
