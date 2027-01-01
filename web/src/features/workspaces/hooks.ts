"use client";

import { useApi } from "@/lib/swr";

import type { CommandSummary, PolicyItem, WorkspaceDetail, WorkspaceSummary } from "./types";

export function useWorkspaces() {
  return useApi<WorkspaceSummary[]>("/workspaces");
}

export function useWorkspaceDetail(id: string | null) {
  return useApi<WorkspaceDetail>(id ? `/workspaces/${encodeURIComponent(id)}` : null);
}

export function useCommandSummary() {
  return useApi<CommandSummary>("/workspaces/command/summary");
}

export function useWorkspacePolicies(id: string | null) {
  return useApi<PolicyItem[]>(id ? `/workspaces/${encodeURIComponent(id)}/policies` : null);
}
