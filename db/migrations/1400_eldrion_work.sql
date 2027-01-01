-- Eldrion Phase 1: work & planning entities (projects, milestones, tasks, dependencies, daily/learning items).
-- Range 1400+ (additive only; tenant-scoped with composite foreign keys).

CREATE TABLE IF NOT EXISTS work_projects (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id      uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id      text NOT NULL UNIQUE,
    title          text NOT NULL,
    summary        text NOT NULL DEFAULT '',
    kind           text NOT NULL DEFAULT 'project' CHECK (kind IN ('project', 'product', 'initiative', 'research')),
    status         text NOT NULL DEFAULT 'active' CHECK (status IN ('planned', 'active', 'paused', 'completed', 'archived')),
    priority       text NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    owner_user_id  uuid REFERENCES users (id) ON DELETE SET NULL,
    target_date    date,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS work_projects_tenant_status_idx ON work_projects (tenant_id, status);
DROP TRIGGER IF EXISTS work_projects_updated_at ON work_projects;
CREATE TRIGGER work_projects_updated_at BEFORE UPDATE ON work_projects
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS work_milestones (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   uuid NOT NULL,
    project_id  uuid NOT NULL,
    title       text NOT NULL,
    status      text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'completed', 'cancelled')),
    due_date    date,
    position    integer NOT NULL DEFAULT 0,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES work_projects (tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS work_milestones_project_idx ON work_milestones (tenant_id, project_id, position);
DROP TRIGGER IF EXISTS work_milestones_updated_at ON work_milestones;
CREATE TRIGGER work_milestones_updated_at BEFORE UPDATE ON work_milestones
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS work_tasks (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id     uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    public_id     text NOT NULL UNIQUE,
    project_id    uuid,
    milestone_id  uuid,
    handoff_id    uuid,
    title         text NOT NULL,
    description   text NOT NULL DEFAULT '',
    status        text NOT NULL DEFAULT 'todo' CHECK (status IN ('todo', 'in_progress', 'blocked', 'review', 'done', 'cancelled')),
    priority      text NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    due_date      date,
    completed_at  timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id) REFERENCES work_projects (tenant_id, id) ON DELETE SET NULL (project_id),
    FOREIGN KEY (tenant_id, milestone_id) REFERENCES work_milestones (tenant_id, id) ON DELETE SET NULL (milestone_id),
    FOREIGN KEY (tenant_id, handoff_id) REFERENCES handoffs (tenant_id, id) ON DELETE SET NULL (handoff_id)
);
CREATE INDEX IF NOT EXISTS work_tasks_tenant_status_idx ON work_tasks (tenant_id, status);
CREATE INDEX IF NOT EXISTS work_tasks_project_idx ON work_tasks (tenant_id, project_id);
DROP TRIGGER IF EXISTS work_tasks_updated_at ON work_tasks;
CREATE TRIGGER work_tasks_updated_at BEFORE UPDATE ON work_tasks
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS work_task_dependencies (
    tenant_id           uuid NOT NULL,
    task_id             uuid NOT NULL,
    depends_on_task_id  uuid NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, task_id, depends_on_task_id),
    CHECK (task_id <> depends_on_task_id),
    FOREIGN KEY (tenant_id, task_id) REFERENCES work_tasks (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, depends_on_task_id) REFERENCES work_tasks (tenant_id, id) ON DELETE CASCADE
);

-- Powers Personal (My Day, Reminders, Research Lab, Learning Center) & HQ daily priorities.
CREATE TABLE IF NOT EXISTS work_daily_items (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id     uuid NOT NULL REFERENCES tenants (id) ON DELETE CASCADE,
    day_date      date NOT NULL DEFAULT CURRENT_DATE,
    item_kind     text NOT NULL DEFAULT 'focus' CHECK (item_kind IN ('focus', 'reminder', 'note', 'research', 'learning')),
    title         text NOT NULL,
    notes         text NOT NULL DEFAULT '',
    source_url    text,
    task_id       uuid,
    completed_at  timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, task_id) REFERENCES work_tasks (tenant_id, id) ON DELETE SET NULL (task_id)
);
CREATE INDEX IF NOT EXISTS work_daily_items_tenant_day_idx ON work_daily_items (tenant_id, item_kind, day_date DESC);
DROP TRIGGER IF EXISTS work_daily_items_updated_at ON work_daily_items;
CREATE TRIGGER work_daily_items_updated_at BEFORE UPDATE ON work_daily_items
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
