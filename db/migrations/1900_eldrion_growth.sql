-- Eldrion Phase 5 — Department A: Growth, Market Intelligence & Revenue Pipeline.
-- Range 1900+ (strictly additive & idempotent; company workspaces only via enforce_company_tenant_only()).
-- Reuses existing `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives`,
-- `exec_decisions`, `activity_log`, and `work_projects`.

CREATE TABLE IF NOT EXISTS growth_markets (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id               uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    name                    text NOT NULL,
    industry                text NOT NULL,
    geography               text NOT NULL DEFAULT 'india' CHECK (geography IN ('india', 'international', 'global')),
    demand_summary          text NOT NULL DEFAULT '',
    addressable_market_usd  numeric(16,2),
    methodology             text NOT NULL DEFAULT '',
    data_provenance         text NOT NULL DEFAULT 'ai_estimate'
                            CHECK (data_provenance IN ('verified', 'user_provided', 'ai_estimate')),
    source_url              text NOT NULL DEFAULT '',
    verified_at             timestamptz,
    created_by              uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);
DROP TRIGGER IF EXISTS growth_markets_updated_at ON growth_markets;
CREATE TRIGGER growth_markets_updated_at BEFORE UPDATE ON growth_markets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_markets_company_guard ON growth_markets;
CREATE TRIGGER growth_markets_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_markets
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_competitors (
    id                          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                   uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    name                        text NOT NULL,
    website                     text NOT NULL DEFAULT '',
    positioning                 text NOT NULL DEFAULT '',
    pricing_notes               text NOT NULL DEFAULT '',
    strengths                   text NOT NULL DEFAULT '',
    market_gaps                 text NOT NULL DEFAULT '',
    differentiation_opportunity text NOT NULL DEFAULT '',
    source_url                  text NOT NULL DEFAULT '',
    data_provenance             text NOT NULL DEFAULT 'verified'
                                CHECK (data_provenance IN ('verified', 'user_provided', 'ai_estimate')),
    verified_at                 timestamptz,
    created_at                  timestamptz NOT NULL DEFAULT now(),
    updated_at                  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);
