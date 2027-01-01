-- Eldrion Phase 7 Checkpoint 3: Sales Execution & Customer Conversion.
-- Range 2500+ (strictly additive & idempotent; company workspaces only via enforce_company_tenant_only()).
-- Reuses `growth_companies`, `growth_pipeline_items`, `growth_offers`, `growth_outreach_drafts`,
-- `exec_decisions`, `email_accounts`, `email_threads`, and `activity_log`.

CREATE TABLE IF NOT EXISTS growth_proposals (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id           text NOT NULL UNIQUE,
    proposal_group_id   uuid NOT NULL,
    version_number      integer NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    company_id          uuid NOT NULL,
    pipeline_item_id    uuid,
    offer_id            uuid,
    title               text NOT NULL,
    problem_evidence    text NOT NULL DEFAULT '',
    opportunity_summary text NOT NULL DEFAULT '',
    solution_scope      text NOT NULL DEFAULT '',
    deliverables        text[] NOT NULL DEFAULT '{}',
    exclusions          text[] NOT NULL DEFAULT '{}',
    timeline_weeks      smallint NOT NULL DEFAULT 0 CHECK (timeline_weeks >= 0),
    milestones          jsonb NOT NULL DEFAULT '[]'::jsonb,
    payment_schedule    jsonb NOT NULL DEFAULT '[]'::jsonb,
    currency            text NOT NULL DEFAULT 'INR' CHECK (currency IN ('INR', 'USD')),
    price_amount        numeric(14,2) NOT NULL CHECK (price_amount >= 0),
    discount_pct        numeric(5,2) NOT NULL DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 100),
    net_amount          numeric(14,2) NOT NULL CHECK (net_amount >= 0),
    labor_cost_usd      numeric(14,2) NOT NULL DEFAULT 0 CHECK (labor_cost_usd >= 0),
    infra_cost_usd      numeric(14,2) NOT NULL DEFAULT 0 CHECK (infra_cost_usd >= 0),
    third_party_cost_usd numeric(14,2) NOT NULL DEFAULT 0 CHECK (third_party_cost_usd >= 0),
    gross_margin_pct    numeric(5,2) NOT NULL DEFAULT 0,
    commercial_risks    text NOT NULL DEFAULT '',
    status              text NOT NULL DEFAULT 'draft' CHECK (status IN (
                            'draft', 'pending_approval', 'approved', 'delivered',
                            'accepted', 'rejected', 'expired', 'superseded'
                        )),
    valid_until         date,
    decision_id         uuid,
    approved_at         timestamptz,
    delivered_at        timestamptz,
    change_summary      text NOT NULL DEFAULT '',
    is_simulated        boolean NOT NULL DEFAULT false,
    created_by          uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, proposal_group_id, version_number),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (pipeline_item_id),
    FOREIGN KEY (tenant_id, offer_id) REFERENCES growth_offers (tenant_id, id) ON DELETE SET NULL (offer_id),
    FOREIGN KEY (tenant_id, decision_id) REFERENCES exec_decisions (tenant_id, id) ON DELETE SET NULL (decision_id)
);
CREATE INDEX IF NOT EXISTS growth_proposals_tenant_status_idx
    ON growth_proposals (tenant_id, is_simulated, status, created_at DESC);
