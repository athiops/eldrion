-- Eldrion Phase 3: AI Executive Office, 9 Departments & OKRs, Bounded DAG Coordination,
-- Founder Decision Center, and Executive Briefings.
-- Range 1600+ (additive only; reuses Demarly agents, handoffs, approvals, intelligence, and policies).

-- Enforce that company Executive Office rows only ever live inside a `company` tenant.
CREATE OR REPLACE FUNCTION enforce_company_tenant_only()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    t_kind text;
BEGIN
    SELECT kind INTO t_kind FROM tenants WHERE id = NEW.tenant_id;
    IF t_kind IS DISTINCT FROM 'company' THEN
        RAISE EXCEPTION 'executive office objects are restricted to company workspaces (got %)', t_kind
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

-- ---------------------------------------------------------------------------------------------
-- 1. Stable AI Executive Roles & Versioned Revisions (zero-downtime model/agent swapping)
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS exec_executives (
    id                       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    role_key                 text NOT NULL CHECK (role_key IN (
                                 'ceo', 'coo', 'cto', 'cfo', 'cmo', 'cpo', 'cro', 'cso', 'chro'
                             )),
    title                    text NOT NULL,
    display_name             text NOT NULL,
    reports_to_executive_id  uuid,
    active_revision_id       uuid,
    status                   text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused')),
    created_at               timestamptz NOT NULL DEFAULT now(),
    updated_at               timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, role_key),
    UNIQUE (tenant_id, id),
    CHECK (reports_to_executive_id IS NULL OR reports_to_executive_id <> id),
    FOREIGN KEY (tenant_id, reports_to_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (reports_to_executive_id)
);
DROP TRIGGER IF EXISTS exec_executives_updated_at ON exec_executives;
CREATE TRIGGER exec_executives_updated_at BEFORE UPDATE ON exec_executives
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS exec_executives_company_guard ON exec_executives;
CREATE TRIGGER exec_executives_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON exec_executives
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS exec_revisions (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id              uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    executive_id           uuid NOT NULL,
    version                integer NOT NULL,
    mandate                text NOT NULL,
    responsibilities       text[] NOT NULL DEFAULT '{}',
    domain_boundaries      text[] NOT NULL DEFAULT '{}',
    context_requirements   text[] NOT NULL DEFAULT '{}',
    reporting_obligations  text[] NOT NULL DEFAULT '{}',
    escalation_conditions  text[] NOT NULL DEFAULT '{}',
    conflict_policy        text NOT NULL DEFAULT 'escalate_to_ceo_and_founder',
    policy_domain          text NOT NULL DEFAULT 'general' CHECK (policy_domain IN (
                               'general', 'research', 'engineering', 'marketing', 'sales',
                               'finance', 'legal', 'hiring', 'external_comms', 'publishing', 'destructive'
                           )),
    can_delegate_to        text[] NOT NULL DEFAULT '{}',
    bound_agent_id         uuid,
    model_profile_ref      text,
    created_by             uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at             timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, executive_id, version),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, executive_id) REFERENCES exec_executives (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, bound_agent_id) REFERENCES agents (tenant_id, id) ON DELETE SET NULL (bound_agent_id)
);

