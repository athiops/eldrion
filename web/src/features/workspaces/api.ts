import { api } from "@/lib/api";

import type { ActiveWorkspace, CommandSummary, PolicyItem, WorkspaceDetail, WorkspaceSummary } from "./types";

export const workspacesApi = {
  list: () => api.get<WorkspaceSummary[]>("/workspaces"),
  active: () => api.get<ActiveWorkspace>("/workspaces/active"),
  activate: (id: string) => api.post<ActiveWorkspace>(`/workspaces/${encodeURIComponent(id)}/activate`),
  detail: (id: string) => api.get<WorkspaceDetail>(`/workspaces/${encodeURIComponent(id)}`),
  commandSummary: () => api.get<CommandSummary>("/workspaces/command/summary"),
  policies: (id: string) => api.get<PolicyItem[]>(`/workspaces/${encodeURIComponent(id)}/policies`),
  updatePolicy: (
    workspaceId: string,
    policyId: string,
    patch: { autonomy_level: number; requires_human_approval: boolean },
  ) =>
    api.patch<PolicyItem>(
      `/workspaces/${encodeURIComponent(workspaceId)}/policies/${encodeURIComponent(policyId)}`,
      patch,
    ),
};
