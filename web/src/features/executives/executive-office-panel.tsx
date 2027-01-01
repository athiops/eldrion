"use client";

import { Lock, Play, Plus, Scale } from "lucide-react";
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
import {
  useCoordinationRuns,
  useDecisionCenter,
  useDepartments,
  useExecutiveReports,
  useExecutives,
} from "./hooks";

export function ExecutiveOfficePanel() {
  const execs = useExecutives(true);
  const depts = useDepartments(true);
  const dc = useDecisionCenter(true);
  const runs = useCoordinationRuns(true);
  const reports = useExecutiveReports(true);

  const [objective, setObjective] = useState("");
  const [decisionTitle, setDecisionTitle] = useState("");
  const [decisionCat, setDecisionCat] = useState("strategy");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const ceo = execs.data?.find((e) => e.role_key === "ceo");

  const startRun = async (e: FormEvent) => {
    e.preventDefault();
    if (!objective.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.startCoordination(objective.trim());
      setObjective("");
      await runs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not start coordination run.");
    } finally {
      setBusy(false);
    }
  };

  const addDecision = async (e: FormEvent) => {
    e.preventDefault();
    if (!decisionTitle.trim() || !ceo) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.proposeDecision({
        requesting_executive_id: ceo.id,
        category: decisionCat,
        title: decisionTitle.trim(),
      });
      setDecisionTitle("");
      await dc.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not propose decision.");
    } finally {
      setBusy(false);
    }
  };

  const actDecision = async (id: string, decision: "approved" | "rejected" | "revision_requested") => {
    setErr(null);
    try {
      await executivesApi.decide(id, decision, `Founder decision: ${decision}`);
      await Promise.all([dc.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not record decision.");
    }
  };

  const buildBrief = async () => {
    if (!ceo) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.generateReport(ceo.id, "company priorities");
      await reports.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not generate report.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="Executive Office error">{err}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>AI Executive Office (9 roles)</PanelTitle>
            <PanelDescription>Stable role mandates with versioned revisions and zero-downtime model swapping.</PanelDescription>
          </div>
          <Badge>{execs.data?.length ?? 0} roles</Badge>
        </PanelHeader>
        <PanelBody>
          {execs.isLoading ? (
            <SkeletonRows rows={3} />
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {(execs.data ?? []).map((ex) => (
                <div key={ex.id} className="rounded-md border border-rule bg-surface-muted p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-small font-semibold text-foreground">{ex.display_name}</span>
                    <Badge variant="strong">{ex.role_key.toUpperCase()}</Badge>
                  </div>
                  <p className="mt-0.5 text-caption text-muted-foreground">{ex.title}</p>
                  <p className="mt-2 line-clamp-2 text-caption text-muted-foreground">{ex.active_revision?.mandate}</p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {ex.department_name ? <Badge>{ex.department_name}</Badge> : null}
                    <Badge variant="neutral">v{ex.active_revision?.version ?? 1}</Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Departments &amp; OKRs</PanelTitle>
            <PanelDescription>Nine Eldrion departments owned by executives with M:N agent assignments.</PanelDescription>
          </div>
          <Badge>{depts.data?.length ?? 0}</Badge>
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
                  <TableHead>Assigned agents</TableHead>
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
          <div className="flex items-center gap-2">
            <Scale className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Founder Decision Center</PanelTitle>
              <PanelDescription>Approve, reject, or request revision on executive proposals. Sensitive domains are locked.</PanelDescription>
            </div>
          </div>
          <Badge variant={dc.data?.pending_total ? "attention" : "neutral"}>{dc.data?.pending_total ?? 0} pending</Badge>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void addDecision(e)} className="flex flex-wrap gap-2">
            <Input
              value={decisionTitle}
              onChange={(e) => setDecisionTitle(e.target.value)}
              placeholder="Propose executive decision..."
              className="min-w-[14rem] flex-1"
              aria-label="Decision title"
            />
            <select
              aria-label="Decision category"
              value={decisionCat}
              onChange={(e) => setDecisionCat(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
            >
              <option value="strategy">Strategy</option>
              <option value="finance">Finance (Locked)</option>
              <option value="legal">Legal (Locked)</option>
              <option value="hiring">Hiring (Locked)</option>
              <option value="external_comms">External comms (Locked)</option>
              <option value="publishing">Publishing (Locked)</option>
              <option value="destructive">Destructive (Locked)</option>
              <option value="product_launch">Product launch</option>
              <option value="engineering">Engineering</option>
            </select>
            <Button type="submit" variant="secondary" size="sm" disabled={busy || !decisionTitle.trim() || !ceo}>
              <Plus size={14} aria-hidden="true" />
              Propose
            </Button>
          </form>

          {!dc.data?.decisions.length ? (
            <EmptyState title="No executive decisions yet" description="Proposals requiring founder authority appear here." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Proposal</TableHead>
                  <TableHead>Category</TableHead>
                  <TableHead>Approval</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {dc.data.decisions.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{d.title}</div>
                      <div className="text-caption text-muted-foreground">{d.requesting_name}</div>
                    </TableCell>
                    <TableCell><Badge>{d.category}</Badge></TableCell>
                    <TableCell>
                      {d.requires_founder_approval ? (
                        <span className="inline-flex items-center gap-1 text-caption font-medium text-foreground">
                          <Lock className="size-3" aria-hidden="true" /> Founder required
                        </span>
                      ) : (
                        <span className="text-caption text-muted-foreground">Delegable</span>
                      )}
                    </TableCell>
                    <TableCell><StatusPill status={d.status} variant="plain" /></TableCell>
                    <TableCell className="flex justify-end gap-1">
                      {d.status === "pending" ? (
                        <>
                          <Button size="sm" variant="primary" onClick={() => void actDecision(d.id, "approved")}>Approve</Button>
                          <Button size="sm" variant="secondary" onClick={() => void actDecision(d.id, "revision_requested")}>Revise</Button>
                          <Button size="sm" variant="ghost" onClick={() => void actDecision(d.id, "rejected")}>Reject</Button>
                        </>
                      ) : null}
                    </TableCell>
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
            <PanelTitle>Bounded DAG Coordination</PanelTitle>
            <PanelDescription>Structured executive coordination with cycle rejection, depth/step caps, and conflict escalation.</PanelDescription>
          </div>
          <Button size="sm" variant="secondary" disabled={busy || !ceo} onClick={() => void buildBrief()}>
            Generate CEO Brief
          </Button>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void startRun(e)} className="flex flex-wrap gap-2">
            <Input
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="Issue executive objective (e.g. Develop AI product launch strategy for India)..."
              className="min-w-[16rem] flex-1"
              aria-label="Executive objective"
            />
            <Button type="submit" variant="primary" size="sm" disabled={busy || !objective.trim()}>
              <Play size={13} aria-hidden="true" />
              Start run
            </Button>
          </form>

          {!runs.data?.length ? (
            <EmptyState title="No coordination runs yet" description="Start an objective above to track bounded delegation steps." />
          ) : (
            <ul className="divide-y divide-rule rounded-md border border-rule">
              {runs.data.map((r) => (
                <li key={r.id} className="px-3.5 py-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-small font-medium text-foreground">{r.objective}</span>
                    <div className="flex items-center gap-2">
                      <Badge variant="neutral">{r.step_count}/{r.max_steps} steps · d≤{r.max_depth}</Badge>
                      <StatusPill status={r.status} variant="plain" />
                    </div>
                  </div>
                  {r.conflict_summary ? (
                    <p className="mt-1 text-caption text-attention">{r.conflict_summary}</p>
                  ) : null}
                </li>
              ))}
            </ul>
          )}

          {(reports.data ?? []).length > 0 ? (
            <div className="border-t border-rule pt-3">
              <h3 className="mb-2 text-small font-semibold text-foreground">Recent executive briefings</h3>
              <ul className="space-y-1.5">
                {(reports.data ?? []).slice(0, 3).map((rep) => (
                  <li key={rep.id} className="rounded border border-rule bg-surface-muted px-3 py-2 text-caption">
                    <span className="font-medium text-foreground">{rep.title}</span>
                    <span className="ml-2 text-muted-foreground">{rep.summary}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </PanelBody>
      </Panel>
    </div>
  );
}
