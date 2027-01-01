import { api } from "@/lib/api";

import type { CoordinationRunItem, DecisionCenterData, DepartmentItem, ExecutiveItem, ExecutiveReportItem } from "./types";

export const executivesApi = {
  list: () => api.get<ExecutiveItem[]>("/executives"),
  departments: () => api.get<DepartmentItem[]>("/executives/departments"),
  decisionCenter: () => api.get<DecisionCenterData>("/executives/decision-center"),
  decide: (id: string, decision: "approved" | "rejected" | "revision_requested" | "deferred", rationale: string) =>
    api.post(`/executives/decisions/${encodeURIComponent(id)}/decide`, { decision, founder_rationale: rationale }),
  proposeDecision: (body: {
    requesting_executive_id: string;
    category: string;
    title: string;
    summary?: string;
    risks?: string;
  }) => api.post("/executives/decisions", body),
  coordination: () => api.get<CoordinationRunItem[]>("/executives/coordination"),
  startCoordination: (objective: string) =>
    api.post<CoordinationRunItem>("/executives/coordination", { objective, initiator_role: "ceo" }),
  reports: () => api.get<ExecutiveReportItem[]>("/executives/reports"),
  generateReport: (executiveId: string, query: string) =>
    api.post<ExecutiveReportItem>("/executives/reports", {
      executive_id: executiveId,
      period: "2027-Q1",
      kind: "ceo_consolidation",
      query,
    }),
};
