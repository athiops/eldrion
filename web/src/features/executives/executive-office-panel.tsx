"use client";

import { Settings2 } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsPanel, TabsTab } from "@/components/ui/tabs";

import { DecisionCenterPanel } from "./decision-center-panel";
import { DeliverablesPanel } from "./deliverables-panel";
import { DepartmentsOkrPanel } from "./departments-okr-panel";
import { ExecutiveRevisionsPanel } from "./executive-revisions-drawer";
import { useDecisionCenter, useExecutives, useOperationalAlerts, useProviderStatus } from "./hooks";
import { WorkforceRunsPanel } from "./workforce-runs-panel";

export function ExecutiveOfficePanel() {
  const execs = useExecutives(true);
  const providerStatus = useProviderStatus(true);
  const dc = useDecisionCenter(true);
  const alerts = useOperationalAlerts(true);

  const [selectedExecId, setSelectedExecId] = useState<string | null>(null);
  const selectedExec = execs.data?.find((e) => e.id === selectedExecId) ?? null;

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
      </TabsList>

      <TabsPanel value="executives" className="flex flex-col gap-4">
        <Panel>
          <PanelHeader>
            <div>
              <PanelTitle>AI Executive Office (9 roles)</PanelTitle>
              <PanelDescription>
                Stable mandates with versioned revisions, provider/model management, and safe rollback.
              </PanelDescription>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant={providerStatus.data?.configured ? "strong" : "attention"}>
                {providerStatus.data?.configured ? "Provider ready" : "Provider unconfigured"}
              </Badge>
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
    </Tabs>
  );
}
