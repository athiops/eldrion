-- Eldrion Phase 7 Checkpoint 4: Unified External Agent Connection & Workforce Integration.
-- Range 2600+ (strictly additive & idempotent; supports BOTH personal and company workspaces
-- with strict tenant isolation via composite (tenant_id, id) foreign keys).
-- Reuses existing `agents`, `agent_links`, `connect_attempts`, `vps_devices`, `handoffs`,
-- `dept_departments`, `dept_agent_assignments`, `secrets`, and `activity_log`.

CREATE TABLE IF NOT EXISTS external_agent_policies (
    tenant_id              uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    agent_id               uuid NOT NULL,
    provider_key           text NOT NULL CHECK (provider_key IN (
                               'openai_dot', 'claude_duet', 'grok_bot', 'muse',
                               'claude_code', 'codex', 'hermes_cli',
                               'hermes', 'openclaw', 'custom'
                           )),
    allowed_departments    text[] NOT NULL DEFAULT '{}',
    allowed_revenue_tasks  text[] NOT NULL DEFAULT '{}',
    permission_scopes      text[] NOT NULL DEFAULT '{}',
    filesystem_restricted  boolean NOT NULL DEFAULT true,
    terminal_restricted    boolean NOT NULL DEFAULT true,
    external_send_allowed  boolean NOT NULL DEFAULT false,
    revoked_at             timestamptz,
    last_health_check_at   timestamptz,
    last_health_state      text NOT NULL DEFAULT 'unconfigured' CHECK (last_health_state IN (
                               'connected', 'pending', 'disconnected',
                               'unconfigured', 'unsupported', 'unhealthy'
                           )),
    last_error             text NOT NULL DEFAULT '',
    updated_by             uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, agent_id),
    -- Hard DB guard: external agents may NEVER autonomously send external comms.
    CONSTRAINT external_agent_no_autonomous_send CHECK (external_send_allowed = false),
    FOREIGN KEY (tenant_id, agent_id) REFERENCES agents (tenant_id, id) ON DELETE CASCADE
);
DROP TRIGGER IF EXISTS external_agent_policies_updated_at ON external_agent_policies;
CREATE TRIGGER external_agent_policies_updated_at BEFORE UPDATE ON external_agent_policies
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS external_agent_events (
    id                        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                 uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    agent_id                  uuid NOT NULL,
    link_id                   uuid,
    handoff_id                uuid,
    event_id                  text NOT NULL,
    event_kind                text NOT NULL CHECK (event_kind IN (
                                  'health_check', 'task_dispatched', 'result_ingested',
                                  'webhook_received', 'revoked', 'policy_updated', 'error'
                              )),
    signature_verified        boolean NOT NULL DEFAULT false,
    untrusted_payload_flagged boolean NOT NULL DEFAULT false,
    summary                   text NOT NULL DEFAULT '',
    created_at                timestamptz NOT NULL DEFAULT now(),
    -- Hard DB replay-prevention guard per tenant.
    UNIQUE (tenant_id, event_id),
    FOREIGN KEY (tenant_id, agent_id) REFERENCES agents (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, link_id) REFERENCES agent_links (tenant_id, id) ON DELETE SET NULL (link_id),
    FOREIGN KEY (tenant_id, handoff_id) REFERENCES handoffs (tenant_id, id) ON DELETE SET NULL (handoff_id)
);
CREATE INDEX IF NOT EXISTS external_agent_events_agent_idx
    ON external_agent_events (tenant_id, agent_id, created_at DESC);
