"use client";

import { Check, ExternalLink, Flag, Link2, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { isApiError } from "@/lib/api";

import { workApi } from "./api";
import { useWorkDaily, useWorkProjects, useWorkTasks } from "./hooks";
import type { DailyKind, MilestoneStatus, ProjectKind, TaskStatus } from "./types";

const NEXT_STATUS: Record<TaskStatus, TaskStatus> = {
  todo: "in_progress",
  in_progress: "done",
  blocked: "in_progress",
  review: "done",
  done: "todo",
  cancelled: "todo",
};

function safeHref(raw: string | null): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}

export function ProjectsTasksPanel({
  defaultKind = "project",
  title = "Projects & tasks",
  description = "Real workspace-scoped initiatives and tasks.",
}: {
  defaultKind?: ProjectKind;
  title?: string;
  description?: string;
}) {
  const projects = useWorkProjects(true);
  const tasks = useWorkTasks(true);
  const [projTitle, setProjTitle] = useState("");
  const [selectedProjId, setSelectedProjId] = useState<string | null>(null);
  const [msTitle, setMsTitle] = useState("");
  const [msDue, setMsDue] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [taskProjectId, setTaskProjectId] = useState("");
  const [depPick, setDepPick] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const activeProjId = selectedProjId ?? projects.data?.[0]?.id ?? null;
  const milestones = useSWR(
    activeProjId ? `/work/projects/${activeProjId}/milestones` : null,
    () => workApi.milestones(activeProjId!),
  );

  const addMilestone = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProjId || !msTitle.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await workApi.createMilestone(activeProjId, { title: msTitle.trim(), due_date: msDue || null });
      setMsTitle("");
      setMsDue("");
      await milestones.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create milestone.");
    } finally {
      setBusy(false);
    }
  };

  const toggleMilestone = async (id: string, current: MilestoneStatus) => {
    setErr(null);
    try {
      await workApi.updateMilestone(id, { status: current === "completed" ? "open" : "completed" });
      await milestones.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not update milestone.");
    }
  };

  const addTaskDep = async (taskId: string) => {
    const depId = depPick[taskId];
    if (!depId) return;
    setErr(null);
    try {
      await workApi.addDependency(taskId, depId);
      setDepPick((prev) => ({ ...prev, [taskId]: "" }));
      await tasks.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not add dependency.");
    }
  };

  const addProject = async (e: FormEvent) => {
    e.preventDefault();
    if (!projTitle.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await workApi.createProject({ title: projTitle.trim(), kind: defaultKind });
      setProjTitle("");
      await projects.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create project.");
    } finally {
      setBusy(false);
    }
  };

  const addTask = async (e: FormEvent) => {
    e.preventDefault();
    if (!taskTitle.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await workApi.createTask({
        title: taskTitle.trim(),
        project_id: taskProjectId || null,
      });
      setTaskTitle("");
      await Promise.all([tasks.mutate(), projects.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create task.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="Work action failed">{err}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>{title}</PanelTitle>
            <PanelDescription>{description}</PanelDescription>
          </div>
          <Badge>{projects.data?.length ?? 0}</Badge>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void addProject(e)} className="flex flex-wrap gap-2">
            <Input
              value={projTitle}
              onChange={(e) => setProjTitle(e.target.value)}
              placeholder={defaultKind === "product" ? "New product or company initiative..." : "New project..."}
              className="min-w-[14rem] flex-1"
              aria-label="New project title"
            />
            <Button type="submit" variant="primary" size="sm" disabled={busy || !projTitle.trim()}>
              <Plus size={14} aria-hidden="true" />
              Add {defaultKind}
            </Button>
          </form>

          {projects.isLoading ? (
            <SkeletonRows rows={2} />
          ) : !projects.data?.length ? (
            <EmptyState title="No projects yet" description="Create your first project to track milestones and tasks." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Kind</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Progress</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {projects.data.map((p) => (
                  <TableRow
                    key={p.id}
                    className="cursor-pointer"
                    aria-selected={activeProjId === p.id}
                    onClick={() => setSelectedProjId(p.id)}
                  >
                    <TableCell className="font-medium text-foreground">{p.title}</TableCell>
                    <TableCell><Badge>{p.kind}</Badge></TableCell>
                    <TableCell><StatusPill status={p.status} variant="plain" /></TableCell>
                    <TableCell className="text-caption text-muted-foreground tabular">
                      {p.task_done} / {p.task_total} tasks
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Delete ${p.title}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          void workApi.deleteProject(p.id).then(() => Promise.all([projects.mutate(), tasks.mutate()]));
                        }}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </PanelBody>
      </Panel>

      {activeProjId ? (
        <Panel>
          <PanelHeader>
            <div className="flex items-center gap-2">
              <Flag size={14} className="text-muted-foreground" aria-hidden="true" />
              <PanelTitle>
                Milestones — {projects.data?.find((p) => p.id === activeProjId)?.title ?? "project"}
              </PanelTitle>
            </div>
            <Badge>{milestones.data?.length ?? 0}</Badge>
          </PanelHeader>
          <PanelBody className="flex flex-col gap-3">
            <form onSubmit={(e) => void addMilestone(e)} className="flex flex-wrap gap-2">
              <Input
                value={msTitle}
                onChange={(e) => setMsTitle(e.target.value)}
                placeholder="New milestone..."
                className="min-w-[14rem] flex-1"
                aria-label="New milestone title"
              />
              <Input type="date" value={msDue} onChange={(e) => setMsDue(e.target.value)} className="w-40" aria-label="Milestone due date" />
              <Button type="submit" size="sm" variant="secondary" disabled={busy || !msTitle.trim()}>
                <Plus size={14} aria-hidden="true" />
                Add milestone
              </Button>
            </form>
            {!milestones.data?.length ? (
              <p className="text-caption text-muted-foreground">No milestones defined for this project yet.</p>
            ) : (
              <ul className="divide-y divide-rule text-small">
                {milestones.data.map((m) => (
                  <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div>
                      <span className={m.status === "completed" ? "text-muted-foreground line-through" : "font-medium text-foreground"}>
                        {m.title}
                      </span>
                      {m.due_date ? <span className="ml-2 text-caption text-muted-foreground tabular">Due {m.due_date}</span> : null}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Badge variant={m.status === "completed" ? "strong" : "neutral"}>{m.status}</Badge>
                      <Button size="sm" variant="secondary" onClick={() => void toggleMilestone(m.id, m.status)}>
                        {m.status === "completed" ? "Reopen" : "Complete"}
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Delete milestone ${m.title}`}
                        onClick={() => void workApi.deleteMilestone(m.id).then(() => milestones.mutate())}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </PanelBody>
        </Panel>
      ) : null}

      <Panel>
        <PanelHeader>
          <PanelTitle>Tasks</PanelTitle>
          <Badge>{tasks.data?.length ?? 0}</Badge>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void addTask(e)} className="flex flex-wrap gap-2">
            <Input
              value={taskTitle}
              onChange={(e) => setTaskTitle(e.target.value)}
              placeholder="Add a task..."
              className="min-w-[14rem] flex-1"
              aria-label="New task title"
            />
            <select
              aria-label="Project for new task"
              value={taskProjectId}
              onChange={(e) => setTaskProjectId(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
            >
              <option value="">No project</option>
              {(projects.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>{p.title}</option>
              ))}
            </select>
            <Button type="submit" variant="secondary" size="sm" disabled={busy || !taskTitle.trim()}>
              <Plus size={14} aria-hidden="true" />
              Add task
            </Button>
          </form>

          {tasks.isLoading ? (
            <SkeletonRows rows={3} />
          ) : !tasks.data?.length ? (
            <EmptyState title="No tasks yet" description="Add concrete work items to execute or later delegate to agents." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Task</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Priority</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {tasks.data.map((t) => (
                  <TableRow key={t.id}>
                    <TableCell>
                      <div className={t.status === "done" ? "text-muted-foreground line-through" : "font-medium text-foreground"}>
                        {t.title}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-1.5 text-caption text-muted-foreground">
                        {(t.dependency_ids ?? []).map((depId) => {
                          const dep = tasks.data?.find((x) => x.id === depId);
                          return (
                            <span key={depId} className="inline-flex items-center gap-1 rounded border border-rule bg-surface-muted px-1.5 py-0.5">
                              <Link2 size={10} aria-hidden="true" />
                              {dep?.title ?? depId.slice(0, 8)}
                              <button
                                type="button"
                                className="ml-0.5 text-muted-foreground hover:text-foreground"
                                aria-label={`Remove dependency ${dep?.title ?? depId}`}
                                onClick={() => void workApi.removeDependency(t.id, depId).then(() => tasks.mutate())}
                              >
                                ×
                              </button>
                            </span>
                          );
                        })}
                        {(tasks.data?.length ?? 0) > 1 ? (
                          <span className="inline-flex items-center gap-1">
                            <select
                              className="rounded border border-rule bg-surface px-1.5 py-0.5 text-caption text-foreground"
                              aria-label={`Add dependency for ${t.title}`}
                              value={depPick[t.id] ?? ""}
                              onChange={(e) => setDepPick((prev) => ({ ...prev, [t.id]: e.target.value }))}
                            >
                              <option value="">Depends on...</option>
                              {(tasks.data ?? [])
                                .filter((other) => other.id !== t.id && !(t.dependency_ids ?? []).includes(other.id))
                                .map((other) => (
                                  <option key={other.id} value={other.id}>{other.title}</option>
                                ))}
                            </select>
                            {depPick[t.id] ? (
                              <Button size="sm" variant="secondary" onClick={() => void addTaskDep(t.id)}>Link</Button>
                            ) : null}
                          </span>
                        ) : null}
                      </div>
                    </TableCell>
                    <TableCell><StatusPill status={t.status} variant="plain" /></TableCell>
                    <TableCell><Badge variant="neutral">{t.priority}</Badge></TableCell>
                    <TableCell className="flex justify-end gap-1">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          void workApi
                            .updateTask(t.id, { status: NEXT_STATUS[t.status] })
                            .then(() => Promise.all([tasks.mutate(), projects.mutate()]))
                        }
                      >
                        <Check size={13} aria-hidden="true" />
                        {t.status === "done" ? "Reopen" : "Advance"}
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Delete ${t.title}`}
                        onClick={() => void workApi.deleteTask(t.id).then(() => Promise.all([tasks.mutate(), projects.mutate()]))}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </PanelBody>
      </Panel>
    </div>
  );
}

export function DailyItemsPanel({
  kind,
  title,
  description,
  showUrl = false,
}: {
  kind: DailyKind;
  title: string;
  description: string;
  showUrl?: boolean;
}) {
  const items = useWorkDaily(kind, true);
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await workApi.createDaily({
        title: text.trim(),
        item_kind: kind,
        source_url: showUrl && url.trim() ? url.trim() : null,
      });
      setText("");
      setUrl("");
      await items.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not add item.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel>
      <PanelHeader>
        <div>
          <PanelTitle>{title}</PanelTitle>
          <PanelDescription>{description}</PanelDescription>
        </div>
        <Badge>{items.data?.length ?? 0}</Badge>
      </PanelHeader>
      <PanelBody className="flex flex-col gap-4">
        {err ? <Notice tone="danger" title="Could not save item">{err}</Notice> : null}
        <form onSubmit={(e) => void submit(e)} className="flex flex-wrap gap-2">
          <Input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={`Add ${kind} item...`}
            className="min-w-[14rem] flex-1"
            aria-label={`New ${kind} item`}
          />
          {showUrl ? (
            <Input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://... (optional source)"
              className="min-w-[14rem] flex-1"
              aria-label="Optional source URL"
            />
          ) : null}
          <Button type="submit" variant="primary" size="sm" disabled={busy || !text.trim()}>
            <Plus size={14} aria-hidden="true" />
            Add
          </Button>
        </form>

        {items.isLoading ? (
          <SkeletonRows rows={2} />
        ) : !items.data?.length ? (
          <EmptyState title={`No ${kind} items yet`} description="Entries added here stay strictly inside the active workspace." />
        ) : (
          <ul className="divide-y divide-rule rounded-md border border-rule">
            {items.data.map((item) => {
              const href = safeHref(item.source_url);
              return (
                <li key={item.id} className="flex items-center justify-between gap-3 px-3.5 py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className={item.completed_at ? "truncate text-small text-muted-foreground line-through" : "truncate text-small font-medium text-foreground"}>
                      {item.title}
                    </p>
                    {href ? (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-0.5 inline-flex items-center gap-1 text-caption text-accent underline underline-offset-4"
                      >
                        <ExternalLink size={12} aria-hidden="true" />
                        Source link
                      </a>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => void workApi.updateDaily(item.id, { completed: !item.completed_at }).then(() => items.mutate())}
                    >
                      {item.completed_at ? "Undo" : "Done"}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Delete ${item.title}`}
                      onClick={() => void workApi.deleteDaily(item.id).then(() => items.mutate())}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </PanelBody>
    </Panel>
  );
}
