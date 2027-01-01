-- Eldrion Phase 5: Autonomous Business Operations.
-- Range 1800+ (strictly additive & idempotent; reuses Demarly agents, handoffs, approvals,
-- secrets, jobs, activity, intelligence, and workspace_policies).

-- ---------------------------------------------------------------------------------------------
-- 1. Graduated Autonomy Levels (0-4) & Mandatory Security Policy Lock (Phase 5E)
-- ---------------------------------------------------------------------------------------------

DO $$
BEGIN
    -- workspace_policies.autonomy_level: expand 1..3 -> 0..4
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'workspace_policies_autonomy_level_check') THEN
        ALTER TABLE workspace_policies DROP CONSTRAINT workspace_policies_autonomy_level_check;
    END IF;
    ALTER TABLE workspace_policies
        ADD CONSTRAINT workspace_policies_autonomy_level_check
        CHECK (autonomy_level BETWEEN 0 AND 4);

    -- workspace_policies.domain: add security_policy
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'workspace_policies_domain_check') THEN
        ALTER TABLE workspace_policies DROP CONSTRAINT workspace_policies_domain_check;
    END IF;
    ALTER TABLE workspace_policies
        ADD CONSTRAINT workspace_policies_domain_check
        CHECK (domain IN (
            'general', 'research', 'engineering', 'marketing', 'sales',
            'finance', 'legal', 'hiring', 'external_comms', 'publishing',
            'destructive', 'security_policy'
        ));

    -- workspace_policies sensitive domains: lock security_policy alongside existing 6 domains
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'workspace_policies_sensitive_domains_locked') THEN
        ALTER TABLE workspace_policies DROP CONSTRAINT workspace_policies_sensitive_domains_locked;
    END IF;
    ALTER TABLE workspace_policies
        ADD CONSTRAINT workspace_policies_sensitive_domains_locked
        CHECK (
            domain NOT IN (
                'finance', 'legal', 'hiring', 'external_comms',
                'publishing', 'destructive', 'security_policy'
            )
            OR (locked_approval = true AND requires_human_approval = true)
        );

    -- exec_revisions.policy_domain: add security_policy
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_revisions_policy_domain_check') THEN
        ALTER TABLE exec_revisions DROP CONSTRAINT exec_revisions_policy_domain_check;
    END IF;
    ALTER TABLE exec_revisions
        ADD CONSTRAINT exec_revisions_policy_domain_check
        CHECK (policy_domain IN (
            'general', 'research', 'engineering', 'marketing', 'sales',
            'finance', 'legal', 'hiring', 'external_comms', 'publishing',
            'destructive', 'security_policy'
        ));

    -- exec_decisions.category & mandatory founder approval lock
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_decisions_category_check') THEN
        ALTER TABLE exec_decisions DROP CONSTRAINT exec_decisions_category_check;
    END IF;
    ALTER TABLE exec_decisions
        ADD CONSTRAINT exec_decisions_category_check
        CHECK (category IN (
            'strategy', 'operational', 'engineering', 'finance', 'legal',
            'hiring', 'external_comms', 'publishing', 'destructive',
            'security_policy', 'product_launch', 'marketing', 'risk'
        ));

    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_decisions_sensitive_requires_founder') THEN
        ALTER TABLE exec_decisions DROP CONSTRAINT exec_decisions_sensitive_requires_founder;
    END IF;
    ALTER TABLE exec_decisions
        ADD CONSTRAINT exec_decisions_sensitive_requires_founder
        CHECK (
            category NOT IN (
                'finance', 'legal', 'hiring', 'external_comms',
                'publishing', 'destructive', 'security_policy'
            )
            OR requires_founder_approval = true
        );

    -- exec_reports.kind: add daily_brief and weekly_brief
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_reports_kind_check') THEN
        ALTER TABLE exec_reports DROP CONSTRAINT exec_reports_kind_check;
    END IF;
    ALTER TABLE exec_reports
        ADD CONSTRAINT exec_reports_kind_check
        CHECK (kind IN ('department_brief', 'ceo_consolidation', 'escalation', 'daily_brief', 'weekly_brief'));
END;
$$;

ALTER TABLE exec_revisions
    ADD COLUMN IF NOT EXISTS autonomy_level smallint NOT NULL DEFAULT 1;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_revisions_autonomy_level_check') THEN
        ALTER TABLE exec_revisions
            ADD CONSTRAINT exec_revisions_autonomy_level_check
            CHECK (autonomy_level BETWEEN 0 AND 4);
    END IF;
END;
$$;

