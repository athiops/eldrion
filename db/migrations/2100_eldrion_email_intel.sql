-- Eldrion Phase 5 — Department C: Unified Personal & Company Email Intelligence.
-- Range 2100+ (strictly additive & idempotent; supports BOTH `personal` and `company` tenants
-- with composite `(tenant_id, id)` foreign keys preventing any cross-workspace linkage).
-- Reuses `secrets` (encrypted OAuth tokens), `approvals` (CAS human send gates), `activity_log`,
-- `intelligence` (`wrap_untrusted`), and `growth_pipeline_items` (Workflow B).

CREATE TABLE IF NOT EXISTS email_accounts (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    provider          text NOT NULL CHECK (provider IN ('gmail', 'outlook', 'local_test')),
    address           text NOT NULL,
    display_name      text NOT NULL DEFAULT '',
    oauth_secret_key  text NOT NULL DEFAULT '',
    scopes            text[] NOT NULL DEFAULT '{}',
    autonomy_level    smallint NOT NULL DEFAULT 2 CHECK (autonomy_level BETWEEN 0 AND 4),
    status            text NOT NULL DEFAULT 'connected'
                      CHECK (status IN ('connected', 'pending_oauth', 'revoked', 'error', 'disconnected')),
    last_sync_at      timestamptz,
    created_by        uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS email_accounts_tenant_addr_idx
    ON email_accounts (tenant_id, lower(address));
DROP TRIGGER IF EXISTS email_accounts_updated_at ON email_accounts;
CREATE TRIGGER email_accounts_updated_at BEFORE UPDATE ON email_accounts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS email_threads (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id             uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    account_id            uuid NOT NULL,
    provider_thread_id    text NOT NULL,
    subject               text NOT NULL,
    priority              text NOT NULL DEFAULT 'informational' CHECK (priority IN (
                              'urgent', 'important', 'requires_reply', 'follow_up', 'informational', 'low_priority'
                          )),
    category              text NOT NULL DEFAULT 'general',
    summary               text NOT NULL DEFAULT '',
    is_phishing_suspect   boolean NOT NULL DEFAULT false,
    phishing_signals      jsonb NOT NULL DEFAULT '[]'::jsonb,
    untrusted_flags       text[] NOT NULL DEFAULT '{}',
    action_items          jsonb NOT NULL DEFAULT '[]'::jsonb,
    opportunity_detected  boolean NOT NULL DEFAULT false,
    deadline_at           timestamptz,
    unread_count          integer NOT NULL DEFAULT 1,
    status                text NOT NULL DEFAULT 'open'
                          CHECK (status IN ('open', 'replied', 'snoozed', 'archived', 'quarantined')),
    last_message_at       timestamptz NOT NULL DEFAULT now(),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, account_id, provider_thread_id),
    FOREIGN KEY (tenant_id, account_id) REFERENCES email_accounts (tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS email_threads_tenant_priority_idx
    ON email_threads (tenant_id, priority, last_message_at DESC);
DROP TRIGGER IF EXISTS email_threads_updated_at ON email_threads;
CREATE TRIGGER email_threads_updated_at BEFORE UPDATE ON email_threads
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS email_messages (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id            uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    account_id           uuid NOT NULL,
    thread_id            uuid NOT NULL,
    provider_message_id  text NOT NULL,
    direction            text NOT NULL DEFAULT 'inbound' CHECK (direction IN ('inbound', 'outbound')),
    sender               text NOT NULL,
    recipients           text[] NOT NULL DEFAULT '{}',
    subject              text NOT NULL,
    body_text            text NOT NULL DEFAULT '',
    untrusted_flags      text[] NOT NULL DEFAULT '{}',
    received_at          timestamptz NOT NULL DEFAULT now(),
    created_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, account_id, provider_message_id),
    FOREIGN KEY (tenant_id, account_id) REFERENCES email_accounts (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, thread_id) REFERENCES email_threads (tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS email_drafts (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id            uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    account_id           uuid NOT NULL,
    thread_id            uuid,
    tone                 text NOT NULL DEFAULT 'professional' CHECK (tone IN (
                             'professional', 'formal', 'friendly', 'concise',
                             'technical', 'client_facing', 'academic'
                         )),
    recipient            text NOT NULL,
    subject              text NOT NULL,
    body_text            text NOT NULL,
    idempotency_key      text NOT NULL,
    status               text NOT NULL DEFAULT 'draft'
                         CHECK (status IN ('draft', 'pending_approval', 'approved', 'sent', 'rejected')),
    approval_id          uuid,
    provider_message_id  text,
    sent_at              timestamptz,
    created_by           uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, account_id, idempotency_key),
    FOREIGN KEY (tenant_id, account_id) REFERENCES email_accounts (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, thread_id) REFERENCES email_threads (tenant_id, id) ON DELETE SET NULL (thread_id),
    FOREIGN KEY (tenant_id, approval_id) REFERENCES approvals (tenant_id, id) ON DELETE SET NULL (approval_id)
);
DROP TRIGGER IF EXISTS email_drafts_updated_at ON email_drafts;
CREATE TRIGGER email_drafts_updated_at BEFORE UPDATE ON email_drafts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS email_followups (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id        uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    account_id       uuid NOT NULL,
    thread_id        uuid NOT NULL,
    promised_action  text NOT NULL DEFAULT '',
    due_date         date NOT NULL,
    status           text NOT NULL DEFAULT 'open'
                     CHECK (status IN ('open', 'drafted', 'completed', 'cancelled')),
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, account_id) REFERENCES email_accounts (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, thread_id) REFERENCES email_threads (tenant_id, id) ON DELETE CASCADE
);
DROP TRIGGER IF EXISTS email_followups_updated_at ON email_followups;
CREATE TRIGGER email_followups_updated_at BEFORE UPDATE ON email_followups
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