DROP TRIGGER IF EXISTS growth_proposals_updated_at ON growth_proposals;
CREATE TRIGGER growth_proposals_updated_at BEFORE UPDATE ON growth_proposals
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_proposals_company_guard ON growth_proposals;
CREATE TRIGGER growth_proposals_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_proposals
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_quotations (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id           text NOT NULL UNIQUE,
    quote_group_id      uuid NOT NULL,
    version_number      integer NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    company_id          uuid NOT NULL,
    proposal_id         uuid,
    offer_id            uuid,
    currency            text NOT NULL DEFAULT 'INR' CHECK (currency IN ('INR', 'USD')),
    subtotal_amount     numeric(14,2) NOT NULL CHECK (subtotal_amount >= 0),
    discount_pct        numeric(5,2) NOT NULL DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 100),
    discount_amount     numeric(14,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    net_amount          numeric(14,2) NOT NULL CHECK (net_amount >= 0),
    labor_cost_usd      numeric(14,2) NOT NULL DEFAULT 0 CHECK (labor_cost_usd >= 0),
    infra_cost_usd      numeric(14,2) NOT NULL DEFAULT 0 CHECK (infra_cost_usd >= 0),
    third_party_cost_usd numeric(14,2) NOT NULL DEFAULT 0 CHECK (third_party_cost_usd >= 0),
    gross_margin_pct    numeric(5,2) NOT NULL DEFAULT 0,
    below_target_margin boolean NOT NULL DEFAULT false,
    payment_milestones  jsonb NOT NULL DEFAULT '[]'::jsonb,
    valid_until         date,
    status              text NOT NULL DEFAULT 'draft' CHECK (status IN (
                            'draft', 'pending_approval', 'approved', 'sent',
                            'accepted', 'rejected', 'expired', 'invalidated'
                        )),
    decision_id         uuid,
    approved_at         timestamptz,
    invalidation_reason text NOT NULL DEFAULT '',
    is_simulated        boolean NOT NULL DEFAULT false,
    created_by          uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, quote_group_id, version_number),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, proposal_id) REFERENCES growth_proposals (tenant_id, id) ON DELETE SET NULL (proposal_id),
    FOREIGN KEY (tenant_id, offer_id) REFERENCES growth_offers (tenant_id, id) ON DELETE SET NULL (offer_id),
    FOREIGN KEY (tenant_id, decision_id) REFERENCES exec_decisions (tenant_id, id) ON DELETE SET NULL (decision_id)
);
CREATE INDEX IF NOT EXISTS growth_quotations_tenant_status_idx
    ON growth_quotations (tenant_id, is_simulated, status, created_at DESC);
DROP TRIGGER IF EXISTS growth_quotations_updated_at ON growth_quotations;
CREATE TRIGGER growth_quotations_updated_at BEFORE UPDATE ON growth_quotations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_quotations_company_guard ON growth_quotations;
CREATE TRIGGER growth_quotations_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_quotations
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_sales_events (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    company_id        uuid NOT NULL,
    pipeline_item_id  uuid,
    outreach_id       uuid,
    proposal_id       uuid,
    email_thread_id   uuid,
    event_kind        text NOT NULL CHECK (event_kind IN (
                          'outreach_drafted', 'approval_pending', 'outreach_sent',
                          'reply_received', 'meeting_requested', 'meeting_completed',
                          'proposal_requested', 'proposal_delivered', 'negotiation',
                          'won', 'lost', 'no_response'
                      )),
    lost_reason       text NOT NULL DEFAULT '' CHECK (lost_reason IN (
                          '', 'price', 'timing', 'budget', 'missing_capability',
                          'competition', 'trust', 'poor_qualification', 'no_response'
                      )),
    summary           text NOT NULL,
    customer_response text NOT NULL DEFAULT '',
    objection_note    text NOT NULL DEFAULT '',
    evidence_ref      text NOT NULL DEFAULT '',
    is_simulated      boolean NOT NULL DEFAULT false,
    actor_id          uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    CONSTRAINT growth_sales_lost_needs_reason
        CHECK (event_kind <> 'lost' OR length(btrim(lost_reason)) > 0),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (pipeline_item_id),
    FOREIGN KEY (tenant_id, outreach_id)
        REFERENCES growth_outreach_drafts (tenant_id, id) ON DELETE SET NULL (outreach_id),
    FOREIGN KEY (tenant_id, proposal_id)
        REFERENCES growth_proposals (tenant_id, id) ON DELETE SET NULL (proposal_id),
    FOREIGN KEY (tenant_id, email_thread_id)
        REFERENCES email_threads (tenant_id, id) ON DELETE SET NULL (email_thread_id)
);
CREATE INDEX IF NOT EXISTS growth_sales_events_tenant_kind_idx
    ON growth_sales_events (tenant_id, is_simulated, event_kind, created_at DESC);
