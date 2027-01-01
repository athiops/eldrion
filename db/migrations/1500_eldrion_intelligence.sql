-- Eldrion Phase 2: Scoped Intelligence Core (provenance, long-term memories, explicit cross-workspace shares).
-- Range 1500+ (additive only; extends existing Demarly kb_* tables without duplicating RAG or storage).

-- ---------------------------------------------------------------------------------------------
-- 1. Provenance metadata on existing kb_pages & kb_records
-- ---------------------------------------------------------------------------------------------

ALTER TABLE kb_pages
    ADD COLUMN IF NOT EXISTS provenance text NOT NULL DEFAULT 'user_provided',
    ADD COLUMN IF NOT EXISTS confidence text,
    ADD COLUMN IF NOT EXISTS verified_by uuid REFERENCES users (id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS verified_at timestamptz,
    ADD COLUMN IF NOT EXISTS source_ref text;

ALTER TABLE kb_records
    ADD COLUMN IF NOT EXISTS provenance text NOT NULL DEFAULT 'user_provided',
    ADD COLUMN IF NOT EXISTS source_ref text;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'kb_pages_provenance_check') THEN
        ALTER TABLE kb_pages
            ADD CONSTRAINT kb_pages_provenance_check
            CHECK (provenance IN ('verified', 'user_provided', 'agent_suggestion', 'approved_decision'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'kb_pages_confidence_check') THEN
        ALTER TABLE kb_pages
            ADD CONSTRAINT kb_pages_confidence_check
            CHECK (confidence IS NULL OR confidence IN ('high', 'medium', 'low'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'kb_records_provenance_check') THEN
        ALTER TABLE kb_records
            ADD CONSTRAINT kb_records_provenance_check
            CHECK (provenance IN ('verified', 'user_provided', 'agent_suggestion', 'approved_decision'));
    END IF;
END $$;

-- ---------------------------------------------------------------------------------------------
-- 2. Tenant-scoped long-term memories
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS intel_memories (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id        uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id        text NOT NULL UNIQUE,
    scope            text NOT NULL CHECK (scope IN ('personal', 'company')),
    provenance       text NOT NULL DEFAULT 'user_provided'
                     CHECK (provenance IN ('verified', 'user_provided', 'agent_suggestion', 'approved_decision')),
    confidence       text CHECK (confidence IS NULL OR confidence IN ('high', 'medium', 'low')),
    title            text NOT NULL,
    body             text NOT NULL,
    tags             text[] NOT NULL DEFAULT '{}',
    source_page_id   uuid,
    source_task_id   uuid,
    source_ref       text,
    tsv              tsvector GENERATED ALWAYS AS (
                         setweight(to_tsvector('english', coalesce(title, '')), 'A')
                         || setweight(to_tsvector('english', coalesce(body, '')), 'B')
                     ) STORED,
    embedding        vector,
    embedding_model  text,
    created_by_type  text NOT NULL DEFAULT 'user'
                     CHECK (created_by_type IN ('user', 'agent', 'executive', 'system')),
    created_by_id    uuid,
    verified_by      uuid REFERENCES users (id) ON DELETE SET NULL,
    verified_at      timestamptz,
    archived_at      timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, source_page_id) REFERENCES kb_pages (tenant_id, id) ON DELETE SET NULL (source_page_id),
    FOREIGN KEY (tenant_id, source_task_id) REFERENCES work_tasks (tenant_id, id) ON DELETE SET NULL (source_task_id)
);
CREATE INDEX IF NOT EXISTS intel_memories_tenant_active_idx
    ON intel_memories (tenant_id, scope, created_at DESC) WHERE archived_at IS NULL;
CREATE INDEX IF NOT EXISTS intel_memories_tsv_idx ON intel_memories USING gin (tsv);

DROP TRIGGER IF EXISTS intel_memories_updated_at ON intel_memories;
CREATE TRIGGER intel_memories_updated_at BEFORE UPDATE ON intel_memories
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Enforce that a memory's scope ALWAYS matches its owning tenant's kind ('personal' | 'company').
CREATE OR REPLACE FUNCTION enforce_memory_scope_matches_tenant()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    t_kind text;
BEGIN
    SELECT kind INTO t_kind FROM tenants WHERE id = NEW.tenant_id;
    IF t_kind IS NULL THEN
        RAISE EXCEPTION 'tenant % does not exist', NEW.tenant_id;
    END IF;
    IF NEW.scope <> t_kind THEN
        RAISE EXCEPTION 'memory scope % does not match tenant kind %', NEW.scope, t_kind
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS intel_memories_scope_guard ON intel_memories;
CREATE TRIGGER intel_memories_scope_guard
    BEFORE INSERT OR UPDATE OF tenant_id, scope ON intel_memories
    FOR EACH ROW EXECUTE FUNCTION enforce_memory_scope_matches_tenant();

-- ---------------------------------------------------------------------------------------------
-- 3. Explicit, read-only, revocable cross-workspace resource shares
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS intel_resource_shares (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id   uuid NOT NULL REFERENCES organizations (id) ON DELETE CASCADE,
    source_tenant_id  uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    target_tenant_id  uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    resource_type     text NOT NULL CHECK (resource_type IN ('kb_page', 'memory')),
    resource_id       uuid NOT NULL,
    mode              text NOT NULL DEFAULT 'read' CHECK (mode IN ('read')),
    granted_by        uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    reason            text NOT NULL DEFAULT '',
    expires_at        timestamptz,
    revoked_at        timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CHECK (source_tenant_id <> target_tenant_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS intel_shares_active_uq
    ON intel_resource_shares (source_tenant_id, target_tenant_id, resource_type, resource_id)
    WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS intel_shares_target_active_idx
    ON intel_resource_shares (target_tenant_id, resource_type)
    WHERE revoked_at IS NULL;
