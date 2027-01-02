export type ProjectKind = "project" | "product" | "initiative" | "research";
export type ProjectStatus = "planned" | "active" | "paused" | "completed" | "archived";
export type Priority = "low" | "medium" | "high" | "critical";
export type TaskStatus = "todo" | "in_progress" | "blocked" | "review" | "done" | "cancelled";
export type MilestoneStatus = "open" | "completed" | "cancelled";
export type DailyKind = "focus" | "reminder" | "note" | "research" | "learning";

export interface MilestoneItem {
  id: string;
  project_id: string;
  title: string;
  status: MilestoneStatus;
  due_date: string | null;
  position: number;
  created_at: string;
  updated_at: string;
}

export interface WorkOverview {
  active_projects: number;
  open_tasks: number;
  blocked_tasks: number;
  overdue_tasks: number;
  focus_today_open: number;
  learning_items: number;
  research_items: number;
}

export interface ProjectItem {
  id: string;
  public_id: string;
  title: string;
  summary: string;
  kind: ProjectKind;
  status: ProjectStatus;
  priority: Priority;
  target_date: string | null;
  task_total: number;
  task_done: number;
  created_at: string;
  updated_at: string;
}

export interface TaskItem {
  id: string;
  public_id: string;
  project_id: string | null;
  milestone_id: string | null;
  handoff_id: string | null;
  title: string;
  description: string;
  status: TaskStatus;
  priority: Priority;
  due_date: string | null;
  completed_at: string | null;
  dependency_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface DailyItem {
  id: string;
  day_date: string;
  item_kind: DailyKind;
  title: string;
  notes: string;
  source_url: string | null;
  task_id: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}
