-- Eldrion Phase 6: Revenue Generation & Profitability Engine.
-- Range 2200+ (strictly additive & idempotent; company workspaces only via enforce_company_tenant_only()).
-- Separates ACTUAL commercial records from SIMULATED test/demo records strictly at schema level.

ALTER TABLE growth_offers
    ADD COLUMN IF NOT EXISTS target_margin_pct numeric(5,2) NOT NULL DEFAULT 60,
    ADD COLUMN IF NOT EXISTS delivery_hours_est numeric(8,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS evidence_basis text NOT NULL DEFAULT '';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_margin_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_margin_check CHECK (target_margin_pct BETWEEN 0 AND 100);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_hours_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_hours_check CHECK (delivery_hours_est >= 0);
    END IF;
END;
$$;

ALTER TABLE growth_pipeline_items
    ADD COLUMN IF NOT EXISTS is_simulated boolean NOT NULL DEFAULT false;

ALTER TABLE growth_outreach_drafts
    ADD COLUMN IF NOT EXISTS is_simulated boolean NOT NULL DEFAULT false;

ALTER TABLE growth_revenue_ledger
    ADD COLUMN IF NOT EXISTS is_simulated boolean NOT NULL DEFAULT false;

CREATE INDEX IF NOT EXISTS growth_pipeline_real_idx
    ON growth_pipeline_items (tenant_id, is_simulated, stage);
CREATE INDEX IF NOT EXISTS growth_revenue_real_idx
    ON growth_revenue_ledger (tenant_id, is_simulated, entry_kind, status);

CREATE TABLE IF NOT EXISTS growth_retention_accounts (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    company_id          uuid NOT NULL,
    offer_id            uuid,
    contract_value_usd  numeric(14,2) NOT NULL DEFAULT 0 CHECK (contract_value_usd >= 0),
    billing_cycle       text NOT NULL DEFAULT 'monthly'
                        CHECK (billing_cycle IN ('monthly', 'quarterly', 'annual', 'milestone')),
    renewal_date        date,
    health_status       text NOT NULL DEFAULT 'healthy'
                        CHECK (health_status IN ('healthy', 'at_risk', 'expanding', 'churned')),
    risk_reason         text NOT NULL DEFAULT '',
    expansion_note      text NOT NULL DEFAULT '',
    evidence_ref        text NOT NULL DEFAULT '',
    is_simulated        boolean NOT NULL DEFAULT false,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, company_id, is_simulated),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, offer_id) REFERENCES growth_offers (tenant_id, id) ON DELETE SET NULL (offer_id)
);
CREATE INDEX IF NOT EXISTS growth_retention_renewal_idx
    ON growth_retention_accounts (tenant_id, is_simulated, renewal_date NULLS LAST);
DROP TRIGGER IF EXISTS growth_retention_updated_at ON growth_retention_accounts;
CREATE TRIGGER growth_retention_updated_at BEFORE UPDATE ON growth_retention_accounts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_retention_company_guard ON growth_retention_accounts;
CREATE TRIGGER growth_retention_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_retention_accounts
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();
