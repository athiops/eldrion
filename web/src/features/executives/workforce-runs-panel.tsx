"use client";

import { AlertTriangle, Bot, Check, Play, RefreshCw, Square } from "lucide-react";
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
import { useCoordinationRuns, useOperationalAlerts, useWorkforce } from "./hooks";

export function WorkforceRunsPanel() {
  const wf = useWorkforce(true);
  const runs = useCoordinationRuns(true);
  const alerts = useOperationalAlerts(true);

  const [objective, setObjective] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const startRun = async (e: FormEvent) => {
    e.preventDefault();
    if (!objective.trim()) return;
    setBusyId("start");
    setErr(null);
    setInfo(null);
    try {
      await executivesApi.startCoordination(objective.trim());
      setObjective("");
      await runs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not start coordination run.");
    } finally {
      setBusyId(null);
    }
  };

  const executeRun = async (runId: string) => {
    setBusyId(runId);
    setErr(null);
    setInfo(null);
    try {
      const res = await executivesApi.executeRun(runId);
      if (res.provider_unconfigured) {
        setErr(res.errors?.[0] ?? "No LLM provider is configured. Configure ROUTER_MODEL_BASE_URL and ROUTER_MODEL.");
      } else {
        setInfo(`Executed ${res.contributions ?? 0} executive contribution(s). Status: ${res.status}.`);
      }
      await Promise.all([runs.mutate(), alerts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Execution failed.");
    } finally {
      setBusyId(null);
    }
  };

  const cancelRun = async (runId: string) => {
    setBusyId(runId);
    setErr(null);
    try {
      await executivesApi.cancelRun(runId);
      await runs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not cancel run.");
    } finally {
      setBusyId(null);
    }
  };

  const sweep = async () => {
    setBusyId("sweep");
    setErr(null);
    try {
      const res = await executivesApi.sweepAlerts();
      setInfo(`Operational sweep finished (${res.created} new alert(s)).`);
      await alerts.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not sweep alerts.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="Workforce & execution error">{err}</Notice> : null}
      {info ? <Notice tone="success" title="Execution update">{info}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Bounded DAG Execution Runs</PanelTitle>
            <PanelDescription>
              Launch real LLM-backed executive collaboration runs with depth/step limits, token budgets, cancellation, and conflict detection.
            </PanelDescription>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void startRun(e)} className="flex flex-wrap gap-2">
            <Input
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="Issue founder objective (e.g. Market-entry strategy for enterprise AI product)..."
              className="min-w-[16rem] flex-1"
              aria-label="Executive objective"
            />
            <Button type="submit" size="sm" variant="primary" disabled={busyId !== null || !objective.trim()}>
              <Play size={13} aria-hidden="true" />
              Create run
            </Button>
          </form>

          {runs.isLoading ? (
            <SkeletonRows rows={3} />
          ) : !runs.data?.length ? (
            <EmptyState title="No execution runs yet" description="Create an objective above, then click Execute to coordinate executives." />
          ) : (
            <div className="space-y-3">
              {runs.data.map((r) => (
                <div key={r.id} className="rounded-md border border-rule bg-surface-muted p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-foreground">{r.objective}</span>
                        <Badge variant="neutral">{r.step_count}/{r.max_steps} steps · d≤{r.max_depth}</Badge>
                        <Badge variant="neutral" className="tabular">{r.tokens_used}/{r.execution_budget_tokens} tok</Badge>
                        <StatusPill status={r.status} variant="plain" />
                      </div>
                      {r.ceo_consolidation ? (
                        <p className="mt-1 text-caption text-muted-foreground">{r.ceo_consolidation}</p>
                      ) : null}
                      {r.conflict_summary ? (
                        <p className="mt-1 text-caption text-attention">{r.conflict_summary}</p>
                      ) : null}
                    </div>
                    <div className="flex items-center gap-1.5">
                      {r.status !== "cancelled" && r.status !== "completed" ? (
                        <>
                          <Button size="sm" variant="primary" disabled={busyId === r.id} onClick={() => void executeRun(r.id)}>
                            <Play size={12} aria-hidden="true" />
                            Execute
                          </Button>
                          <Button size="sm" variant="ghost" disabled={busyId === r.id} onClick={() => void cancelRun(r.id)}>
                            <Square size={12} aria-hidden="true" />
                            Cancel
                          </Button>
                        </>
                      ) : null}
                    </div>
                  </div>
                  {r.steps.length > 0 ? (
                    <ul className="mt-2.5 space-y-1 border-t border-rule pt-2 text-caption">
                      {r.steps.map((s) => (
                        <li key={s.id} className="flex flex-wrap items-center justify-between gap-2">
                          <span>
                            <strong className="text-foreground">{s.from_role.toUpperCase()}</strong>
                            {" → "}
                            <strong className="text-foreground">{(s.to_role ?? s.to_agent_name ?? "target").toUpperCase()}</strong>
                            {s.model_used ? <span className="ml-1 text-muted-foreground">({s.model_used})</span> : null}
                            {s.error ? <span className="ml-2 text-danger">{s.error.slice(0, 120)}</span> : null}
                          </span>
                          <StatusPill status={s.status} variant="plain" />
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <Bot className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>AI Workforce (Demarly Agent Roster)</PanelTitle>
              <PanelDescription>Live agent availability, adapter types, open handoffs, and assigned departments.</PanelDescription>
            </div>
          </div>
          <Badge>{wf.data?.length ?? 0} agents</Badge>
        </PanelHeader>
        <PanelBody>
          {wf.isLoading ? (
            <SkeletonRows rows={3} />
          ) : !wf.data?.length ? (
            <EmptyState title="No agents registered" description="Connect agents under Agents to assign them to departments." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Agent</TableHead>
                  <TableHead>Adapter</TableHead>
                  <TableHead>Departments</TableHead>
                  <TableHead>Open handoffs</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {wf.data.map((a) => (
                  <TableRow key={a.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{a.name}</div>
                      <div className="text-caption text-muted-foreground">{a.title}</div>
                    </TableCell>
                    <TableCell><Badge variant="neutral">{a.adapter_type}</Badge></TableCell>
                    <TableCell className="text-caption text-muted-foreground">
                      {a.departments.length > 0 ? a.departments.map((d) => d.department_name).join(", ") : "Unassigned"}
                    </TableCell>
                    <TableCell className="tabular">{a.open_handoffs}</TableCell>
                    <TableCell><StatusPill status={a.status} variant="plain" /></TableCell>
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
            <AlertTriangle className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Operational Alerts</PanelTitle>
              <PanelDescription>Deduplicated overdue tasks, blocked OKRs, execution failures, and pending approvals.</PanelDescription>
            </div>
          </div>
          <Button size="sm" variant="secondary" disabled={busyId === "sweep"} onClick={() => void sweep()}>
            <RefreshCw size={13} aria-hidden="true" />
            Run sweep
          </Button>
        </PanelHeader>
        <PanelBody>
          {!alerts.data?.length ? (
            <EmptyState title="No open operational alerts" description="Background sweeps monitor tasks, OKRs, executions, and approvals." />
          ) : (
            <ul className="divide-y divide-rule rounded-md border border-rule">
              {alerts.data.map((al) => (
                <li key={al.id} className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-caption">
                  <div>
                    <Badge variant={al.severity === "critical" ? "attention" : "neutral"}>{al.alert_kind}</Badge>
                    <span className="ml-2 font-medium text-foreground">{al.title}</span>
                    {al.details ? <span className="ml-2 text-muted-foreground">{al.details}</span> : null}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      await executivesApi.resolveAlert(al.id);
                      await alerts.mutate();
                    }}
                  >
                    <Check size={13} aria-hidden="true" />
                    Resolve
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </PanelBody>
      </Panel>
    </div>
  );
}
