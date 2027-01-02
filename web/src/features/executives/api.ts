import { api } from "@/lib/api";

import type {
  AuditEntry,
  CeoPicture,
  CoordinationRunItem,
  DecisionCenterData,
  DeliverableItem,
  DepartmentItem,
  ExecutiveItem,
  ExecutiveReportItem,
  ExecutiveRevision,
  ObjectiveItem,
  OkrHistoryItem,
  OperationalAlertItem,
  ProviderStatus,
  WorkforceAgentItem,
} from "./types";

export const executivesApi = {
  list: () => api.get<ExecutiveItem[]>("/executives"),
  providerStatus: () => api.get<ProviderStatus>("/executives/provider-status"),
  providerTest: () =>
    api.post<{ ok: boolean; status: string; provider?: string; model?: string; error?: string; latency_ms?: number }>(
      "/executives/provider-test",
    ),
  autonomyLevels: () =>
    api.get<{ levels: Record<string, string>; mandatory_founder_categories: string[] }>(
      "/executives/autonomy/levels",
    ),
  evaluateAutonomy: (body: {
    executive_id?: string | null;
    domain: string;
    action_kind: string;
    required_level: number;
  }) => api.post<{ allowed: boolean; requires_founder_approval: boolean; reason: string; effective_level?: number }>(
    "/executives/autonomy/evaluate",
    body,
  ),
  ceoPicture: () => api.get<CeoPicture>("/executives/ceo/picture"),
  generateCeoReport: (kind: "daily_brief" | "weekly_brief" | "ceo_consolidation") =>
    api.post<ExecutiveReportItem>("/executives/ceo/report", { kind }),
  audit: () => api.get<AuditEntry[]>("/executives/audit"),
  revisions: (executiveId: string) =>
    api.get<ExecutiveRevision[]>(`/executives/${encodeURIComponent(executiveId)}/revisions`),
  createRevision: (
    executiveId: string,
    body: {
      provider_kind?: string;
      model_name?: string;
      model_profile_ref?: string;
      autonomy_level?: number;
      mandate?: string;
      change_note?: string;
    },
  ) => api.post<ExecutiveRevision>(`/executives/${encodeURIComponent(executiveId)}/revisions`, body),
  activateRevision: (executiveId: string, revisionId: string, change_note: string) =>
    api.post<ExecutiveRevision>(
      `/executives/${encodeURIComponent(executiveId)}/revisions/${encodeURIComponent(revisionId)}/activate`,
      { change_note },
    ),

  departments: () => api.get<DepartmentItem[]>("/executives/departments"),
  assignAgent: (
    departmentId: string,
    body: { agent_id: string; role_label?: string; allowed_scopes?: string[] },
  ) => api.post(`/executives/departments/${encodeURIComponent(departmentId)}/agents`, body),
  revokeAgent: (departmentId: string, agentId: string) =>
    api.del(
      `/executives/departments/${encodeURIComponent(departmentId)}/agents/${encodeURIComponent(agentId)}`,
    ),
  updateDepartment: (id: string, body: { name?: string; description?: string; owner_executive_id?: string; status?: string }) =>
    api.patch<DepartmentItem>(`/executives/departments/${encodeURIComponent(id)}`, body),

  objectives: (includeArchived = false) =>
    api.get<ObjectiveItem[]>(`/executives/objectives?include_archived=${includeArchived}`),
  createObjective: (body: {
    department_id: string;
    title: string;
    review_period?: string;
    owner_executive_id?: string;
    linked_project_id?: string;
    due_date?: string;
    risks?: string;
    blockers?: string;
  }) => api.post<ObjectiveItem>("/executives/objectives", body),
  updateObjective: (
    id: string,
    body: {
      status?: string;
      evidence_summary?: string;
      risks?: string;
      blockers?: string;
      note?: string;
    },
  ) => api.patch<ObjectiveItem>(`/executives/objectives/${encodeURIComponent(id)}`, body),
  archiveObjective: (id: string) =>
    api.post<ObjectiveItem>(`/executives/objectives/${encodeURIComponent(id)}/archive`),
  objectiveHistory: (id: string) =>
    api.get<OkrHistoryItem[]>(`/executives/objectives/${encodeURIComponent(id)}/history`),

  createKeyResult: (
    objectiveId: string,
    body: {
      title: string;
      metric_unit?: string;
      baseline_value?: number;
      current_value?: number;
      target_value?: number;
      due_date?: string;
      evidence_ref?: string;
    },
  ) => api.post(`/executives/objectives/${encodeURIComponent(objectiveId)}/key-results`, body),
  updateKeyResult: (
    krId: string,
    body: {
      current_value?: number;
      status?: string;
      evidence_ref?: string;
      note?: string;
    },
  ) => api.patch(`/executives/key-results/${encodeURIComponent(krId)}`, body),
  archiveKeyResult: (krId: string) =>
    api.post(`/executives/key-results/${encodeURIComponent(krId)}/archive`),
  keyResultHistory: (krId: string) =>
    api.get<OkrHistoryItem[]>(`/executives/key-results/${encodeURIComponent(krId)}/history`),

  workforce: () => api.get<WorkforceAgentItem[]>("/executives/workforce"),
  decisionCenter: () => api.get<DecisionCenterData>("/executives/decision-center"),
  proposeDecision: (body: { requesting_executive_id: string; category: string; title: string; summary?: string }) =>
    api.post("/executives/decisions", body),
  decide: (id: string, decision: string, founder_rationale: string) =>
    api.post(`/executives/decisions/${encodeURIComponent(id)}/decide`, { decision, founder_rationale }),

  coordination: () => api.get<CoordinationRunItem[]>("/executives/coordination"),
  startCoordination: (objective: string) =>
    api.post<CoordinationRunItem>("/executives/coordination", { objective, initiator_role: "ceo" }),
  executeRun: (runId: string, roles?: string[]) =>
    api.post<{ status: string; provider_unconfigured?: boolean; errors?: string[]; contributions?: number }>(
      `/executives/coordination/${encodeURIComponent(runId)}/execute`,
      { roles: roles ?? ["cto", "cpo", "cmo", "cfo", "coo"], create_deliverable: true, propose_decision: true },
    ),
  cancelRun: (runId: string) =>
    api.post(`/executives/coordination/${encodeURIComponent(runId)}/cancel`),
  dispatchStepHandoff: (stepId: string, agent_id: string, delegated_scopes: string[] = []) =>
    api.post(`/executives/coordination/steps/${encodeURIComponent(stepId)}/dispatch-handoff`, {
      agent_id,
      delegated_scopes,
    }),
  retryStep: (stepId: string) =>
    api.post(`/executives/coordination/steps/${encodeURIComponent(stepId)}/retry`),
  cancelStep: (stepId: string) =>
    api.post(`/executives/coordination/steps/${encodeURIComponent(stepId)}/cancel`),

  reports: () => api.get<ExecutiveReportItem[]>("/executives/reports"),
  generateReport: (executive_id: string, query: string) =>
    api.post<ExecutiveReportItem>("/executives/reports", {
      executive_id,
      period: "2027-Q1",
      kind: "ceo_consolidation",
      query,
    }),

  deliverables: () => api.get<DeliverableItem[]>("/executives/deliverables"),
  createDeliverable: (body: {
    kind: string;
    title: string;
    summary?: string;
    body_markdown?: string;
    author_executive_id?: string;
  }) => api.post<DeliverableItem>("/executives/deliverables", body),
  updateDeliverable: (id: string, body: { status?: string; body_markdown?: string }) =>
    api.patch<DeliverableItem>(`/executives/deliverables/${encodeURIComponent(id)}`, body),

  alerts: () => api.get<OperationalAlertItem[]>("/executives/alerts"),
  sweepAlerts: () => api.post<{ created: number }>("/executives/alerts/sweep"),
  resolveAlert: (id: string) =>
    api.post<OperationalAlertItem>(`/executives/alerts/${encodeURIComponent(id)}/resolve`),
};
