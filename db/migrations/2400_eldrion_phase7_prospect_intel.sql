-- Eldrion Phase 7 Checkpoint 2: Prospect Intelligence & Agent Research Orchestration.
-- Range 2400+ (strictly additive & idempotent; company workspaces only via enforce_company_tenant_only()).
-- Reuses existing `exec_coordination_runs`, `exec_coordination_steps`, `growth_companies`,
-- `growth_pipeline_items`, `growth_offers`, `agents`, and `activity_log`.

ALTER TABLE growth_companies
    ADD COLUMN IF NOT EXISTS company_description text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS geography_bucket text NOT NULL DEFAULT 'other',
    ADD COLUMN IF NOT EXISTS official_contact_channel text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS verified_public_contact text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS contact_verification_status text NOT NULL DEFAULT 'unverified',
    ADD COLUMN IF NOT EXISTS decision_maker_role text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS evidence_summary text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS analyst_hypothesis text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS growth_signals text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS recommended_offer_key text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS qualification_status text NOT NULL DEFAULT 'unqualified',
    ADD COLUMN IF NOT EXISTS evidence_expiry_days smallint NOT NULL DEFAULT 90,
    ADD COLUMN IF NOT EXISTS research_status text NOT NULL DEFAULT 'not_started';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_companies_geo_bucket_check') THEN
        ALTER TABLE growth_companies
            ADD CONSTRAINT growth_companies_geo_bucket_check
            CHECK (geography_bucket IN ('chennai', 'bengaluru', 'hosur', 'rest_of_india', 'international', 'other'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_companies_contact_ver_check') THEN
        ALTER TABLE growth_companies
            ADD CONSTRAINT growth_companies_contact_ver_check
            CHECK (contact_verification_status IN ('unverified', 'verified', 'stale', 'none_public'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_companies_qual_status_check') THEN
        ALTER TABLE growth_companies
            ADD CONSTRAINT growth_companies_qual_status_check
            CHECK (qualification_status IN ('unqualified', 'priority_a', 'priority_b', 'priority_c', 'disqualified'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_companies_expiry_check') THEN
        ALTER TABLE growth_companies
            ADD CONSTRAINT growth_companies_expiry_check
            CHECK (evidence_expiry_days BETWEEN 7 AND 365);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_companies_research_status_check') THEN
        ALTER TABLE growth_companies
            ADD CONSTRAINT growth_companies_research_status_check
            CHECK (research_status IN (
                'not_started', 'queued', 'running', 'completed',
                'insufficient_evidence', 'blocked_provider', 'failed'
            ));
    END IF;
END;
$$;

ALTER TABLE growth_pipeline_items
    ADD COLUMN IF NOT EXISTS score_breakdown jsonb NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS qualification_status text NOT NULL DEFAULT 'unqualified',
    ADD COLUMN IF NOT EXISTS missing_info text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS evidence_freshness_status text NOT NULL DEFAULT 'fresh',
    ADD COLUMN IF NOT EXISTS evidence_expiry_days smallint NOT NULL DEFAULT 90,
    ADD COLUMN IF NOT EXISTS analyst_hypothesis text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS total_score_100 smallint,
    ADD COLUMN IF NOT EXISTS decision_maker_role text NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS contact_channel text NOT NULL DEFAULT '';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_pipeline_qual_status_check') THEN
        ALTER TABLE growth_pipeline_items
            ADD CONSTRAINT growth_pipeline_qual_status_check
            CHECK (qualification_status IN ('unqualified', 'priority_a', 'priority_b', 'priority_c', 'disqualified'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_pipeline_freshness_check') THEN
        ALTER TABLE growth_pipeline_items
            ADD CONSTRAINT growth_pipeline_freshness_check
            CHECK (evidence_freshness_status IN ('fresh', 'expiring_soon', 'stale', 'missing'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'growth_pipeline_total_100_check') THEN
        ALTER TABLE growth_pipeline_items
            ADD CONSTRAINT growth_pipeline_total_100_check
            CHECK (total_score_100 IS NULL OR total_score_100 BETWEEN 0 AND 100);
    END IF;
END;
$$;

CREATE INDEX IF NOT EXISTS growth_companies_geo_qual_idx
    ON growth_companies (tenant_id, geography_bucket, qualification_status);

CREATE TABLE IF NOT EXISTS growth_prospect_claims (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    company_id          uuid NOT NULL,
    coordination_run_id uuid,
    coordination_step_id uuid,
    agent_name          text NOT NULL,
    role_key            text NOT NULL DEFAULT '',
    claim_type          text NOT NULL CHECK (claim_type IN (
                            'verified_fact', 'inference', 'unknown', 'insufficient_evidence'
                        )),
    statement           text NOT NULL,
    source_url          text NOT NULL DEFAULT '',
    confidence          text NOT NULL DEFAULT 'low' CHECK (confidence IN ('high', 'medium', 'low')),
    review_status       text NOT NULL DEFAULT 'pending_review' CHECK (review_status IN (
                            'pending_review', 'accepted', 'rejected', 'conflicting'
                        )),
    evidence_timestamp  timestamptz NOT NULL DEFAULT now(),
    created_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    -- Hard DB guard: externally sourced verified facts MUST carry a source_url.
    CONSTRAINT growth_claims_verified_needs_url
        CHECK (claim_type <> 'verified_fact' OR length(btrim(source_url)) > 0),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, coordination_run_id)
        REFERENCES exec_coordination_runs (tenant_id, id) ON DELETE SET NULL (coordination_run_id),
    FOREIGN KEY (tenant_id, coordination_step_id)
        REFERENCES exec_coordination_steps (tenant_id, id) ON DELETE SET NULL (coordination_step_id)
);
CREATE INDEX IF NOT EXISTS growth_claims_company_idx
    ON growth_prospect_claims (tenant_id, company_id, created_at DESC);
DROP TRIGGER IF EXISTS growth_claims_company_guard ON growth_prospect_claims;
CREATE TRIGGER growth_claims_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_prospect_claims
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_prospect_research_runs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    company_id          uuid NOT NULL,
    pipeline_item_id    uuid,
    coordination_run_id uuid NOT NULL,
    execution_mode      text NOT NULL CHECK (execution_mode IN ('live_llm', 'mocked_test', 'provider_blocked')),
    status              text NOT NULL DEFAULT 'queued' CHECK (status IN (
                            'queued', 'running', 'completed',
                            'insufficient_evidence', 'blocked_provider', 'failed'
                        )),
    ceo_recommendation  text NOT NULL DEFAULT '',
    conflict_notes      text NOT NULL DEFAULT '',
    missing_info        text[] NOT NULL DEFAULT '{}',
    error_message       text NOT NULL DEFAULT '',
    created_by          uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (pipeline_item_id),
    FOREIGN KEY (tenant_id, coordination_run_id)
        REFERENCES exec_coordination_runs (tenant_id, id) ON DELETE CASCADE
);
DROP TRIGGER IF EXISTS growth_research_runs_updated_at ON growth_prospect_research_runs;
CREATE TRIGGER growth_research_runs_updated_at BEFORE UPDATE ON growth_prospect_research_runs
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS growth_research_runs_company_guard ON growth_prospect_research_runs;
CREATE TRIGGER growth_research_runs_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_prospect_research_runs
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();

CREATE TABLE IF NOT EXISTS growth_qualification_history (
    id                        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                 uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    company_id                uuid NOT NULL,
    pipeline_item_id          uuid,
    previous_status           text NOT NULL DEFAULT 'unqualified',
    new_status                text NOT NULL,
    previous_score            smallint,
    new_score                 smallint NOT NULL CHECK (new_score BETWEEN 0 AND 100),
    evidence_freshness_status text NOT NULL DEFAULT 'fresh',
    reason                    text NOT NULL DEFAULT '',
    changed_by                uuid REFERENCES users (id) ON DELETE SET NULL,
    created_at                timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, company_id) REFERENCES growth_companies (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, pipeline_item_id)
        REFERENCES growth_pipeline_items (tenant_id, id) ON DELETE SET NULL (pipeline_item_id)
);
CREATE INDEX IF NOT EXISTS growth_qual_hist_company_idx
    ON growth_qualification_history (tenant_id, company_id, created_at DESC);
DROP TRIGGER IF EXISTS growth_qual_hist_company_guard ON growth_qualification_history;
CREATE TRIGGER growth_qual_hist_company_guard BEFORE INSERT OR UPDATE OF tenant_id ON growth_qualification_history
    FOR EACH ROW EXECUTE FUNCTION enforce_company_tenant_only();
