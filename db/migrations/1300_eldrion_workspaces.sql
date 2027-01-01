-- Eldrion Phase 0: multi-workspace organization model, RBAC, and autonomy policies.
-- Range 1300+ (additive only; never modifies Demarly migrations 0001-1220).
--
-- Design: Personal and Eldrion HQ are separate rows in `tenants` linked under one `organizations`
-- row. This reuses Demarly's existing tenant_id composite-key isolation across every module while
-- adding explicit organization hierarchy, RBAC memberships, and locked autonomy policy guardrails.

CREATE TABLE IF NOT EXISTS organizations (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name           text NOT NULL,
    slug           text NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,62}$'),
    owner_user_id  uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    status         text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended')),
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS organizations_slug_key ON organizations (slug);
DROP TRIGGER IF EXISTS organizations_updated_at ON organizations;
CREATE TRIGGER organizations_updated_at BEFORE UPDATE ON organizations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Link existing `tenants` rows into organizations and distinguish personal vs company workspaces.
ALTER TABLE tenants
    ADD COLUMN IF NOT EXISTS organization_id uuid REFERENCES organizations (id) ON DELETE RESTRICT;
ALTER TABLE tenants
    ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'company';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'tenants_kind_check'
    ) THEN
        ALTER TABLE tenants
            ADD CONSTRAINT tenants_kind_check CHECK (kind IN ('personal', 'company'));
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'tenants_personal_requires_owner'
    ) THEN
        ALTER TABLE tenants
            ADD CONSTRAINT tenants_personal_requires_owner
            CHECK (kind <> 'personal' OR owner_user_id IS NOT NULL);
    END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS tenants_one_personal_per_org_user
    ON tenants (organization_id, owner_user_id)
    WHERE organization_id IS NOT NULL AND kind = 'personal';
CREATE INDEX IF NOT EXISTS tenants_org_idx ON tenants (organization_id) WHERE organization_id IS NOT NULL;

-- Track the active workspace on password-mode sessions (nullable for full backward compatibility).
ALTER TABLE owner_sessions
    ADD COLUMN IF NOT EXISTS active_tenant_id uuid REFERENCES tenants (id) ON DELETE SET NULL;

-- ---------------------------------------------------------------------------------------------
-- RBAC: permissions, roles, role_permissions, workspace_memberships
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS workspace_permissions (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    key          text NOT NULL UNIQUE CHECK (key ~ '^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$'),
    description  text NOT NULL DEFAULT '',
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workspace_roles (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id  uuid REFERENCES organizations (id) ON DELETE CASCADE,
    key              text NOT NULL CHECK (key ~ '^[a-z][a-z0-9_]{1,48}$'),
    name             text NOT NULL,
    description      text NOT NULL DEFAULT '',
    is_system        boolean NOT NULL DEFAULT false,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS workspace_roles_system_key
    ON workspace_roles (key) WHERE organization_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS workspace_roles_org_key
    ON workspace_roles (organization_id, key) WHERE organization_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS workspace_role_permissions (
    role_id        uuid NOT NULL REFERENCES workspace_roles (id) ON DELETE CASCADE,
    permission_id  uuid NOT NULL REFERENCES workspace_permissions (id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE IF NOT EXISTS workspace_memberships (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    user_id     uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    role_id     uuid NOT NULL REFERENCES workspace_roles (id) ON DELETE RESTRICT,
    status      text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'invited', 'suspended')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, user_id),
    UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS workspace_memberships_user_idx ON workspace_memberships (user_id, status);
DROP TRIGGER IF EXISTS workspace_memberships_updated_at ON workspace_memberships;
CREATE TRIGGER workspace_memberships_updated_at BEFORE UPDATE ON workspace_memberships
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------------------------
-- Autonomy policies & hard founder-approval invariants
-- ---------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS workspace_policies (
    id                       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id                uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    key                      text NOT NULL CHECK (key ~ '^[a-z][a-z0-9_.-]{1,63}$'),
    label                    text NOT NULL,
    description              text NOT NULL DEFAULT '',
    domain                   text NOT NULL CHECK (domain IN (
        'general', 'research', 'engineering', 'marketing', 'sales',
        'finance', 'legal', 'hiring', 'external_comms', 'publishing', 'destructive'
    )),
    autonomy_level           smallint NOT NULL DEFAULT 1 CHECK (autonomy_level IN (1, 2, 3)),
    requires_human_approval  boolean NOT NULL DEFAULT true,
    locked_approval          boolean NOT NULL DEFAULT false,
    config                   jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at               timestamptz NOT NULL DEFAULT now(),
    updated_at               timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, key),
    UNIQUE (tenant_id, id),
    -- Hard DB-level guardrails: sensitive domains can never disable founder approval or clear their lock.
    CONSTRAINT workspace_policies_locked_approval_check
        CHECK (NOT locked_approval OR requires_human_approval = true),
    CONSTRAINT workspace_policies_sensitive_domains_locked
        CHECK (
            domain NOT IN ('finance', 'legal', 'hiring', 'external_comms', 'publishing', 'destructive')
            OR (locked_approval = true AND requires_human_approval = true)
        )
);
DROP TRIGGER IF EXISTS workspace_policies_updated_at ON workspace_policies;
CREATE TRIGGER workspace_policies_updated_at BEFORE UPDATE ON workspace_policies
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
