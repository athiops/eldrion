"use client";

import { Archive, History, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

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

import { executivesApi } from "./api";
import { useDepartments, useObjectives } from "./hooks";
import type { OkrHistoryItem } from "./types";

export function DepartmentsOkrPanel() {
  const [showArchived, setShowArchived] = useState(false);
  const depts = useDepartments(true);
  const objs = useObjectives(true, showArchived);

  const [deptId, setDeptId] = useState("");
  const [objTitle, setObjTitle] = useState("");
  const [period, setPeriod] = useState("2027-Q1");
  const [dueDate, setDueDate] = useState("");

  const [krObjId, setKrObjId] = useState<string | null>(null);
  const [krTitle, setKrTitle] = useState("");
  const [krTarget, setKrTarget] = useState("100");
  const [krUnit, setKrUnit] = useState("%");

  const [evidenceById, setEvidenceById] = useState<Record<string, string>>({});
  const [historyItems, setHistoryItems] = useState<OkrHistoryItem[] | null>(null);
  const [historyLabel, setHistoryLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const activeDeptId = deptId || depts.data?.[0]?.id || "";

  const addObjective = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeDeptId || !objTitle.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.createObjective({
        department_id: activeDeptId,
        title: objTitle.trim(),
        review_period: period.trim() || "2027-Q1",
        due_date: dueDate || undefined,
      });
      setObjTitle("");
      setDueDate("");
      await Promise.all([objs.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create objective.");
    } finally {
      setBusy(false);
    }
  };

  const addKeyResult = async (e: FormEvent, objectiveId: string) => {
    e.preventDefault();
    if (!krTitle.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.createKeyResult(objectiveId, {
        title: krTitle.trim(),
        metric_unit: krUnit.trim() || "count",
        baseline_value: 0,
        current_value: 0,
        target_value: Number(krTarget) || 1,
      });
      setKrTitle("");
      setKrObjId(null);
      await objs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create key result.");
    } finally {
      setBusy(false);
    }
  };

  const setObjStatus = async (id: string, status: string) => {
    setErr(null);
    try {
      await executivesApi.updateObjective(id, {
        status,
        evidence_summary: evidenceById[id]?.trim() || undefined,
        note: `Status set to ${status}`,
      });
      await Promise.all([objs.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not update objective status.");
    }
  };

  const bumpKr = async (krId: string, newVal: number, status?: string) => {
    setErr(null);
    try {
      await executivesApi.updateKeyResult(krId, {
        current_value: newVal,
        status,
        evidence_ref: evidenceById[krId]?.trim() || undefined,
        note: status ? `Marked ${status}` : `Updated value to ${newVal}`,
      });
      await objs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not update key result.");
    }
  };

  const loadHistory = async (type: "objective" | "key_result", id: string, title: string) => {
    setErr(null);
    try {
      const items = type === "objective"
        ? await executivesApi.objectiveHistory(id)
        : await executivesApi.keyResultHistory(id);
      setHistoryLabel(title);
      setHistoryItems(items);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not load OKR history.");
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="OKR error">{err}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Departments (9)</PanelTitle>
            <PanelDescription>Executive ownership, active objectives, assigned agents, and pending decisions.</PanelDescription>
          </div>
        </PanelHeader>
        <PanelBody>
          {depts.isLoading ? (
            <SkeletonRows rows={3} />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Department</TableHead>
                  <TableHead>Executive owner</TableHead>
                  <TableHead>Agents</TableHead>
                  <TableHead>Active OKRs</TableHead>
                  <TableHead>Pending decisions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(depts.data ?? []).map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="font-medium text-foreground">{d.name}</TableCell>
                    <TableCell className="text-small text-muted-foreground">{d.owner_display_name ?? "Unassigned"}</TableCell>
                    <TableCell className="tabular">{d.assigned_agents}</TableCell>
                    <TableCell className="tabular">{d.active_objectives}</TableCell>
                    <TableCell className="tabular">{d.pending_decisions}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Objectives &amp; Key Results</PanelTitle>
            <PanelDescription>
              Real persisted progress and evidence checks. Objectives and KRs cannot be marked achieved without evidence.
            </PanelDescription>
          </div>
          <label className="flex items-center gap-1.5 text-caption text-muted-foreground">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
            />
            Show archived
          </label>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void addObjective(e)} className="flex flex-wrap gap-2">
            <select
              aria-label="Department"
              value={activeDeptId}
              onChange={(e) => setDeptId(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
            >
              {(depts.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
            <Input
              value={objTitle}
              onChange={(e) => setObjTitle(e.target.value)}
              placeholder="New objective title..."
              className="min-w-[14rem] flex-1"
              aria-label="Objective title"
            />
            <Input
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              placeholder="2027-Q1"
              className="w-28"
              aria-label="Review period"
            />
            <Input
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              className="w-36"
              aria-label="Due date"
            />
            <Button type="submit" size="sm" variant="primary" disabled={busy || !objTitle.trim() || !activeDeptId}>
              <Plus size={14} aria-hidden="true" />
              Add objective
            </Button>
          </form>

          {objs.isLoading ? (
            <SkeletonRows rows={3} />
          ) : !objs.data?.length ? (
            <EmptyState title="No objectives yet" description="Create a department objective above to track measurable KRs." />
          ) : (
            <div className="flex flex-col gap-3">
              {objs.data.map((o) => (
                <div key={o.id} className="rounded-md border border-rule bg-surface-muted p-3.5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-foreground">{o.title}</span>
                        <Badge>{o.department_name}</Badge>
                        <Badge variant="neutral">{o.review_period}</Badge>
                        <Badge variant="neutral">{o.progress_pct}%</Badge>
                        {o.is_overdue ? <Badge variant="attention">Overdue</Badge> : null}
                        {o.archived_at ? <Badge variant="neutral">Archived</Badge> : null}
                        <StatusPill status={o.status} variant="plain" />
                      </div>
                      <p className="mt-0.5 text-caption text-muted-foreground">
                        Owner: {o.owner_display_name ?? "Unassigned"}
                        {o.due_date ? ` · Due ${o.due_date}` : ""}
                        {o.linked_project_title ? ` · Project: ${o.linked_project_title}` : ""}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-1">
                      <Button size="sm" variant="ghost" onClick={() => void loadHistory("objective", o.id, o.title)}>
                        <History size={13} aria-hidden="true" />
                        History
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => setKrObjId(krObjId === o.id ? null : o.id)}>
                        <Plus size={13} aria-hidden="true" />
                        KR
                      </Button>
                      {!o.archived_at ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={async () => {
                            await executivesApi.archiveObjective(o.id);
                            await Promise.all([objs.mutate(), depts.mutate()]);
                          }}
                        >
                          <Archive size={13} aria-hidden="true" />
                        </Button>
                      ) : null}
                    </div>
                  </div>

                  <div className="mt-2.5 flex flex-wrap gap-2">
                    <Input
                      value={evidenceById[o.id] ?? o.evidence_summary}
                      onChange={(e) => setEvidenceById((s) => ({ ...s, [o.id]: e.target.value }))}
                      placeholder="Supporting evidence summary (required before Achieved)..."
                      className="min-w-[14rem] flex-1"
                      aria-label={`Evidence for ${o.title}`}
                    />
                    <Button size="sm" variant="secondary" onClick={() => void setObjStatus(o.id, "blocked")}>Blocked</Button>
                    <Button size="sm" variant="primary" onClick={() => void setObjStatus(o.id, "achieved")}>Achieved</Button>
                  </div>

                  {krObjId === o.id ? (
                    <form onSubmit={(e) => void addKeyResult(e, o.id)} className="mt-2.5 flex flex-wrap gap-2 border-t border-rule pt-2.5">
                      <Input
                        value={krTitle}
                        onChange={(e) => setKrTitle(e.target.value)}
                        placeholder="Key result title..."
                        className="min-w-[12rem] flex-1"
                        aria-label="Key result title"
                      />
                      <Input
                        type="number"
                        value={krTarget}
                        onChange={(e) => setKrTarget(e.target.value)}
                        className="w-24"
                        aria-label="Target value"
                      />
                      <Input
                        value={krUnit}
                        onChange={(e) => setKrUnit(e.target.value)}
                        placeholder="unit"
                        className="w-20"
                        aria-label="Metric unit"
                      />
                      <Button type="submit" size="sm" variant="primary" disabled={busy || !krTitle.trim()}>Add KR</Button>
                    </form>
                  ) : null}

                  {o.key_results.length > 0 ? (
                    <div className="mt-3 space-y-1.5 border-t border-rule pt-2.5">
                      {o.key_results.map((kr) => (
                        <div key={kr.id} className="flex flex-wrap items-center justify-between gap-2 rounded bg-surface px-2.5 py-2 text-caption">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-medium text-foreground">{kr.title}</span>
                            <Badge variant="neutral" className="tabular">
                              {kr.current_value}/{kr.target_value} {kr.metric_unit} ({kr.progress_pct}%)
                            </Badge>
                            {kr.is_overdue ? <Badge variant="attention">Overdue</Badge> : null}
                            <StatusPill status={kr.status} variant="plain" />
                          </div>
                          <div className="flex flex-wrap items-center gap-1">
                            <Input
                              value={evidenceById[kr.id] ?? kr.evidence_ref}
                              onChange={(e) => setEvidenceById((s) => ({ ...s, [kr.id]: e.target.value }))}
                              placeholder="Evidence ref..."
                              className="h-7 w-40 text-caption"
                              aria-label={`Evidence for ${kr.title}`}
                            />
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => void bumpKr(kr.id, Number(kr.current_value) + 1)}
                            >
                              +1
                            </Button>
                            <Button
                              size="sm"
                              variant="primary"
                              onClick={() => void bumpKr(kr.id, Number(kr.target_value), "achieved")}
                            >
                              Achieved
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => void loadHistory("key_result", kr.id, kr.title)}
                            >
                              <History size={12} aria-hidden="true" />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}

          {historyItems ? (
            <div className="rounded-md border border-rule bg-surface p-3">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-small font-semibold text-foreground">History — {historyLabel}</span>
                <Button size="sm" variant="ghost" onClick={() => setHistoryItems(null)}>Close</Button>
              </div>
              {historyItems.length === 0 ? (
                <p className="text-caption text-muted-foreground">No history recorded yet.</p>
              ) : (
                <ul className="space-y-1 text-caption">
                  {historyItems.map((h) => (
                    <li key={h.id} className="flex flex-wrap justify-between gap-2 border-b border-rule pb-1 last:border-b-0">
                      <span>
                        <strong className="text-foreground">{h.note || "Update"}</strong>
                        {h.previous_status !== h.new_status ? ` · ${h.previous_status ?? "—"} → ${h.new_status}` : ""}
                        {h.new_value !== null ? ` · value=${h.new_value}` : ""}
                        {h.evidence_ref ? ` · ref: ${h.evidence_ref}` : ""}
                      </span>
                      <span className="text-muted-foreground">{h.changed_by_name ?? "System"}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}
        </PanelBody>
      </Panel>
    </div>
  );
}