-- ---------------------------------------------------------------------------------------------
-- 2. Task Ownership & Step-Level Recovery / Cost Accounting (Phase 5A & 5B)
-- ---------------------------------------------------------------------------------------------

ALTER TABLE work_tasks
    ADD COLUMN IF NOT EXISTS owner_user_id uuid REFERENCES users (id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS owner_executive_id uuid,
    ADD COLUMN IF NOT EXISTS assigned_agent_id uuid;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'work_tasks_owner_exec_fk') THEN
        ALTER TABLE work_tasks
            ADD CONSTRAINT work_tasks_owner_exec_fk
            FOREIGN KEY (tenant_id, owner_executive_id)
            REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (owner_executive_id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'work_tasks_assigned_agent_fk') THEN
        ALTER TABLE work_tasks
            ADD CONSTRAINT work_tasks_assigned_agent_fk
            FOREIGN KEY (tenant_id, assigned_agent_id)
            REFERENCES agents (tenant_id, id) ON DELETE SET NULL (assigned_agent_id);
    END IF;
END;
$$;

ALTER TABLE exec_coordination_runs
    ADD COLUMN IF NOT EXISTS cost_usd numeric(12,6) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS rate_limited_calls integer NOT NULL DEFAULT 0;

ALTER TABLE exec_coordination_steps
    ADD COLUMN IF NOT EXISTS retried_from_step_id uuid,
    ADD COLUMN IF NOT EXISTS actual_cost_usd numeric(12,6),
    ADD COLUMN IF NOT EXISTS cost_source text NOT NULL DEFAULT 'unavailable',
    ADD COLUMN IF NOT EXISTS http_status integer,
    ADD COLUMN IF NOT EXISTS rate_limited_count integer NOT NULL DEFAULT 0;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_steps_retried_from_fk') THEN
        ALTER TABLE exec_coordination_steps
            ADD CONSTRAINT exec_steps_retried_from_fk
            FOREIGN KEY (tenant_id, retried_from_step_id)
            REFERENCES exec_coordination_steps (tenant_id, id) ON DELETE SET NULL (retried_from_step_id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_steps_cost_source_check') THEN
        ALTER TABLE exec_coordination_steps
            ADD CONSTRAINT exec_steps_cost_source_check
            CHECK (cost_source IN ('provider_usage', 'unavailable'));
    END IF;
END;
$$;

-- ---------------------------------------------------------------------------------------------
-- 3. Proactive Intelligence Findings (extends exec_operational_alerts — zero duplicate tables)
-- ---------------------------------------------------------------------------------------------

ALTER TABLE exec_operational_alerts
    ADD COLUMN IF NOT EXISTS finding_type text NOT NULL DEFAULT 'risk',
    ADD COLUMN IF NOT EXISTS confidence text NOT NULL DEFAULT 'high',
    ADD COLUMN IF NOT EXISTS evidence_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS recommended_action text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS responsible_executive_id uuid,
    ADD COLUMN IF NOT EXISTS requires_founder_approval boolean NOT NULL DEFAULT false;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_operational_alerts_alert_kind_check') THEN
        ALTER TABLE exec_operational_alerts DROP CONSTRAINT exec_operational_alerts_alert_kind_check;
    END IF;
    ALTER TABLE exec_operational_alerts
        ADD CONSTRAINT exec_operational_alerts_alert_kind_check
        CHECK (alert_kind IN (
            'overdue_task', 'blocked_okr', 'overdue_okr', 'failed_step',
            'escalated_run', 'pending_approval', 'provider_failure',
            'project_delay', 'unassigned_work', 'repeated_failure',
            'department_bottleneck', 'dependency_conflict', 'resource_constraint',
            'emerging_risk', 'opportunity', 'priority_change'
        ));

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_alerts_finding_type_check') THEN
        ALTER TABLE exec_operational_alerts
            ADD CONSTRAINT exec_alerts_finding_type_check
            CHECK (finding_type IN (
                'risk', 'bottleneck', 'delay', 'conflict',
                'resource', 'opportunity', 'priority_change', 'approval'
            ));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_alerts_confidence_check') THEN
        ALTER TABLE exec_operational_alerts
            ADD CONSTRAINT exec_alerts_confidence_check
            CHECK (confidence IN ('high', 'medium', 'low'));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'exec_alerts_resp_exec_fk') THEN
        ALTER TABLE exec_operational_alerts
            ADD CONSTRAINT exec_alerts_resp_exec_fk
            FOREIGN KEY (tenant_id, responsible_executive_id)
            REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (responsible_executive_id);
    END IF;
END;
$$;
