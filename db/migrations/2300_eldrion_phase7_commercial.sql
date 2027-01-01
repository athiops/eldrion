-- Eldrion Phase 7 Checkpoint 1: Commercial Readiness.
-- Range 2300+ (strictly additive & idempotent; company workspaces only via enforce_company_tenant_only()).
-- Adds structured commercial package fields, multi-line delivery costs (labor + infra + third-party),
-- payment milestones, pricing approval gate, benchmark provenance, and expanded financial ledger kinds
-- (strictly separating forecast, proposed, booked, invoiced, collected, refund, delivery_cost, operating_cost).

ALTER TABLE growth_offers
    ADD COLUMN IF NOT EXISTS package_key text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS service_category text NOT NULL DEFAULT 'other',
    ADD COLUMN IF NOT EXISTS currency text NOT NULL DEFAULT 'USD',
    ADD COLUMN IF NOT EXISTS price_inr numeric(14,2),
    ADD COLUMN IF NOT EXISTS icp_summary text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS target_industries text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS company_size_fit text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS business_problem text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS buying_signals text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS customer_outcomes text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS deliverables text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS exclusions text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS timeline_weeks smallint NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS infra_cost_usd numeric(14,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS third_party_cost_usd numeric(14,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS payment_milestones jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS delivery_risks text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS differentiation text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS pricing_status text NOT NULL DEFAULT 'estimate',
    ADD COLUMN IF NOT EXISTS benchmark_sources text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS pricing_decision_id uuid,
    ADD COLUMN IF NOT EXISTS pricing_approval_status text NOT NULL DEFAULT 'draft',
    ADD COLUMN IF NOT EXISTS requires_founder_approval boolean NOT NULL DEFAULT true;

CREATE UNIQUE INDEX IF NOT EXISTS growth_offers_package_key_uidx
    ON growth_offers (tenant_id, package_key)
    WHERE length(btrim(package_key)) > 0;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_service_category_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_service_category_check
            CHECK (service_category IN ('ai_workflow', 'custom_software', 'automation_integration', 'advisory', 'other'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_currency_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_currency_check
            CHECK (currency IN ('USD', 'INR'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_price_inr_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_price_inr_check
            CHECK (price_inr IS NULL OR price_inr >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_timeline_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_timeline_check
            CHECK (timeline_weeks >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_infra_cost_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_infra_cost_check
            CHECK (infra_cost_usd >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_third_party_cost_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_third_party_cost_check
            CHECK (third_party_cost_usd >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_pricing_status_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_pricing_status_check
            CHECK (pricing_status IN ('estimate', 'benchmark_backed', 'validated_market'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_validated_needs_basis') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_validated_needs_basis
            CHECK (pricing_status <> 'validated_market' OR length(btrim(evidence_basis)) > 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_pricing_approval_status_check') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_pricing_approval_status_check
            CHECK (pricing_approval_status IN ('draft', 'pending_approval', 'approved', 'rejected'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_offers_pricing_decision_fk') THEN
        ALTER TABLE growth_offers
            ADD CONSTRAINT growth_offers_pricing_decision_fk
            FOREIGN KEY (tenant_id, pricing_decision_id)
            REFERENCES exec_decisions (tenant_id, id) ON DELETE SET NULL (pricing_decision_id);
    END IF;
END;
$$;

-- Expand growth_revenue_ledger entry kinds for complete financial separation.
ALTER TABLE growth_revenue_ledger
    DROP CONSTRAINT IF EXISTS growth_revenue_ledger_entry_kind_check;
ALTER TABLE growth_revenue_ledger
    ADD CONSTRAINT growth_revenue_ledger_entry_kind_check
    CHECK (entry_kind IN (
        'booked', 'invoiced', 'collected', 'renewal',
        'refund', 'operating_cost', 'delivery_cost', 'forecast', 'proposed'
    ));

-- Collected payments AND refunds MUST cite verifiable transaction evidence.
ALTER TABLE growth_revenue_ledger
    DROP CONSTRAINT IF EXISTS growth_revenue_collected_needs_evidence;
ALTER TABLE growth_revenue_ledger
    ADD CONSTRAINT growth_revenue_collected_needs_evidence
    CHECK (entry_kind NOT IN ('collected', 'refund') OR length(btrim(evidence_ref)) > 0);