-- ---------------------------------------------------------------------------------------------
-- 2. Nine Departments, M:N Agent Assignments, and Evidence-Based OKRs
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dept_departments (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    slug                text NOT NULL CHECK (slug ~ '^[a-z][a-z0-9-]{1,48}$'),
    name                text NOT NULL,
    description         text NOT NULL DEFAULT '',
    owner_executive_id  uuid,
    status              text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, slug),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (owner_executive_id)
);
DROP TRIGGER IF EXISTS dept_departments_updated_at ON dept_departments;
CREATE TRIGGER dept_departments_updated_at BEFORE UPDATE ON dept_departments
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS dept_departments_company_guard ON dept_departments;
CREATE TRIGGER dept_departments_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON dept_departments
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS dept_agent_assignments (
    tenant_id       uuid NOT NULL,
    department_id   uuid NOT NULL,
    agent_id        uuid NOT NULL,
    role_label      text NOT NULL DEFAULT 'Specialist',
    allowed_scopes  text[] NOT NULL DEFAULT '{}',
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, department_id, agent_id),
    FOREIGN KEY (tenant_id, department_id) REFERENCES dept_departments (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, agent_id) REFERENCES agents (tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dept_objectives (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    department_id       uuid NOT NULL,
    owner_executive_id  uuid,
    linked_project_id   uuid,
    title               text NOT NULL,
    description         text NOT NULL DEFAULT '',
    review_period       text NOT NULL DEFAULT '2027-Q1',
    status              text NOT NULL DEFAULT 'active'
                        CHECK (status IN ('draft', 'active', 'at_risk', 'blocked', 'achieved', 'missed')),
    risks               text NOT NULL DEFAULT '',
    blockers            text NOT NULL DEFAULT '',
    dependencies_note   text NOT NULL DEFAULT '',
    evidence_summary    text NOT NULL DEFAULT '',
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    CHECK (status <> 'achieved' OR length(btrim(evidence_summary)) > 0),
    FOREIGN KEY (tenant_id, department_id) REFERENCES dept_departments (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, owner_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (owner_executive_id),
    FOREIGN KEY (tenant_id, linked_project_id)
        REFERENCES work_projects (tenant_id, id) ON DELETE SET NULL (linked_project_id)
);
DROP TRIGGER IF EXISTS dept_objectives_updated_at ON dept_objectives;
CREATE TRIGGER dept_objectives_updated_at BEFORE UPDATE ON dept_objectives
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS dept_key_results (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL,
    objective_id    uuid NOT NULL,
    linked_task_id  uuid,
    title           text NOT NULL,
    metric_unit     text NOT NULL DEFAULT 'count',
    baseline_value  numeric(14,2) NOT NULL DEFAULT 0,
    current_value   numeric(14,2) NOT NULL DEFAULT 0,
    target_value    numeric(14,2) NOT NULL DEFAULT 1,
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'achieved', 'at_risk', 'missed')),
    evidence_ref    text NOT NULL DEFAULT '',
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    CHECK (status <> 'achieved' OR length(btrim(evidence_ref)) > 0),
    FOREIGN KEY (tenant_id, objective_id) REFERENCES dept_objectives (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, linked_task_id)
        REFERENCES work_tasks (tenant_id, id) ON DELETE SET NULL (linked_task_id)
);
DROP TRIGGER IF EXISTS dept_key_results_updated_at ON dept_key_results;
CREATE TRIGGER dept_key_results_updated_at BEFORE UPDATE ON dept_key_results
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------------------------
-- 3. Bounded DAG Coordination Engine (links cleanly into Demarly `handoffs` and `agents`)
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS exec_coordination_runs (
    id                          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                   uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id                   text NOT NULL UNIQUE,
    objective                   text NOT NULL,
    initiator_executive_id      uuid NOT NULL,
    status                      text NOT NULL DEFAULT 'running' CHECK (status IN (
                                    'draft', 'running', 'conflict_detected', 'awaiting_founder',
                                    'completed', 'failed', 'cancelled', 'escalated'
                                )),
    max_depth                   smallint NOT NULL DEFAULT 3 CHECK (max_depth BETWEEN 1 AND 5),
    max_steps                   smallint NOT NULL DEFAULT 12 CHECK (max_steps BETWEEN 1 AND 30),
    step_count                  integer NOT NULL DEFAULT 0,
    max_retries                 smallint NOT NULL DEFAULT 2 CHECK (max_retries BETWEEN 0 AND 5),
    delegation_timeout_seconds  integer NOT NULL DEFAULT 600 CHECK (delegation_timeout_seconds BETWEEN 30 AND 86400),
    conflict_summary            text NOT NULL DEFAULT '',
    ceo_consolidation           text NOT NULL DEFAULT '',
    correlation_id              text NOT NULL,
    created_by                  uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at                  timestamptz NOT NULL DEFAULT now(),
    updated_at                  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, initiator_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE RESTRICT
);
DROP TRIGGER IF EXISTS exec_coordination_runs_updated_at ON exec_coordination_runs;
CREATE TRIGGER exec_coordination_runs_updated_at BEFORE UPDATE ON exec_coordination_runs
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS exec_coordination_steps (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id            uuid NOT NULL,
    run_id               uuid NOT NULL,
    parent_step_id       uuid,
    from_executive_id    uuid NOT NULL,
    to_executive_id      uuid,
    to_agent_id          uuid,
    handoff_id           uuid,
    depth                smallint NOT NULL DEFAULT 0 CHECK (depth >= 0),
    delegation_path      uuid[] NOT NULL DEFAULT '{}',
    instruction          text NOT NULL,
    status               text NOT NULL DEFAULT 'queued' CHECK (status IN (
                             'queued', 'delegated', 'working', 'review_required',
                             'verified', 'conflict', 'failed', 'timed_out', 'cancelled', 'escalated'
                         )),
    retry_count          smallint NOT NULL DEFAULT 0,
    position             text NOT NULL DEFAULT '',
    rationale            text NOT NULL DEFAULT '',
    evidence_refs        text[] NOT NULL DEFAULT '{}',
    assumptions          text[] NOT NULL DEFAULT '{}',
    risks                text[] NOT NULL DEFAULT '{}',
    blocking_objections  text[] NOT NULL DEFAULT '{}',
    estimated_cost_usd   numeric(12,2),
    confidence           text CHECK (confidence IS NULL OR confidence IN ('high', 'medium', 'low')),
    result_summary       text NOT NULL DEFAULT '',
    error                text NOT NULL DEFAULT '',
    verified_by          uuid REFERENCES users (id) ON DELETE SET NULL,
    verified_at          timestamptz,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    CHECK ((to_executive_id IS NOT NULL) OR (to_agent_id IS NOT NULL)),
    FOREIGN KEY (tenant_id, run_id) REFERENCES exec_coordination_runs (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, parent_step_id)
        REFERENCES exec_coordination_steps (tenant_id, id) ON DELETE SET NULL (parent_step_id),
    FOREIGN KEY (tenant_id, from_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, to_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (to_executive_id),
    FOREIGN KEY (tenant_id, to_agent_id)
        REFERENCES agents (tenant_id, id) ON DELETE SET NULL (to_agent_id),
    FOREIGN KEY (tenant_id, handoff_id)
        REFERENCES handoffs (tenant_id, id) ON DELETE SET NULL (handoff_id)
);
CREATE INDEX IF NOT EXISTS exec_steps_run_idx ON exec_coordination_steps (tenant_id, run_id, created_at);
DROP TRIGGER IF EXISTS exec_coordination_steps_updated_at ON exec_coordination_steps;
CREATE TRIGGER exec_coordination_steps_updated_at BEFORE UPDATE ON exec_coordination_steps
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------------------------
-- 4. Founder Decision Center & Executive Briefings
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS exec_decisions (
    id                         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                  uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id                  text NOT NULL UNIQUE,
    run_id                     uuid,
    department_id              uuid,
    requesting_executive_id    uuid NOT NULL,
    category                   text NOT NULL CHECK (category IN (
                                   'strategy', 'operational', 'engineering', 'finance', 'legal',
                                   'hiring', 'external_comms', 'publishing', 'destructive',
                                   'product_launch', 'marketing', 'risk'
                               )),
    title                      text NOT NULL,
    summary                    text NOT NULL DEFAULT '',
    justification              text NOT NULL DEFAULT '',
    evidence_refs              text[] NOT NULL DEFAULT '{}',
    assumptions                text[] NOT NULL DEFAULT '{}',
    expected_benefits          text NOT NULL DEFAULT '',
    risks                      text NOT NULL DEFAULT '',
    estimated_cost_usd         numeric(12,2),
    conflicting_positions      jsonb NOT NULL DEFAULT '[]'::jsonb,
    required_action            text NOT NULL DEFAULT '',
    requires_founder_approval  boolean NOT NULL DEFAULT true,
    status                     text NOT NULL DEFAULT 'pending'
                               CHECK (status IN ('pending', 'approved', 'rejected', 'revision_requested', 'deferred')),
    decided_by                 uuid REFERENCES users (id) ON DELETE SET NULL,
    decided_at                 timestamptz,
    founder_rationale          text NOT NULL DEFAULT '',
    actual_outcome             text NOT NULL DEFAULT '',
    created_at                 timestamptz NOT NULL DEFAULT now(),
    updated_at                 timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    -- Hard DB-level invariant: sensitive domains ALWAYS require explicit founder approval.
    CONSTRAINT exec_decisions_sensitive_requires_founder
        CHECK (
            category NOT IN ('finance', 'legal', 'hiring', 'external_comms', 'publishing', 'destructive')
            OR requires_founder_approval = true
        ),
    FOREIGN KEY (tenant_id, run_id) REFERENCES exec_coordination_runs (tenant_id, id) ON DELETE SET NULL (run_id),
    FOREIGN KEY (tenant_id, department_id)
        REFERENCES dept_departments (tenant_id, id) ON DELETE SET NULL (department_id),
    FOREIGN KEY (tenant_id, requesting_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS exec_decisions_tenant_status_idx
    ON exec_decisions (tenant_id, status, created_at DESC);
DROP TRIGGER IF EXISTS exec_decisions_updated_at ON exec_decisions;
CREATE TRIGGER exec_decisions_updated_at BEFORE UPDATE ON exec_decisions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS exec_decisions_company_guard ON exec_decisions;
CREATE TRIGGER exec_decisions_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON exec_decisions
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS exec_reports (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id           text NOT NULL UNIQUE,
    executive_id        uuid NOT NULL,
    department_id       uuid,
    period              text NOT NULL DEFAULT '2027-Q1',
    kind                text NOT NULL CHECK (kind IN ('department_brief', 'ceo_consolidation', 'escalation')),
    title               text NOT NULL,
    summary             text NOT NULL DEFAULT '',
    verified_facts      jsonb NOT NULL DEFAULT '[]'::jsonb,
    user_inputs         jsonb NOT NULL DEFAULT '[]'::jsonb,
    assumptions         jsonb NOT NULL DEFAULT '[]'::jsonb,
    recommendations     jsonb NOT NULL DEFAULT '[]'::jsonb,
    approved_decisions  jsonb NOT NULL DEFAULT '[]'::jsonb,
    risks_blockers      jsonb NOT NULL DEFAULT '[]'::jsonb,
    context_snapshot    text NOT NULL DEFAULT '',
    created_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, executive_id) REFERENCES exec_executives (tenant_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, department_id)
        REFERENCES dept_departments (tenant_id, id) ON DELETE SET NULL (department_id)
);