DROP TRIGGER IF EXISTS growth_sales_events_company_guard ON growth_sales_events;
CREATE TRIGGER growth_sales_events_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_sales_events
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

-- Append-only immutable decision/approval history for commercial objects.
CREATE TABLE IF NOT EXISTS growth_approval_history (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    entity_type text NOT NULL CHECK (entity_type IN ('proposal', 'quotation', 'outreach')),
    entity_id   uuid NOT NULL,
    action      text NOT NULL CHECK (action IN (
                    'created', 'submitted', 'approved', 'rejected',
                    'invalidated', 'delivered', 'sent_blocked', 'sent'
                )),
    decision_id uuid,
    actor_id    uuid REFERENCES users (id) ON DELETE SET NULL,
    note        text NOT NULL DEFAULT '',
    snapshot    jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS growth_approval_hist_entity_idx
    ON growth_approval_history (tenant_id, entity_type, entity_id, created_at DESC);

CREATE OR REPLACE FUNCTION prevent_growth_approval_history_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    -- Allow parent tenant ON DELETE CASCADE (GDPR/test cleanup), block all direct tampering.
    IF TG_OP = 'DELETE' AND NOT EXISTS (SELECT 1 FROM tenants WHERE id = OLD.tenant_id) THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'growth_approval_history is append-only and cannot be updated or deleted';
END;
$$;
DROP TRIGGER IF EXISTS growth_approval_history_immutable ON growth_approval_history;
CREATE TRIGGER growth_approval_history_immutable
    BEFORE UPDATE OR DELETE ON growth_approval_history
    FOR EACH ROW EXECUTE FUNCTION prevent_growth_approval_history_mutation();
DROP TRIGGER IF EXISTS growth_approval_history_company_guard ON growth_approval_history;
CREATE TRIGGER growth_approval_history_company_guard
    BEFORE INSERT ON growth_approval_history
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

-- Extend growth_outreach_drafts for Email Intelligence account attribution & follow-up tracking.
ALTER TABLE growth_outreach_drafts
    ADD COLUMN IF NOT EXISTS email_account_id uuid,
    ADD COLUMN IF NOT EXISTS email_thread_id uuid,
    ADD COLUMN IF NOT EXISTS sending_account_address text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS recipient_channel text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS send_blocked_reason text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS follow_up_due_date date,
    ADD COLUMN IF NOT EXISTS follow_up_sequence_step smallint NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS idempotency_key text NOT NULL DEFAULT '';

CREATE UNIQUE INDEX IF NOT EXISTS growth_outreach_idem_uidx
    ON growth_outreach_drafts (tenant_id, idempotency_key)
    WHERE length(btrim(idempotency_key)) > 0;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_outreach_email_acct_fk') THEN
        ALTER TABLE growth_outreach_drafts
            ADD CONSTRAINT growth_outreach_email_acct_fk
            FOREIGN KEY (tenant_id, email_account_id)
            REFERENCES email_accounts (tenant_id, id) ON DELETE SET NULL (email_account_id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_outreach_email_thread_fk') THEN
        ALTER TABLE growth_outreach_drafts
            ADD CONSTRAINT growth_outreach_email_thread_fk
            FOREIGN KEY (tenant_id, email_thread_id)
            REFERENCES email_threads (tenant_id, id) ON DELETE SET NULL (email_thread_id);
    END IF;
END;
$$;

ALTER TABLE growth_pipeline_items
    ADD COLUMN IF NOT EXISTS lost_reason text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS stalled_reason text NOT NULL DEFAULT '';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_pipeline_lost_reason_check') THEN
        ALTER TABLE growth_pipeline_items
            ADD CONSTRAINT growth_pipeline_lost_reason_check
            CHECK (lost_reason IN (
                '', 'price', 'timing', 'budget', 'missing_capability',
                'competition', 'trust', 'poor_qualification', 'no_response'
            ));
    END IF;
END;
$$;
