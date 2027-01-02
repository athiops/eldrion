"use client";

import { Activity, FileText, Settings2, Wifi } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsPanel, TabsTab } from "@/components/ui/tabs";
import { isApiError } from "@/lib/api";

import { executivesApi } from "./api";
import { AutonomyPanel } from "./autonomy-panel";
import { DecisionCenterPanel } from "./decision-center-panel";
import { DeliverablesPanel } from "./deliverables-panel";
import { DepartmentsOkrPanel } from "./departments-okr-panel";
import { ExecutiveRevisionsPanel } from "./executive-revisions-drawer";
import {
  useCeoPicture,
  useDecisionCenter,
  useExecutiveAudit,
  useExecutives,
  useOperationalAlerts,
  useProviderStatus,
} from "./hooks";
import { WorkforceRunsPanel } from "./workforce-runs-panel";

function MetricTile({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
      <p className="text-caption text-muted-foreground">{label}</p>
      <p className="text-lg font-semibold text-foreground tabular">{value}</p>
    </div>
  );
}

export function ExecutiveOfficePanel() {
  const execs = useExecutives(true);
  const providerStatus = useProviderStatus(true);
  const dc = useDecisionCenter(true);
  const alerts = useOperationalAlerts(true);
  const ceo = useCeoPicture(true);
  const audit = useExecutiveAudit(true);

  const [selectedExecId, setSelectedExecId] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<{ tone: "success" | "attention" | "danger"; title: string; body: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const selectedExec = execs.data?.find((e) => e.id === selectedExecId) ?? null;

  const testProvider = async () => {
    setBusy(true);
    setStatusMsg(null);
    try {
      const res = await executivesApi.providerTest();
      if (res.ok) {
        setStatusMsg({
          tone: "success",
          title: "Provider connected",
          body: `${res.provider ?? "provider"} responded (${res.model ?? "model"}, ${res.latency_ms ?? 0}ms).`,
        });
      } else {
        setStatusMsg({
          tone: "attention",
          title: `Provider check: ${res.status}`,
          body: res.error ?? "Configure ROUTER_MODEL_BASE_URL and ROUTER_MODEL to enable live execution.",
        });
      }
    } catch (error) {
      setStatusMsg({
        tone: "danger",
        title: "Provider test failed",
        body: isApiError(error) ? error.message : "Could not run provider check.",
      });
    } finally {
      setBusy(false);
    }
  };

  const genBrief = async (kind: "daily_brief" | "weekly_brief") => {
    setBusy(true);
    setStatusMsg(null);
    try {
      const rpt = await executivesApi.generateCeoReport(kind);
      setStatusMsg({
        tone: "success",
        title: `${kind === "daily_brief" ? "Daily" : "Weekly"} CEO brief generated`,
        body: rpt.summary,
      });
      await Promise.all([ceo.mutate(), audit.mutate()]);
    } catch (error) {
      setStatusMsg({
        tone: "danger",
        title: "Report generation failed",
        body: isApiError(error) ? error.message : "Could not generate executive report.",
      });
    } finally {
      setBusy(false);
    }
  };

  const h = ceo.data?.company_health;

  return (
    <Tabs defaultValue="executives" className="flex flex-col gap-4">
      <TabsList>
        <TabsTab value="executives">Executives &amp; Models</TabsTab>
        <TabsTab value="okrs">Departments &amp; OKRs</TabsTab>
        <TabsTab value="decisions">
          Decision Center{dc.data?.pending_total ? ` (${dc.data.pending_total})` : ""}
        </TabsTab>
        <TabsTab value="workforce">
          Workforce &amp; Runs{alerts.data?.length ? ` (${alerts.data.length})` : ""}
        </TabsTab>
        <TabsTab value="deliverables">Deliverables &amp; Briefs</TabsTab>
        <TabsTab value="autonomy">Autonomy</TabsTab>
        <TabsTab value="audit">Audit</TabsTab>
      </TabsList>

      <TabsPanel value="executives" className="flex flex-col gap-4">
        {statusMsg ? (
          <Notice tone={statusMsg.tone} title={statusMsg.title}>
            {statusMsg.body}
          </Notice>
        ) : null}

        {h ? (
          <Panel>
            <PanelHeader>
              <div>
                <PanelTitle>CEO Operational Picture</PanelTitle>
                <PanelDescription>
                  Live company-scoped health across projects, OKRs, workforce, findings, and founder approvals.
                </PanelDescription>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Button size="sm" variant="secondary" disabled={busy} onClick={() => void genBrief("daily_brief")}>
                  <FileText size={13} aria-hidden="true" />
                  Daily brief
                </Button>
                <Button size="sm" variant="secondary" disabled={busy} onClick={() => void genBrief("weekly_brief")}>
                  <FileText size={13} aria-hidden="true" />
                  Weekly brief
                </Button>
              </div>
            </PanelHeader>
            <PanelBody className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-6">
              <MetricTile label="Active projects" value={h.active_projects} />
              <MetricTile label="Delayed projects" value={h.delayed_projects} />
              <MetricTile label="Overdue tasks" value={h.overdue_tasks} />
              <MetricTile label="Blocked OKRs" value={h.blocked_okrs} />
              <MetricTile label="Critical findings" value={h.critical_findings} />
              <MetricTile label="Pending decisions" value={h.pending_founder_decisions} />
            </PanelBody>
          </Panel>
        ) : null}

        <Panel>
          <PanelHeader>
            <div>
              <PanelTitle>AI Executive Office (9 roles)</PanelTitle>
              <PanelDescription>
                Management roles with graduated autonomy (Levels 0-4), versioned revisions, and safe rollback.
              </PanelDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={providerStatus.data?.configured ? "strong" : "attention"}>
                {providerStatus.data?.configured ? "Provider ready" : "Provider unconfigured"}
              </Badge>
              <Button size="sm" variant="secondary" disabled={busy} onClick={() => void testProvider()}>
                <Wifi size={13} aria-hidden="true" />
                Test provider
              </Button>
              <Badge>{execs.data?.length ?? 0} roles</Badge>
            </div>
          </PanelHeader>
          <PanelBody>
            {execs.isLoading ? (
              <SkeletonRows rows={3} />
            ) : (
              <div className="grid gap-3 md:grid-cols-3">
                {(execs.data ?? []).map((ex) => (
                  <div key={ex.id} className="flex flex-col justify-between rounded-md border border-rule bg-surface-muted p-3.5">
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-small font-semibold text-foreground">{ex.display_name}</span>
                        <Badge variant="strong">{ex.role_key.toUpperCase()}</Badge>
                      </div>
                      <p className="mt-0.5 text-caption text-muted-foreground">{ex.title}</p>
                      <p className="mt-2 line-clamp-2 text-caption text-muted-foreground">
                        {ex.active_revision?.mandate}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {ex.department_name ? <Badge>{ex.department_name}</Badge> : null}
                        <Badge variant="neutral">v{ex.active_revision?.version ?? 1}</Badge>
                        <Badge variant="neutral">L{ex.active_revision?.autonomy_level ?? 1}</Badge>
                        <Badge variant="neutral">
                          {ex.active_revision?.model_name ?? ex.active_revision?.model_profile_ref ?? "default model"}
                        </Badge>
                      </div>
                    </div>
                    <div className="mt-3 flex justify-end">
                      <Button size="sm" variant="secondary" onClick={() => setSelectedExecId(ex.id)}>
                        <Settings2 size={13} aria-hidden="true" />
                        Configure
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </PanelBody>
        </Panel>

        {selectedExec ? (
          <ExecutiveRevisionsPanel
            executive={selectedExec}
            providerStatus={providerStatus.data}
            onUpdated={execs.mutate}
            onClose={() => setSelectedExecId(null)}
          />
        ) : null}
      </TabsPanel>

      <TabsPanel value="okrs">
        <DepartmentsOkrPanel />
      </TabsPanel>

      <TabsPanel value="decisions">
        <DecisionCenterPanel />
      </TabsPanel>

      <TabsPanel value="workforce">
        <WorkforceRunsPanel />
      </TabsPanel>

      <TabsPanel value="deliverables">
        <DeliverablesPanel />
      </TabsPanel>

      <TabsPanel value="autonomy">
        <AutonomyPanel />
      </TabsPanel>

      <TabsPanel value="audit">
        <Panel>
          <PanelHeader>
            <div className="flex items-center gap-2">
              <Activity className="size-4 text-muted-foreground" aria-hidden="true" />
              <div>
                <PanelTitle>Executive &amp; Autonomy Audit Trail</PanelTitle>
                <PanelDescription>
                  Immutable activity log of delegations, handoff dispatches, retries, policy locks, and founder decisions.
                </PanelDescription>
              </div>
            </div>
          </PanelHeader>
          <PanelBody>
            {audit.isLoading ? (
              <SkeletonRows rows={4} />
            ) : !audit.data?.length ? (
              <EmptyState title="No audit events yet" description="Actions taken across executives and autonomy gates appear here." />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Action</TableHead>
                    <TableHead>Entity</TableHead>
                    <TableHead>Details</TableHead>
                    <TableHead>When</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {audit.data.map((ev) => (
                    <TableRow key={ev.id}>
                      <TableCell className="font-mono text-caption text-foreground">{ev.action}</TableCell>
                      <TableCell className="text-caption text-muted-foreground">{ev.entity_type}</TableCell>
                      <TableCell className="max-w-md truncate text-caption text-muted-foreground">
                        {JSON.stringify(ev.details)}
                      </TableCell>
                      <TableCell className="text-caption text-muted-foreground tabular">
                        {new Date(ev.created_at).toLocaleString()}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </PanelBody>
        </Panel>
      </TabsPanel>
    </Tabs>
  );
}
