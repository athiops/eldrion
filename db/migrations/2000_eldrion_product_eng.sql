-- Eldrion Phase 5 — Department B: Product Engineering & Innovation.
-- Range 2000+ (strictly additive & idempotent; company workspaces only via enforce_company_tenant_only()).
-- Reuses `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives`,
-- `exec_decisions`, `work_projects`, `work_tasks`, `growth_pipeline_items`, and `activity_log`.

CREATE TABLE IF NOT EXISTS pe_products (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id               uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id               text NOT NULL UNIQUE,
    name                    text NOT NULL,
    summary                 text NOT NULL DEFAULT '',
    lifecycle_stage         text NOT NULL DEFAULT 'idea' CHECK (lifecycle_stage IN (
                                'idea', 'market_validation', 'requirements', 'architecture',
                                'design', 'development', 'testing', 'security_review',
                                'release', 'monitoring', 'iteration'
                            )),
    target_users            text NOT NULL DEFAULT '',
    problem_statement       text NOT NULL DEFAULT '',
    mvp_scope               text NOT NULL DEFAULT '',
    repo_url                text NOT NULL DEFAULT '',
    branch_name             text NOT NULL DEFAULT '',
    owner_executive_id      uuid,
    work_project_id         uuid,
    growth_pipeline_item_id uuid,
    health_status           text NOT NULL DEFAULT 'healthy'
                            CHECK (health_status IN ('healthy', 'degraded', 'at_risk', 'paused')),
    created_by              uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (owner_executive_id),
    FOREIGN KEY (tenant_id, work_project_id)
        REFERENCES work_projects (tenant_id, id) ON DELETE SET NULL (work_project_id),
    FOREIGN KEY (tenant_id, growth_pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (growth_pipeline_item_id)
);
CREATE INDEX IF NOT EXISTS pe_products_tenant_stage_idx ON pe_products (tenant_id, lifecycle_stage);
DROP TRIGGER IF EXISTS pe_products_updated_at ON pe_products;
CREATE TRIGGER pe_products_updated_at BEFORE UPDATE ON pe_products
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS pe_products_company_guard ON pe_products;
CREATE TRIGGER pe_products_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON pe_products
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS pe_artifacts (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id      uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    product_id     uuid NOT NULL,
    kind           text NOT NULL CHECK (kind IN (
                       'prd', 'tech_spec', 'adr', 'design_spec', 'roadmap',
                       'test_report', 'security_review', 'changelog', 'build_evidence'
                   )),
    version        integer NOT NULL DEFAULT 1,
    title          text NOT NULL,
    body_markdown  text NOT NULL DEFAULT '',
    evidence_ref   text NOT NULL DEFAULT '',
    status         text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'in_review', 'approved', 'superseded')),
    created_by     uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES pe_products (tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS pe_artifacts_product_idx ON pe_artifacts (tenant_id, product_id, kind);
DROP TRIGGER IF EXISTS pe_artifacts_updated_at ON pe_artifacts;
CREATE TRIGGER pe_artifacts_updated_at BEFORE UPDATE ON pe_artifacts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS pe_artifacts_company_guard ON pe_artifacts;
CREATE TRIGGER pe_artifacts_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON pe_artifacts
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS pe_issues (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    product_id      uuid NOT NULL,
    kind            text NOT NULL CHECK (kind IN ('bug', 'tech_debt', 'security_finding', 'improvement')),
    severity        text NOT NULL DEFAULT 'medium' CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    title           text NOT NULL,
    description     text NOT NULL DEFAULT '',
    evidence_ref    text NOT NULL DEFAULT '',
    status          text NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'in_progress', 'resolved', 'accepted_risk', 'wont_fix')),
    linked_task_id  uuid,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES pe_products (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, linked_task_id) REFERENCES work_tasks (tenant_id, id) ON DELETE SET NULL (linked_task_id)
);
CREATE INDEX IF NOT EXISTS pe_issues_product_idx ON pe_issues (tenant_id, product_id, status, severity);
DROP TRIGGER IF EXISTS pe_issues_updated_at ON pe_issues;
CREATE TRIGGER pe_issues_updated_at BEFORE UPDATE ON pe_issues
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS pe_issues_company_guard ON pe_issues;
CREATE TRIGGER pe_issues_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON pe_issues
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS pe_releases (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id          uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    product_id         uuid NOT NULL,
    version            text NOT NULL,
    branch_name        text NOT NULL DEFAULT '',
    commit_sha         text NOT NULL DEFAULT '',
    changelog_markdown text NOT NULL DEFAULT '',
    tests_passed       boolean NOT NULL DEFAULT false,
    test_evidence_ref  text NOT NULL DEFAULT '',
    security_reviewed  boolean NOT NULL DEFAULT false,
    security_ref       text NOT NULL DEFAULT '',
    status             text NOT NULL DEFAULT 'draft'
                       CHECK (status IN ('draft', 'pending_approval', 'approved', 'deployed', 'rolled_back')),
    decision_id        uuid,
    approved_by        uuid REFERENCES users (id) ON DELETE SET NULL,
    deployed_at        timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, product_id, version),
    -- Hard DB release gate: never mark a release deployed without tests, security review & founder approval!
    CONSTRAINT pe_releases_deploy_gate_check
        CHECK (
            status <> 'deployed'
            OR (tests_passed = true AND security_reviewed = true AND approved_by IS NOT NULL)
        ),
    FOREIGN KEY (tenant_id, product_id) REFERENCES pe_products (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, decision_id) REFERENCES exec_decisions (tenant_id, id) ON DELETE SET NULL (decision_id)
);
CREATE INDEX IF NOT EXISTS pe_releases_product_idx ON pe_releases (tenant_id, product_id, created_at DESC);
DROP TRIGGER IF EXISTS pe_releases_updated_at ON pe_releases;
CREATE TRIGGER pe_releases_updated_at BEFORE UPDATE ON pe_releases
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS pe_releases_company_guard ON pe_releases;
CREATE TRIGGER pe_releases_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON pe_releases
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();
