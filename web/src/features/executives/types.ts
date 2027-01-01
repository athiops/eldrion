export interface ExecutiveRevision {
  id: string;
  version: number;
  mandate: string;
  responsibilities: string[];
  domain_boundaries: string[];
  context_requirements: string[];
  reporting_obligations: string[];
  escalation_conditions: string[];
  conflict_policy: string;
  policy_domain: string;
  can_delegate_to: string[];
  bound_agent_id: string | null;
  provider_kind: string;
  model_name: string | null;
  model_profile_ref: string | null;
  change_note: string;
  restored_from_revision_id: string | null;
  created_by: string | null;
  created_by_name?: string | null;
  is_active?: boolean;
  created_at: string;
}

export interface ExecutiveItem {
  id: string;
  role_key: string;
  title: string;
  display_name: string;
  reports_to_executive_id: string | null;
  status: string;
  active_revision: ExecutiveRevision | null;
  department_id: string | null;
  department_name: string | null;
}

export interface ProviderStatus {
  configured: boolean;
  source: string;
  mode: string;
  base_url: string | null;
  default_model: string | null;
  has_api_key: boolean;
}

export interface DepartmentItem {
  id: string;
  slug: string;
  name: string;
  description: string;
  owner_executive_id: string | null;
  owner_role_key: string | null;
  owner_display_name: string | null;
  status: string;
  assigned_agents: number;
  active_objectives: number;
  pending_decisions: number;
}

export interface KeyResultItem {
  id: string;
  objective_id: string;
  title: string;
  metric_unit: string;
  baseline_value: string;
  current_value: string;
  target_value: string;
  status: string;
  evidence_ref: string;
  notes: string;
  due_date: string | null;
  linked_task_id: string | null;
  linked_task_title: string | null;
  progress_pct: number;
  is_overdue: boolean;
  archived_at: string | null;
}

export interface ObjectiveItem {
  id: string;
  department_id: string;
  department_name: string;
  owner_executive_id: string | null;
  owner_display_name: string | null;
  linked_project_id: string | null;
  linked_project_title: string | null;
  linked_milestone_id: string | null;
  linked_milestone_title: string | null;
  title: string;
  description: string;
  review_period: string;
  status: string;
  due_date: string | null;
  risks: string;
  blockers: string;
  dependencies_note: string;
  evidence_summary: string;
  progress_pct: number;
  is_overdue: boolean;
  archived_at: string | null;
  key_results: KeyResultItem[];
}

export interface OkrHistoryItem {
  id: string;
  entity_type: string;
  entity_id: string;
  previous_value: string | null;
  new_value: string | null;
  previous_status: string | null;
  new_status: string | null;
  evidence_ref: string;
  note: string;
  changed_by_name: string | null;
  created_at: string;
}

export interface ExecutiveDecision {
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
  requesting_role: string;
  requesting_name: string;
  department_name: string | null;
  founder_rationale: string;
  decided_at: string | null;
  created_at: string;
}

export interface ConnectorApprovalItem {
  id: string;
  public_id: string;
  kind: string;
  title: string;
  summary: string;
  status: string;
  workspace_name: string;
  toolkit: string | null;
  tool: string | null;
  requested_scope: string;
  agent_id: string | null;
  agent_name: string | null;
  link_label: string | null;
  error: string | null;
  is_expired: boolean;
  expires_at: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface DecisionCenterData {
  decisions: ExecutiveDecision[];
  connector_approvals: ConnectorApprovalItem[];
  pending_decisions_count: number;
  pending_connector_approvals_count: number;
  pending_total: number;
}

export interface CoordinationStepItem {
  id: string;
  from_role: string;
  to_role: string | null;
  to_agent_name: string | null;
  handoff_id: string | null;
  depth: number;
  instruction: string;
  status: string;
  position: string;
  error: string;
  model_used: string | null;
  provider_used: string | null;
  blocking_objections: string[];
  latency_ms: number | null;
}

export interface CoordinationRunItem {
  id: string;
  public_id: string;
  objective: string;
  status: string;
  initiator_name: string;
  max_depth: number;
  max_steps: number;
  step_count: number;
  tokens_used: number;
  execution_budget_tokens: number;
  provider_calls: number;
  conflict_summary: string;
  ceo_consolidation: string;
  created_at: string;
  steps: CoordinationStepItem[];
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

export interface WorkforceAgentItem {
  id: string;
  public_id: string;
  name: string;
  title: string;
  capabilities: string;
  adapter_type: string;
  status: string;
  is_orchestrator: boolean;
  open_handoffs: number;
  departments: Array<{
    department_id: string;
    department_name: string;
    role_label: string;
    allowed_scopes: string[];
  }>;
}

export interface DeliverableItem {
  id: string;
  public_id: string;
  kind: string;
  title: string;
  summary: string;
  body_markdown: string;
  status: string;
  author_name: string | null;
  department_name: string | null;
  created_at: string;
}

export interface OperationalAlertItem {
  id: string;
  alert_kind: string;
  severity: "info" | "warning" | "critical";
  entity_type: string;
  entity_id: string;
  title: string;
  details: string;
  resolved_at: string | null;
  created_at: string;
}