DROP TRIGGER IF EXISTS growth_competitors_updated_at ON growth_competitors;
CREATE TRIGGER growth_competitors_updated_at BEFORE UPDATE ON growth_competitors
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_competitors_company_guard ON growth_competitors;
CREATE TRIGGER growth_competitors_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_competitors
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_companies (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    name              text NOT NULL,
    website           text NOT NULL DEFAULT '',
    normalized_domain text NOT NULL DEFAULT '',
    industry          text NOT NULL DEFAULT '',
    country           text NOT NULL DEFAULT '',
    location          text NOT NULL DEFAULT '',
    company_size      text NOT NULL DEFAULT '',
    icp_fit_notes     text NOT NULL DEFAULT '',
    source_url        text NOT NULL DEFAULT '',
    data_provenance   text NOT NULL DEFAULT 'verified'
                      CHECK (data_provenance IN ('verified', 'user_provided', 'ai_estimate')),
    confidence        text NOT NULL DEFAULT 'medium' CHECK (confidence IN ('high', 'medium', 'low')),
    discovery_date    date NOT NULL DEFAULT CURRENT_DATE,
    last_verified_at  timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS growth_companies_domain_dedupe_idx
    ON growth_companies (tenant_id, normalized_domain)
    WHERE length(btrim(normalized_domain)) > 0;
DROP TRIGGER IF EXISTS growth_companies_updated_at ON growth_companies;
CREATE TRIGGER growth_companies_updated_at BEFORE UPDATE ON growth_companies
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_companies_company_guard ON growth_companies;
CREATE TRIGGER growth_companies_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_companies
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_contacts (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL,
    company_id          uuid NOT NULL,
    full_name           text NOT NULL,
    role_title          text NOT NULL DEFAULT '',
    email               text NOT NULL DEFAULT '',
    is_decision_maker   boolean NOT NULL DEFAULT false,
    source_url          text NOT NULL DEFAULT '',
    verification_status text NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('unverified', 'verified', 'stale', 'invalid')),
    last_verified_at    timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS growth_contacts_email_dedupe_idx
    ON growth_contacts (tenant_id, company_id, lower(email))
    WHERE length(btrim(email)) > 0;
DROP TRIGGER IF EXISTS growth_contacts_updated_at ON growth_contacts;
CREATE TRIGGER growth_contacts_updated_at BEFORE UPDATE ON growth_contacts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS growth_offers (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id          uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    name               text NOT NULL,
    description        text NOT NULL DEFAULT '',
    target_segment     text NOT NULL DEFAULT '',
    billing_model      text NOT NULL DEFAULT 'monthly'
                       CHECK (billing_model IN ('one_time', 'monthly', 'annual', 'retainer', 'milestone')),
    price_usd          numeric(14,2) NOT NULL CHECK (price_usd >= 0),
    estimated_cost_usd numeric(14,2) NOT NULL DEFAULT 0 CHECK (estimated_cost_usd >= 0),
    status             text NOT NULL DEFAULT 'active' CHECK (status IN ('draft', 'active', 'retired')),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);
DROP TRIGGER IF EXISTS growth_offers_updated_at ON growth_offers;
CREATE TRIGGER growth_offers_updated_at BEFORE UPDATE ON growth_offers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_offers_company_guard ON growth_offers;
CREATE TRIGGER growth_offers_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_offers
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_pipeline_items (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id               uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id               text NOT NULL UNIQUE,
    stage                   text NOT NULL DEFAULT 'target_company' CHECK (stage IN (
                                'market', 'industry', 'target_company', 'contact',
                                'qualified_lead', 'opportunity', 'proposal',
                                'negotiation', 'won', 'lost'
                            )),
    title                   text NOT NULL,
    market_id               uuid,
    company_id              uuid,
    contact_id              uuid,
    offer_id                uuid,
    owner_executive_id      uuid,
    decision_id             uuid,
    fit_score               smallint NOT NULL DEFAULT 0 CHECK (fit_score BETWEEN 0 AND 25),
    demand_score            smallint NOT NULL DEFAULT 0 CHECK (demand_score BETWEEN 0 AND 25),
    budget_score            smallint NOT NULL DEFAULT 0 CHECK (budget_score BETWEEN 0 AND 25),
    signal_score            smallint NOT NULL DEFAULT 0 CHECK (signal_score BETWEEN 0 AND 25),
    confidence              text NOT NULL DEFAULT 'medium' CHECK (confidence IN ('high', 'medium', 'low')),
    evidence_summary        text NOT NULL DEFAULT '',
    source_url              text NOT NULL DEFAULT '',
    estimated_value_usd     numeric(14,2),
    estimated_cost_usd      numeric(14,2),
    recommended_next_action text NOT NULL DEFAULT '',
    follow_up_date          date,
    outcome_notes           text NOT NULL DEFAULT '',
    discovery_date          date NOT NULL DEFAULT CURRENT_DATE,
    last_verified_at        timestamptz,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    -- Hard DB guard: qualified leads and beyond require non-empty evidence_summary.
    CONSTRAINT growth_pipeline_qualified_needs_evidence
        CHECK (
            stage NOT IN ('qualified_lead', 'opportunity', 'proposal', 'negotiation', 'won')
            OR length(btrim(evidence_summary)) > 0
        ),
    FOREIGN KEY (tenant_id, market_id) REFERENCES growth_markets (tenant_id, id) ON DELETE SET NULL (market_id),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE SET NULL (company_id),
    FOREIGN KEY (tenant_id, contact_id) REFERENCES growth_contacts (tenant_id, id) ON DELETE SET NULL (contact_id),
    FOREIGN KEY (tenant_id, offer_id) REFERENCES growth_offers (tenant_id, id) ON DELETE SET NULL (offer_id),
    FOREIGN KEY (tenant_id, owner_executive_id)
        REFERENCES exec_executives (tenant_id, id) ON DELETE SET NULL (owner_executive_id),
    FOREIGN KEY (tenant_id, decision_id)
        REFERENCES exec_decisions (tenant_id, id) ON DELETE SET NULL (decision_id)
);
CREATE INDEX IF NOT EXISTS growth_pipeline_tenant_stage_idx
    ON growth_pipeline_items (tenant_id, stage, follow_up_date NULLS LAST);
DROP TRIGGER IF EXISTS growth_pipeline_updated_at ON growth_pipeline_items;
CREATE TRIGGER growth_pipeline_updated_at BEFORE UPDATE ON growth_pipeline_items
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_pipeline_company_guard ON growth_pipeline_items;
CREATE TRIGGER growth_pipeline_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_pipeline_items
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_outreach_drafts (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    pipeline_item_id  uuid,
    contact_id        uuid,
    channel           text NOT NULL DEFAULT 'email' CHECK (channel IN ('email', 'linkedin', 'call_script', 'proposal')),
    subject           text NOT NULL,
    subject_hash      text NOT NULL,
    body_text         text NOT NULL,
    tone              text NOT NULL DEFAULT 'professional',
    status            text NOT NULL DEFAULT 'draft'
                      CHECK (status IN ('draft', 'pending_approval', 'approved', 'sent', 'rejected')),
    decision_id       uuid,
    sent_at           timestamptz,
    created_by        uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (pipeline_item_id),
    FOREIGN KEY (tenant_id, contact_id) REFERENCES growth_contacts (tenant_id, id) ON DELETE SET NULL (contact_id),
    FOREIGN KEY (tenant_id, decision_id) REFERENCES exec_decisions (tenant_id, id) ON DELETE SET NULL (decision_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS growth_outreach_dedupe_idx
    ON growth_outreach_drafts (tenant_id, contact_id, subject_hash)
    WHERE contact_id IS NOT NULL AND status <> 'rejected';
DROP TRIGGER IF EXISTS growth_outreach_updated_at ON growth_outreach_drafts;
CREATE TRIGGER growth_outreach_updated_at BEFORE UPDATE ON growth_outreach_drafts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_outreach_company_guard ON growth_outreach_drafts;
CREATE TRIGGER growth_outreach_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_outreach_drafts
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

-- Strictly separates booked, invoiced, collected, and renewal revenue records.
CREATE TABLE IF NOT EXISTS growth_revenue_ledger (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id         uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id         text NOT NULL UNIQUE,
    entry_kind        text NOT NULL CHECK (entry_kind IN ('booked', 'invoiced', 'collected', 'renewal')),
    pipeline_item_id  uuid,
    company_id        uuid,
    description       text NOT NULL,
    amount_usd        numeric(14,2) NOT NULL CHECK (amount_usd >= 0),
    cost_usd          numeric(14,2) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
    status            text NOT NULL DEFAULT 'open'
                      CHECK (status IN ('open', 'partial', 'paid', 'overdue', 'renewed', 'churned')),
    due_date          date,
    renewal_date      date,
    evidence_ref      text NOT NULL DEFAULT '',
    recorded_by       uuid REFERENCES users (id) ON DELETE SET NULL,
    recorded_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    -- Hard DB guard: collected payments must cite verifiable payment evidence.
    CONSTRAINT growth_revenue_collected_needs_evidence
        CHECK (entry_kind <> 'collected' OR length(btrim(evidence_ref)) > 0),
    FOREIGN KEY (tenant_id, pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (pipeline_item_id),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE SET NULL (company_id)
);
CREATE INDEX IF NOT EXISTS growth_revenue_tenant_kind_idx
    ON growth_revenue_ledger (tenant_id, entry_kind, status, recorded_at DESC);
DROP TRIGGER IF EXISTS growth_revenue_company_guard ON growth_revenue_ledger;
CREATE TRIGGER growth_revenue_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_revenue_ledger
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();
