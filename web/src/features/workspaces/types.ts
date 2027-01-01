export type WorkspaceKind = "personal" | "company";

export interface WorkspaceCounts {
  agents: number;
  threads: number;
  kb_pages: number;
  pending_approvals: number;
  members: number;
  policies: number;
  locked_policies: number;
  active_projects?: number;
  open_tasks?: number;
}

export interface WorkspaceSummary {
  id: string;
  organization_id: string | null;
  organization_name: string;
  kind: WorkspaceKind;
  name: string;
  slug: string | null;
  timezone: string;
  role_key: string;
  role_name: string;
  permissions: string[];
  is_active: boolean;
}

export interface WorkspaceDetail extends WorkspaceSummary {
  counts: WorkspaceCounts;
}

export interface ActiveWorkspace {
  active_workspace_id: string;
  kind: WorkspaceKind;
  name: string;
  role_key: string;
}

export interface CommandWorkspaceCard {
  workspace_id: string;
  name: string;
  slug: string | null;
  kind: WorkspaceKind;
  role_key: string;
  counts: WorkspaceCounts;
}

export interface CommandSummary {
  mode: "command";
  isolation: "strict_federated_read_only";
  organization_name: string;
  personal: CommandWorkspaceCard | null;
  company: CommandWorkspaceCard | null;
}

export interface PolicyItem {
  id: string;
  key: string;
  label: string;
  description: string;
  domain: string;
  autonomy_level: number;
  requires_human_approval: boolean;
  locked_approval: boolean;
  updated_at: string;
}
