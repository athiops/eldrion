import { api } from "@/lib/api";

import type { DailyItem, DailyKind, Priority, ProjectItem, ProjectKind, TaskItem, TaskStatus, WorkOverview } from "./types";

export const workApi = {
  overview: () => api.get<WorkOverview>("/work/overview"),
  projects: () => api.get<ProjectItem[]>("/work/projects"),
  createProject: (body: { title: string; summary?: string; kind?: ProjectKind; priority?: Priority }) =>
    api.post<ProjectItem>("/work/projects", body),
  deleteProject: (id: string) => api.del(`/work/projects/${encodeURIComponent(id)}`),
  tasks: (projectId?: string) =>
    api.get<TaskItem[]>(projectId ? `/work/tasks?project_id=${encodeURIComponent(projectId)}` : "/work/tasks"),
  createTask: (body: { title: string; project_id?: string | null; priority?: Priority }) =>
    api.post<TaskItem>("/work/tasks", body),
  updateTask: (id: string, body: { status?: TaskStatus; priority?: Priority; title?: string }) =>
    api.patch<TaskItem>(`/work/tasks/${encodeURIComponent(id)}`, body),
  deleteTask: (id: string) => api.del(`/work/tasks/${encodeURIComponent(id)}`),
  daily: (itemKind?: DailyKind) =>
    api.get<DailyItem[]>(itemKind ? `/work/daily?item_kind=${encodeURIComponent(itemKind)}` : "/work/daily"),
  createDaily: (body: { title: string; item_kind: DailyKind; notes?: string; source_url?: string | null }) =>
    api.post<DailyItem>("/work/daily", body),
  updateDaily: (id: string, body: { completed?: boolean; title?: string; notes?: string }) =>
    api.patch<DailyItem>(`/work/daily/${encodeURIComponent(id)}`, body),
  deleteDaily: (id: string) => api.del(`/work/daily/${encodeURIComponent(id)}`),
};
