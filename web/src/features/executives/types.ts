export interface ExecutiveRevision {
  id: string;
  version: number;
  mandate: string;
  responsibilities: string[];
  domain_boundaries: string[];
  policy_domain: string;
  can_delegate_to: string[];
  bound_agent_id: string | null;
  model_profile_ref: string | null;
  created_at: string;
}

export interface ExecutiveItem {
  id: string;
  role_key: string;
  title: string;
  display_name: string;
  status: string;
  department_id: string | null;
  department_name: string | null;
  active_revision: ExecutiveRevision | null;
}

export interface DepartmentItem {
  id: string;
  slug: string;
  name: string;
  description: string;
  owner_role_key: string | null;
  owner_display_name: string | null;
  assigned_agents: number;
  active_objectives: number;
  pending_decisions: number;
}

export interface DecisionItem {
  id: string;
  public_id: string;
  category: string;
  title: string;
  summary: string;
  justification: string;
  risks: string;
  estimated_cost_usd: string | null;
  requires_founder_approval: boolean;
  status: string;
  requesting_name: string;
  requesting_role: string;
  department_name: string | null;
  founder_rationale: string;
  created_at: string;
}

export interface DecisionCenterData {
  decisions: DecisionItem[];
  connector_approvals: Array<{ id: string; public_id: string; kind: string; title: string; status: string }>;
  pending_total: number;
}

export interface CoordinationRunItem {
  id: string;
  public_id: string;
  objective: string;
  status: string;
  max_depth: number;
  max_steps: number;
  step_count: number;
  conflict_summary: string;
  initiator_name: string;
  steps: Array<{
    id: string;
    from_role: string;
    to_role: string | null;
    to_agent_name: string | null;
    depth: number;
    status: string;
    instruction: string;
    handoff_id: string | null;
  }>;
}

export interface ExecutiveReportItem {
  id: string;
  public_id: string;
  executive_name: string;
  period: string;
  kind: string;
  title: string;
  summary: string;
  created_at: string;
}
