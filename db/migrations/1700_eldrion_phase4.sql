-- Eldrion Phase 4: Executive revision/model management, OKR history & milestones,
-- live LLM execution metadata, deliverables, and continuous operations alerts.
-- Range 1700+ (strictly additive & idempotent; reuses Demarly jobs, secrets, agents, approvals, handoffs).

-- ---------------------------------------------------------------------------------------------
-- 1. Executive Revisions: explicit provider/model fields & rollback traceability
-- ---------------------------------------------------------------------------------------------

ALTER TABLE exec_revisions
    ADD COLUMN IF NOT EXISTS provider_kind text NOT NULL DEFAULT 'workspace_default',
    ADD COLUMN IF NOT EXISTS model_name text,
    ADD COLUMN IF NOT EXISTS change_note text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS restored_from_revision_id uuid;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'exec_revisions_provider_kind_check'
    ) THEN
        ALTER TABLE exec_revisions
            ADD CONSTRAINT exec_revisions_provider_kind_check
            CHECK (provider_kind IN (
                'workspace_default', 'openai_compatible', 'openrouter', 'anthropic_compatible'
            ));
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'exec_revisions_restored_from_fk'
    ) THEN
        ALTER TABLE exec_revisions
            ADD CONSTRAINT exec_revisions_restored_from_fk
            FOREIGN KEY (tenant_id, restored_from_revision_id)
            REFERENCES exec_revisions (tenant_id, id) ON DELETE SET NULL (restored_from_revision_id);
    END IF;
END;
$$;

-- ---------------------------------------------------------------------------------------------
-- 2. Department OKRs & Key Results: due dates, milestones, archiving, and progress history
-- ---------------------------------------------------------------------------------------------

ALTER TABLE dept_objectives
    ADD COLUMN IF NOT EXISTS due_date date,
    ADD COLUMN IF NOT EXISTS linked_milestone_id uuid,
    ADD COLUMN IF NOT EXISTS archived_at timestamptz;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'dept_objectives_milestone_fk'
    ) THEN
        ALTER TABLE dept_objectives
            ADD CONSTRAINT dept_objectives_milestone_fk
            FOREIGN KEY (tenant_id, linked_milestone_id)
            REFERENCES work_milestones (tenant_id, id) ON DELETE SET NULL (linked_milestone_id);
    END IF;
END;
$$;

ALTER TABLE dept_key_results
    ADD COLUMN IF NOT EXISTS due_date date,
    ADD COLUMN IF NOT EXISTS notes text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS archived_at timestamptz;

