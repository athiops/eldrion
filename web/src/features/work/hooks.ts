"use client";

import { useApi } from "@/lib/swr";

import type { DailyItem, DailyKind, ProjectItem, TaskItem, WorkOverview } from "./types";

export function useWorkOverview(enabled = true) {
  return useApi<WorkOverview>(enabled ? "/work/overview" : null);
}

export function useWorkProjects(enabled = true) {
  return useApi<ProjectItem[]>(enabled ? "/work/projects" : null);
}

export function useWorkTasks(enabled = true) {
  return useApi<TaskItem[]>(enabled ? "/work/tasks" : null);
}

export function useWorkDaily(itemKind?: DailyKind, enabled = true) {
  const path = itemKind ? `/work/daily?item_kind=${encodeURIComponent(itemKind)}` : "/work/daily";
  return useApi<DailyItem[]>(enabled ? path : null);
}
