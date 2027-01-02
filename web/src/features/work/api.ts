import { api } from "@/lib/api";

import type {
  DailyItem,
  DailyKind,
  MilestoneItem,
  MilestoneStatus,
  Priority,
  ProjectItem,
  ProjectKind,
  TaskItem,
  TaskStatus,
  WorkOverview,
} from "./types";

export const workApi = {
  overview: () => api.get<WorkOverview>("/work/overview"),
  projects: () => api.get<ProjectItem[]>("/work/projects"),
  createProject: (body: { title: string; summary?: string; kind?: ProjectKind; priority?: Priority }) =>
    api.post<ProjectItem>("/work/projects", body),
  deleteProject: (id: string) => api.del(`/work/projects/${encodeURIComponent(id)}`),
  milestones: (projectId: string) =>
    api.get<MilestoneItem[]>(`/work/projects/${encodeURIComponent(projectId)}/milestones`),
  createMilestone: (projectId: string, body: { title: string; due_date?: string | null; position?: number }) =>
    api.post<MilestoneItem>(`/work/projects/${encodeURIComponent(projectId)}/milestones`, body),
  updateMilestone: (id: string, body: { title?: string; status?: MilestoneStatus; due_date?: string | null }) =>
    api.patch<MilestoneItem>(`/work/milestones/${encodeURIComponent(id)}`, body),
  deleteMilestone: (id: string) => api.del(`/work/milestones/${encodeURIComponent(id)}`),
  tasks: (projectId?: string) =>
    api.get<TaskItem[]>(projectId ? `/work/tasks?project_id=${encodeURIComponent(projectId)}` : "/work/tasks"),
  createTask: (body: { title: string; project_id?: string | null; milestone_id?: string | null; priority?: Priority }) =>
    api.post<TaskItem>("/work/tasks", body),
  updateTask: (id: string, body: { status?: TaskStatus; priority?: Priority; title?: string }) =>
    api.patch<TaskItem>(`/work/tasks/${encodeURIComponent(id)}`, body),
  deleteTask: (id: string) => api.del(`/work/tasks/${encodeURIComponent(id)}`),
  addDependency: (taskId: string, dependsOnTaskId: string) =>
    api.post(`/work/tasks/${encodeURIComponent(taskId)}/dependencies`, { depends_on_task_id: dependsOnTaskId }),
  removeDependency: (taskId: string, dependsOnTaskId: string) =>
    api.del(
      `/work/tasks/${encodeURIComponent(taskId)}/dependencies/${encodeURIComponent(dependsOnTaskId)}`,
    ),
  daily: (itemKind?: DailyKind) =>
    api.get<DailyItem[]>(itemKind ? `/work/daily?item_kind=${encodeURIComponent(itemKind)}` : "/work/daily"),
  createDaily: (body: { title: string; item_kind: DailyKind; notes?: string; source_url?: string | null }) =>
    api.post<DailyItem>("/work/daily", body),
  updateDaily: (id: string, body: { completed?: boolean; title?: string; notes?: string }) =>
    api.patch<DailyItem>(`/work/daily/${encodeURIComponent(id)}`, body),
  deleteDaily: (id: string) => api.del(`/work/daily/${encodeURIComponent(id)}`),
};