CREATE TABLE IF NOT EXISTS dept_okr_history (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id        uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    entity_type      text NOT NULL CHECK (entity_type IN ('objective', 'key_result')),
    entity_id        uuid NOT NULL,
    previous_value   numeric(14,2),
    new_value        numeric(14,2),
    previous_status  text,
    new_status       text,
    evidence_ref     text NOT NULL DEFAULT '',
    note             text NOT NULL DEFAULT '',
    changed_by       uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS dept_okr_history_entity_idx
    ON dept_okr_history (tenant_id, entity_type, entity_id, created_at DESC);

-- ---------------------------------------------------------------------------------------------
-- 3. Bounded DAG Coordination: idempotency, budgets, cancellation, and live LLM telemetry
-- ---------------------------------------------------------------------------------------------

ALTER TABLE exec_coordination_runs
    ADD COLUMN IF NOT EXISTS idempotency_key text,
    ADD COLUMN IF NOT EXISTS cancelled_at timestamptz,
    ADD COLUMN IF NOT EXISTS cancelled_by uuid REFERENCES users (id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS execution_budget_tokens integer NOT NULL DEFAULT 50000,
    ADD COLUMN IF NOT EXISTS tokens_used integer NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS provider_calls integer NOT NULL DEFAULT 0;

CREATE UNIQUE INDEX IF NOT EXISTS exec_coordination_runs_idemp_idx
    ON exec_coordination_runs (tenant_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

ALTER TABLE exec_coordination_steps
    ADD COLUMN IF NOT EXISTS idempotency_key text,
    ADD COLUMN IF NOT EXISTS model_used text,
    ADD COLUMN IF NOT EXISTS provider_used text,
    ADD COLUMN IF NOT EXISTS input_tokens integer,
    ADD COLUMN IF NOT EXISTS output_tokens integer,
    ADD COLUMN IF NOT EXISTS latency_ms integer,
    ADD COLUMN IF NOT EXISTS delegated_scopes text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS attempt_history jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS started_at timestamptz,
    ADD COLUMN IF NOT EXISTS completed_at timestamptz;

CREATE UNIQUE INDEX IF NOT EXISTS exec_coordination_steps_idemp_idx
    ON exec_coordination_steps (tenant_id, run_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

-- ---------------------------------------------------------------------------------------------
-- 4. Deliverables (persisted research reports, strategy docs, specs, PRDs, plans, analyses)
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS exec_deliverables (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id            uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id            text NOT NULL UNIQUE,
    kind                 text NOT NULL CHECK (kind IN (
                             'research_report', 'strategy_doc', 'tech_spec', 'product_requirements',
                             'marketing_plan', 'financial_analysis', 'project_plan', 'executive_report'
                         )),
    title                text NOT NULL,
    summary              text NOT NULL DEFAULT '',
    body_markdown        text NOT NULL DEFAULT '',
    status               text NOT NULL DEFAULT 'draft'
                         CHECK (status IN ('draft', 'in_review', 'approved', 'archived')),
    provenance_citations jsonb NOT NULL DEFAULT '[]'::jsonb,
    author_executive_id  uuid,
    department_id        uuid,
    run_id               uuid,
    linked_project_id    uuid,
    created_by           uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, author_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (author_executive_id),
    FOREIGN KEY (tenant_id, department_id)
        REFERENCES dept_departments (tenant_id, id) ON DELETE SET NULL (department_id),
    FOREIGN KEY (tenant_id, run_id)
        REFERENCES exec_coordination_runs (tenant_id, id) ON DELETE SET NULL (run_id),
    FOREIGN KEY (tenant_id, linked_project_id)
        REFERENCES work_projects (tenant_id, id) ON DELETE SET NULL (linked_project_id)
);
CREATE INDEX IF NOT EXISTS exec_deliverables_tenant_idx
    ON exec_deliverables (tenant_id, kind, created_at DESC);
DROP TRIGGER IF EXISTS exec_deliverables_updated_at ON exec_deliverables;
CREATE TRIGGER exec_deliverables_updated_at BEFORE UPDATE ON exec_deliverables
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS exec_deliverables_company_guard ON exec_deliverables;
CREATE TRIGGER exec_deliverables_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON exec_deliverables
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

-- ---------------------------------------------------------------------------------------------
-- 5. Continuous Operations Alerts (deduplicated open alerts across background sweeps)
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS exec_operational_alerts (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id    uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    alert_kind   text NOT NULL CHECK (alert_kind IN (
                     'overdue_task', 'blocked_okr', 'overdue_okr', 'failed_step',
                     'escalated_run', 'pending_approval', 'provider_failure'
                 )),
    severity     text NOT NULL DEFAULT 'warning' CHECK (severity IN ('info', 'warning', 'critical')),
    entity_type  text NOT NULL,
    entity_id    text NOT NULL,
    dedupe_key   text NOT NULL,
    title        text NOT NULL,
    details      text NOT NULL DEFAULT '',
    resolved_at  timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS exec_operational_alerts_open_dedupe_idx
    ON exec_operational_alerts (tenant_id, dedupe_key)
    WHERE resolved_at IS NULL;
CREATE INDEX IF NOT EXISTS exec_operational_alerts_tenant_idx
    ON exec_operational_alerts (tenant_id, resolved_at NULLS FIRST, created_at DESC);
