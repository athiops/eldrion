"use client";

import { AlertTriangle, Bot, Check, Play, RefreshCw, RotateCcw, Send, Square, UserMinus, UserPlus } from "lucide-react";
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
import { useCoordinationRuns, useDepartments, useOperationalAlerts, useWorkforce } from "./hooks";

export function WorkforceRunsPanel() {
  const wf = useWorkforce(true);
  const depts = useDepartments(true);
  const runs = useCoordinationRuns(true);
  const alerts = useOperationalAlerts(true);

  const [objective, setObjective] = useState("");
  const [assignAgentId, setAssignAgentId] = useState("");
  const [assignDeptId, setAssignDeptId] = useState("");
  const [assignRole, setAssignRole] = useState("Specialist");
  const [dispatchAgentByStep, setDispatchAgentByStep] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const effAgentId = assignAgentId || wf.data?.[0]?.id || "";
  const effDeptId = assignDeptId || depts.data?.[0]?.id || "";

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

  const assignAgent = async (e: FormEvent) => {
    e.preventDefault();
    if (!effAgentId || !effDeptId) return;
    setBusyId("assign");
    setErr(null);
    setInfo(null);
    try {
      await executivesApi.assignAgent(effDeptId, {
        agent_id: effAgentId,
        role_label: assignRole.trim() || "Specialist",
      });
      setInfo("Agent assigned to department.");
      await Promise.all([wf.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not assign agent.");
    } finally {
      setBusyId(null);
    }
  };

  const revokeAgent = async (deptId: string, agentId: string) => {
    setBusyId(`rev-${deptId}-${agentId}`);
    setErr(null);
    try {
      await executivesApi.revokeAgent(deptId, agentId);
      await Promise.all([wf.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not remove assignment.");
    } finally {
      setBusyId(null);
    }
  };

  const dispatchStep = async (stepId: string) => {
    const agentId = dispatchAgentByStep[stepId] || wf.data?.[0]?.id;
    if (!agentId) return;
    setBusyId(`disp-${stepId}`);
    setErr(null);
    setInfo(null);
    try {
      await executivesApi.dispatchStepHandoff(stepId, agentId);
      setInfo("Step dispatched as an agent handoff.");
      await Promise.all([runs.mutate(), wf.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not dispatch step handoff.");
    } finally {
      setBusyId(null);
    }
  };

  const retryStep = async (stepId: string) => {
    setBusyId(`retry-${stepId}`);
    setErr(null);
    try {
      await executivesApi.retryStep(stepId);
      setInfo("Created recovery attempt step.");
      await runs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not retry step.");
    } finally {
      setBusyId(null);
    }
  };

  const cancelStep = async (stepId: string) => {
    setBusyId(`cancel-${stepId}`);
    setErr(null);
    try {
      await executivesApi.cancelStep(stepId);
      await runs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not cancel step.");
    } finally {
      setBusyId(null);
    }
  };

  const sweep = async () => {
    setBusyId("sweep");
    setErr(null);
    try {
      const res = await executivesApi.sweepAlerts();
      setInfo(`Proactive intelligence sweep finished (${res.created} new finding(s)).`);
      await alerts.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not sweep findings.");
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
              Launch real LLM-backed executive collaboration runs with step-level handoff dispatch, retry, cancellation, and cost tracking.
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
                        {r.cost_usd && Number(r.cost_usd) > 0 ? (
                          <Badge variant="neutral" className="tabular">${Number(r.cost_usd).toFixed(4)}</Badge>
                        ) : null}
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
                    <ul className="mt-2.5 space-y-2 border-t border-rule pt-2 text-caption">
                      {r.steps.map((s) => (
                        <li key={s.id} className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <strong className="text-foreground">{s.from_role.toUpperCase()}</strong>
                            <span>→</span>
                            <strong className="text-foreground">{(s.to_role ?? s.to_agent_name ?? "target").toUpperCase()}</strong>
                            {s.model_used ? <span className="text-muted-foreground">({s.model_used})</span> : null}
                            {s.handoff_state ? <Badge variant="neutral">handoff: {s.handoff_state}</Badge> : null}
                            {s.retried_from_step_id ? <Badge variant="neutral">retry</Badge> : null}
                            {s.error ? <span className="text-danger">{s.error.slice(0, 120)}</span> : null}
                          </div>
                          <div className="flex flex-wrap items-center gap-1">
                            {!s.handoff_id && s.status !== "cancelled" && wf.data?.length ? (
                              <>
                                <select
                                  aria-label={`Select agent for step ${s.id}`}
                                  value={dispatchAgentByStep[s.id] ?? wf.data[0]?.id ?? ""}
                                  onChange={(e) => setDispatchAgentByStep((m) => ({ ...m, [s.id]: e.target.value }))}
                                  className="h-7 rounded border border-rule bg-surface px-1.5 text-caption text-foreground"
                                >
                                  {wf.data.map((ag) => (
                                    <option key={ag.id} value={ag.id}>{ag.name}</option>
                                  ))}
                                </select>
                                <Button size="sm" variant="ghost" disabled={busyId === `disp-${s.id}`} onClick={() => void dispatchStep(s.id)}>
                                  <Send size={11} aria-hidden="true" />
                                  Dispatch
                                </Button>
                              </>
                            ) : null}
                            {["failed", "timed_out", "escalated"].includes(s.status) ? (
                              <Button size="sm" variant="secondary" disabled={busyId === `retry-${s.id}`} onClick={() => void retryStep(s.id)}>
                                <RotateCcw size={11} aria-hidden="true" />
                                Retry
                              </Button>
                            ) : null}
                            {!["cancelled", "verified"].includes(s.status) ? (
                              <Button size="sm" variant="ghost" disabled={busyId === `cancel-${s.id}`} onClick={() => void cancelStep(s.id)}>
                                <Square size={11} aria-hidden="true" />
                              </Button>
                            ) : null}
                            <StatusPill status={s.status} variant="plain" />
                          </div>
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
              <PanelTitle>AI Workforce &amp; Department Assignments</PanelTitle>
              <PanelDescription>Manage agent-to-department assignments, capabilities, availability, and open handoffs.</PanelDescription>
            </div>
          </div>
          <Badge>{wf.data?.length ?? 0} agents</Badge>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          {wf.data?.length && depts.data?.length ? (
            <form onSubmit={(e) => void assignAgent(e)} className="flex flex-wrap gap-2">
              <select
                aria-label="Agent to assign"
                value={effAgentId}
                onChange={(e) => setAssignAgentId(e.target.value)}
                className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
              >
                {wf.data.map((a) => (
                  <option key={a.id} value={a.id}>{a.name}</option>
                ))}
              </select>
              <select
                aria-label="Department to assign"
                value={effDeptId}
                onChange={(e) => setAssignDeptId(e.target.value)}
                className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
              >
                {depts.data.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
              <Input
                value={assignRole}
                onChange={(e) => setAssignRole(e.target.value)}
                placeholder="Role label (e.g. Specialist)"
                className="w-44"
                aria-label="Agent role label"
              />
              <Button type="submit" size="sm" variant="primary" disabled={busyId === "assign"}>
                <UserPlus size={13} aria-hidden="true" />
                Assign
              </Button>
            </form>
          ) : null}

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
                      {a.departments.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {a.departments.map((d) => (
                            <span key={d.department_id} className="inline-flex items-center gap-1 rounded border border-rule bg-surface px-1.5 py-0.5">
                              {d.department_name} ({d.role_label})
                              <button
                                type="button"
                                aria-label={`Remove ${a.name} from ${d.department_name}`}
                                onClick={() => void revokeAgent(d.department_id, a.id)}
                                className="text-muted-foreground hover:text-danger"
                              >
                                <UserMinus size={11} aria-hidden="true" />
                              </button>
                            </span>
                          ))}
                        </div>
                      ) : "Unassigned"}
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
              <PanelTitle>Proactive Intelligence Findings</PanelTitle>
              <PanelDescription>
                Evidence-backed detection of delays, bottlenecks, unassigned work, repeated failures, conflicts, risks, and opportunities.
              </PanelDescription>
            </div>
          </div>
          <Button size="sm" variant="secondary" disabled={busyId === "sweep"} onClick={() => void sweep()}>
            <RefreshCw size={13} aria-hidden="true" />
            Run sweep
          </Button>
        </PanelHeader>
        <PanelBody>
          {!alerts.data?.length ? (
            <EmptyState title="No open operational findings" description="Background sweeps monitor tasks, projects, OKRs, executions, workforce, and approvals." />
          ) : (
            <ul className="divide-y divide-rule rounded-md border border-rule">
              {alerts.data.map((al) => (
                <li key={al.id} className="flex flex-wrap items-start justify-between gap-2 px-3.5 py-2.5 text-caption">
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={al.severity === "critical" ? "attention" : "neutral"}>{al.alert_kind}</Badge>
                      {al.confidence ? <Badge variant="neutral">{al.confidence} conf</Badge> : null}
                      {al.responsible_role ? <Badge variant="neutral">{al.responsible_role.toUpperCase()}</Badge> : null}
                      {al.requires_founder_approval ? <Badge variant="strong">Founder approval</Badge> : null}
                      <span className="font-medium text-foreground">{al.title}</span>
                    </div>
                    {al.details ? <p className="text-muted-foreground">{al.details}</p> : null}
                    {al.recommended_action ? (
                      <p className="text-muted-foreground">Recommended: {al.recommended_action}</p>
                    ) : null}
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
