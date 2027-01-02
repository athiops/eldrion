"use client";

import { Lock, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { Page } from "@/components/ui/page";
import { PageHeader } from "@/components/ui/page-header";
import { Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsPanel, TabsTab } from "@/components/ui/tabs";
import { ExecutiveOfficePanel } from "@/features/executives/executive-office-panel";
import { IntelligencePanel } from "@/features/intelligence/intelligence-panel";
import { DailyItemsPanel, ProjectsTasksPanel } from "@/features/work/work-panels";
import { isApiError } from "@/lib/api";

import { workspacesApi } from "./api";
import { useCommandSummary, useWorkspaceDetail, useWorkspacePolicies, useWorkspaces } from "./hooks";
import type { CommandWorkspaceCard, PolicyItem, WorkspaceKind } from "./types";

const AUTONOMY_LABEL: Record<number, string> = {
  0: "Level 0 · Observe",
  1: "Level 1 · Recommend",
  2: "Level 2 · Internal tasks",
  3: "Level 3 · Multi-agent",
  4: "Level 4 · Founder approval",
};

function StatTile({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-rule bg-surface-muted px-3.5 py-2.5">
      <p className="text-caption text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-lg font-semibold text-foreground tabular">{value}</p>
    </div>
  );
}

function CommandCard({ card, href, description }: { card: CommandWorkspaceCard; href: string; description: string }) {
  return (
    <Panel>
      <PanelHeader className="flex-nowrap items-start">
        <div className="min-w-0">
          <PanelTitle>{card.name}</PanelTitle>
          <PanelDescription>{description}</PanelDescription>
        </div>
        <Badge variant="strong" className="shrink-0">
          {card.kind === "personal" ? "Private" : "Company"}
        </Badge>
      </PanelHeader>
      <PanelBody className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <StatTile label="Active projects" value={card.counts.active_projects ?? 0} />
          <StatTile label="Open tasks" value={card.counts.open_tasks ?? 0} />
          <StatTile label="Agents" value={card.counts.agents} />
          <StatTile label="Threads" value={card.counts.threads} />
          <StatTile label="Knowledge pages" value={card.counts.kb_pages} />
          <StatTile label="Pending approvals" value={card.counts.pending_approvals} />
          <StatTile label="Members" value={card.counts.members} />
          <StatTile label="Locked policies" value={card.counts.locked_policies} />
        </div>
        <div className="flex items-center justify-between border-t border-rule pt-3">
          <span className="text-caption text-muted-foreground">Role: {card.role_key}</span>
          <Link href={href} className={buttonVariants({ variant: "secondary", size: "sm" })}>
            Open workspace
          </Link>
        </div>
      </PanelBody>
    </Panel>
  );
}

export function CommandView() {
  const { data, error, isLoading, mutate } = useCommandSummary();

  return (
    <Page>
      <PageHeader
        slug="Federated overview"
        title="Command"
        description="Read-only executive snapshot combining authorized Personal and Eldrion HQ summaries without mixing workspace data."
      />
      {error && !data ? (
        <Notice
          tone="danger"
          title="Could not load Command summary"
          action={<Button size="sm" variant="secondary" onClick={() => void mutate()}>Retry</Button>}
        >
          {isApiError(error) ? error.message : "Check that the API is running and migrations are applied."}
        </Notice>
      ) : isLoading || !data ? (
        <SkeletonRows rows={4} />
      ) : (
        <div className="flex flex-col gap-6">
          <Notice tone="neutral" title="Strict workspace isolation active">
            Personal and Eldrion HQ are queried as separate PostgreSQL tenants under {data.organization_name}. Cross-workspace data sharing requires explicit authorization.
          </Notice>
          <div className="grid gap-5 lg:grid-cols-2">
            {data.company ? (
              <CommandCard
                card={data.company}
                href="/hq"
                description="Eldrion business operations, AI workforce, knowledge, and approvals."
              />
            ) : null}
            {data.personal ? (
              <CommandCard
                card={data.personal}
                href="/personal"
                description="Strictly owner-private workspace for personal projects, research, and learning."
              />
            ) : null}
          </div>

          {data.company_operations ? (
            <div className="grid gap-5 lg:grid-cols-3">
              <Panel>
                <PanelHeader>
                  <PanelTitle>Executive priorities</PanelTitle>
                  <Badge>{data.company_operations.priorities.length}</Badge>
                </PanelHeader>
                <PanelBody>
                  {data.company_operations.priorities.length === 0 ? (
                    <p className="text-caption text-muted-foreground">No active executive priorities.</p>
                  ) : (
                    <ul className="space-y-2 text-caption">
                      {data.company_operations.priorities.map((p) => (
                        <li key={p.id} className="flex items-start justify-between gap-2">
                          <div>
                            <p className="font-medium text-foreground">{p.title}</p>
                            <p className="text-muted-foreground">{p.department_name}{p.due_date ? ` · Due ${p.due_date}` : ""}</p>
                          </div>
                          <StatusPill status={p.status} variant="plain" />
                        </li>
                      ))}
                    </ul>
                  )}
                </PanelBody>
              </Panel>

              <Panel>
                <PanelHeader>
                  <PanelTitle>Operational alerts</PanelTitle>
                  <Badge variant={data.company_operations.alerts.length ? "attention" : "neutral"}>
                    {data.company_operations.alerts.length}
                  </Badge>
                </PanelHeader>
                <PanelBody>
                  {data.company_operations.alerts.length === 0 ? (
                    <p className="text-caption text-muted-foreground">No open operational alerts.</p>
                  ) : (
                    <ul className="space-y-2 text-caption">
                      {data.company_operations.alerts.map((al) => (
                        <li key={al.id}>
                          <div className="flex items-center gap-1.5">
                            <Badge variant={al.severity === "critical" ? "attention" : "neutral"}>{al.severity}</Badge>
                            <span className="font-medium text-foreground">{al.title}</span>
                          </div>
                          {al.recommended_action ? (
                            <p className="mt-0.5 text-muted-foreground">{al.recommended_action}</p>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </PanelBody>
              </Panel>

              <Panel>
                <PanelHeader>
                  <PanelTitle>Decisions &amp; workforce</PanelTitle>
                  <Badge variant={data.company_operations.pending_decisions + data.company_operations.pending_connector_approvals > 0 ? "strong" : "neutral"}>
                    {data.company_operations.pending_decisions + data.company_operations.pending_connector_approvals} pending
                  </Badge>
                </PanelHeader>
                <PanelBody className="flex flex-col gap-3 text-caption">
                  <div className="grid grid-cols-2 gap-2">
                    <StatTile label="Exec decisions" value={data.company_operations.pending_decisions} />
                    <StatTile label="Approvals" value={data.company_operations.pending_connector_approvals} />
                    <StatTile label="Busy agents" value={data.company_operations.workforce.busy_agents} />
                    <StatTile label="Open handoffs" value={data.company_operations.workforce.open_handoffs} />
                  </div>
                  <Link href="/hq" className={buttonVariants({ variant: "secondary", size: "sm" })}>
                    Review in Eldrion HQ
                  </Link>
                </PanelBody>
              </Panel>

              <Panel>
                <PanelHeader>
                  <PanelTitle>Active projects</PanelTitle>
                  <Badge>{data.company_operations.active_projects.length}</Badge>
                </PanelHeader>
                <PanelBody>
                  {data.company_operations.active_projects.length === 0 ? (
                    <p className="text-caption text-muted-foreground">No active company projects.</p>
                  ) : (
                    <ul className="space-y-1.5 text-caption">
                      {data.company_operations.active_projects.map((p) => (
                        <li key={p.id} className="flex items-center justify-between gap-2">
                          <span className="font-medium text-foreground">{p.title}</span>
                          <Badge variant="neutral">{p.priority}</Badge>
                        </li>
                      ))}
                    </ul>
                  )}
                </PanelBody>
              </Panel>

              <Panel>
                <PanelHeader>
                  <PanelTitle>Recent deliverables</PanelTitle>
                  <Badge>{data.company_operations.recent_deliverables.length}</Badge>
                </PanelHeader>
                <PanelBody>
                  {data.company_operations.recent_deliverables.length === 0 ? (
                    <p className="text-caption text-muted-foreground">No deliverables recorded yet.</p>
                  ) : (
                    <ul className="space-y-1.5 text-caption">
                      {data.company_operations.recent_deliverables.map((d) => (
                        <li key={d.id} className="flex items-center justify-between gap-2">
                          <span className="truncate font-medium text-foreground">{d.title}</span>
                          <Badge variant="neutral">{d.status}</Badge>
                        </li>
                      ))}
                    </ul>
                  )}
                </PanelBody>
              </Panel>

              <Panel>
                <PanelHeader>
                  <PanelTitle>Upcoming deadlines</PanelTitle>
                  <Badge>{data.company_operations.upcoming_deadlines.length}</Badge>
                </PanelHeader>
                <PanelBody>
                  {data.company_operations.upcoming_deadlines.length === 0 ? (
                    <p className="text-caption text-muted-foreground">No company deadlines in the next 14 days.</p>
                  ) : (
                    <ul className="space-y-1.5 text-caption">
                      {data.company_operations.upcoming_deadlines.map((d, idx) => (
                        <li key={`${d.kind}-${d.title}-${idx}`} className="flex items-center justify-between gap-2">
                          <span className="truncate text-foreground">{d.title}</span>
                          <span className="text-muted-foreground tabular">{d.due_date}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </PanelBody>
              </Panel>
            </div>
          ) : null}

          {data.personal_overview ? (
            <Panel>
              <PanelHeader>
                <div>
                  <PanelTitle>Personal focus &amp; deadlines (owner-private)</PanelTitle>
                  <PanelDescription>Rendered strictly for your owner session; never shared with Eldrion HQ agents.</PanelDescription>
                </div>
                <Link href="/personal" className={buttonVariants({ variant: "secondary", size: "sm" })}>
                  Open Personal
                </Link>
              </PanelHeader>
              <PanelBody className="grid gap-4 md:grid-cols-2 text-caption">
                <div>
                  <p className="mb-1.5 font-semibold text-foreground">Open focus &amp; reminders</p>
                  {data.personal_overview.focus_open.length === 0 ? (
                    <p className="text-muted-foreground">All caught up for today.</p>
                  ) : (
                    <ul className="space-y-1">
                      {data.personal_overview.focus_open.map((f) => (
                        <li key={f.id} className="flex items-center justify-between gap-2">
                          <span className="text-foreground">{f.title}</span>
                          <span className="text-muted-foreground tabular">{f.day_date}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <p className="mb-1.5 font-semibold text-foreground">Upcoming personal deadlines</p>
                  {data.personal_overview.upcoming_deadlines.length === 0 ? (
                    <p className="text-muted-foreground">No upcoming personal deadlines.</p>
                  ) : (
                    <ul className="space-y-1">
                      {data.personal_overview.upcoming_deadlines.map((d, idx) => (
                        <li key={`${d.title}-${idx}`} className="flex items-center justify-between gap-2">
                          <span className="text-foreground">{d.title}</span>
                          <span className="text-muted-foreground tabular">{d.due_date}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </PanelBody>
            </Panel>
          ) : null}
          <Panel>
            <PanelHeader>
              <PanelTitle>Shared platform modules</PanelTitle>
            </PanelHeader>
            <PanelBody className="flex flex-wrap gap-2">
              <Link href="/hq" className={buttonVariants({ variant: "secondary", size: "sm" })}>Executive Office</Link>
              <Link href="/growth" className={buttonVariants({ variant: "secondary", size: "sm" })}>Growth &amp; revenue</Link>
              <Link href="/engineering" className={buttonVariants({ variant: "secondary", size: "sm" })}>Product engineering</Link>
              <Link href="/email" className={buttonVariants({ variant: "secondary", size: "sm" })}>Email intelligence</Link>
              <Link href="/desk" className={buttonVariants({ variant: "secondary", size: "sm" })}>Desk</Link>
              <Link href="/agents" className={buttonVariants({ variant: "secondary", size: "sm" })}>Agents &amp; readiness</Link>
              <Link href="/connectors" className={buttonVariants({ variant: "secondary", size: "sm" })}>Connectors &amp; approvals</Link>
              <Link href="/knowledge" className={buttonVariants({ variant: "secondary", size: "sm" })}>Knowledge</Link>
              <Link href="/settings" className={buttonVariants({ variant: "secondary", size: "sm" })}>Settings</Link>
            </PanelBody>
          </Panel>
        </div>
      )}
    </Page>
  );
}

function PolicyTable({
  workspaceId,
  policies,
  canManage,
  onUpdated,
}: {
  workspaceId: string;
  policies: PolicyItem[];
  canManage: boolean;
  onUpdated: () => void;
}) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const cycleLevel = async (p: PolicyItem) => {
    const nextLevel = p.autonomy_level >= 4 ? 0 : p.autonomy_level + 1;
    setBusyId(p.id);
    setErrMsg(null);
    try {
      await workspacesApi.updatePolicy(workspaceId, p.id, {
        autonomy_level: nextLevel,
        requires_human_approval: p.locked_approval ? true : p.requires_human_approval,
      });
      onUpdated();
    } catch (err) {
      setErrMsg(isApiError(err) ? err.message : "Could not update policy.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="flex flex-col gap-3">
      {errMsg ? <Notice tone="danger" title="Policy update failed">{errMsg}</Notice> : null}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Policy</TableHead>
            <TableHead>Domain</TableHead>
            <TableHead>Autonomy</TableHead>
            <TableHead>Founder approval</TableHead>
            <TableHead className="text-right">Action</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {policies.map((p) => (
            <TableRow key={p.id}>
              <TableCell>
                <div className="font-medium text-foreground">{p.label}</div>
                <div className="text-caption text-muted-foreground">{p.description}</div>
              </TableCell>
              <TableCell><Badge>{p.domain}</Badge></TableCell>
              <TableCell className="text-small text-muted-foreground tabular">{AUTONOMY_LABEL[p.autonomy_level] ?? `Level ${p.autonomy_level}`}</TableCell>
              <TableCell>
                {p.locked_approval ? (
                  <span className="inline-flex items-center gap-1.5 text-caption font-medium text-foreground">
                    <Lock className="size-3.5 text-muted-foreground" aria-hidden="true" />
                    Locked required
                  </span>
                ) : (
                  <StatusPill
                    status={p.requires_human_approval ? "needs_you" : "ready"}
                    label={p.requires_human_approval ? "Required" : "Optional"}
                    variant="plain"
                  />
                )}
              </TableCell>
              <TableCell className="text-right">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!canManage || busyId === p.id}
                  title={!canManage ? "Requires policies:manage permission" : undefined}
                  onClick={() => void cycleLevel(p)}
                >
                  Cycle level
                </Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

const PLANNED_MODULES: Record<WorkspaceKind, Array<{ title: string; phase: string; summary: string }>> = {
  personal: [
    { title: "My Day & priorities", phase: "Active", summary: "Daily focus, reminders, and planning isolated to your personal tenant." },
    { title: "Personal projects & milestones", phase: "Active", summary: "Track private initiatives, milestones, tasks, and dependencies." },
    { title: "Research Lab & Learning Center", phase: "Active", summary: "Papers, technical reading, and private knowledge synthesis." },
    { title: "Personal email intelligence", phase: "Active (OAuth blocked)", summary: "Isolated personal inbox, triage, reply drafting, and follow-ups under /email." },
    { title: "Scoped personal intelligence", phase: "Active", summary: "Personal memory isolated from Eldrion company agents with explicit sharing." },
  ],
  company: [
    { title: "AI Executive Office (9 roles)", phase: "Active", summary: "AI CEO, COO, CTO, CMO, CFO, CPO, CRO, CSO, and CHRO with bounded coordination and autonomy gates." },
    { title: "Department management & OKRs", phase: "Active", summary: "9 Eldrion departments with executive owners, objectives, evidence, and history." },
    { title: "Growth & Revenue Engine", phase: "Active", summary: "Prospect intelligence, proposals, quotations, pipeline, and separated actual revenue ledger under /growth." },
    { title: "Product Engineering & Innovation", phase: "Active", summary: "Product lifecycle, PRDs/ADRs, issues, releases, and approval-gated deploys under /engineering." },
    { title: "Company email intelligence", phase: "Active (OAuth blocked)", summary: "Isolated Eldrion inbox, escalation to Growth, and founder-approved sending under /email." },
    { title: "External agents & live ops readiness", phase: "Active (creds blocked)", summary: "10-provider matrix, replay protection, revocation, and live readiness tracking under /agents." },
  ],
};

export function WorkspaceModeView({ kind }: { kind: WorkspaceKind }) {
  const { data: list, error: listErr, isLoading: listLoading, mutate: mutateList } = useWorkspaces();
  const ws = list?.find((w) => w.kind === kind) ?? null;
  const otherWs = list?.find((w) => w.kind !== kind) ?? null;
  const detail = useWorkspaceDetail(ws?.id ?? null);
  const policies = useWorkspacePolicies(ws?.id ?? null);
  const [activating, setActivating] = useState(false);
  const [activateErr, setActivateErr] = useState<string | null>(null);

  const isPersonal = kind === "personal";
  const title = isPersonal ? "Personal workspace" : "Eldrion HQ";
  const slug = isPersonal ? "Owner private" : "Company workspace";
  const description = isPersonal
    ? "Private workspace for personal projects, technical research, learning, and reminders. Isolated from company agents."
    : "Central operating environment for Eldrion strategy, departments, AI executives, engineering, finance, and operations.";

  const activate = async () => {
    if (!ws) return;
    setActivating(true);
    setActivateErr(null);
    try {
      await workspacesApi.activate(ws.id);
      await mutateList();
    } catch (err) {
      setActivateErr(isApiError(err) ? err.message : "Could not switch active workspace.");
    } finally {
      setActivating(false);
    }
  };

  return (
    <Page>
      <PageHeader
        slug={slug}
        title={title}
        description={description}
        actions={
          ws && !ws.is_active ? (
            <Button variant="primary" size="sm" disabled={activating} onClick={() => void activate()}>
              Set active workspace
            </Button>
          ) : ws?.is_active ? (
            <StatusPill status="connected" label="Active workspace" />
          ) : null
        }
      />
      {listErr && !list ? (
        <Notice tone="danger" title="Could not load workspace" action={<Button size="sm" variant="secondary" onClick={() => void mutateList()}>Retry</Button>}>
          {isApiError(listErr) ? listErr.message : "Verify the API and run pending database migrations."}
        </Notice>
      ) : listLoading || !list ? (
        <Skeleton className="h-48 w-full" />
      ) : !ws ? (
        <Notice tone="neutral" title="Workspace unavailable">
          You do not have access to this workspace.
        </Notice>
      ) : (
        <div className="flex flex-col gap-6">
          {activateErr ? (
            <Notice tone="danger" title="Workspace switch failed">
              {activateErr}
            </Notice>
          ) : null}
          {detail.data ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <StatTile label="Active projects" value={detail.data.counts.active_projects ?? 0} />
              <StatTile label="Open tasks" value={detail.data.counts.open_tasks ?? 0} />
              <StatTile label="Agents" value={detail.data.counts.agents} />
              <StatTile label="Threads" value={detail.data.counts.threads} />
              <StatTile label="Knowledge pages" value={detail.data.counts.kb_pages} />
              <StatTile label="Pending approvals" value={detail.data.counts.pending_approvals} />
            </div>
          ) : null}

          {!ws.is_active ? (
            <Notice
              tone="attention"
              title={`Activate ${title} before editing projects or tasks`}
              action={
                <Button size="sm" variant="primary" disabled={activating} onClick={() => void activate()}>
                  Switch to {title}
                </Button>
              }
            >
              Work, Desk, Agents, and Knowledge endpoints always scope to your active workspace so Personal and Eldrion HQ never mix.
            </Notice>
          ) : null}

          <Tabs defaultValue={isPersonal ? "my-day" : "executives"}>
            <TabsList>
              {isPersonal ? <TabsTab value="my-day">My Day</TabsTab> : null}
              {!isPersonal ? <TabsTab value="executives">Executive Office</TabsTab> : null}
              <TabsTab value="projects">{isPersonal ? "Projects & tasks" : "Products & projects"}</TabsTab>
              {isPersonal ? <TabsTab value="research">Research &amp; learning</TabsTab> : null}
              <TabsTab value="intelligence">Intelligence</TabsTab>
              <TabsTab value="policies">Governance</TabsTab>
              <TabsTab value="roadmap">Roadmap</TabsTab>
            </TabsList>

            {isPersonal ? (
              <TabsPanel value="my-day" className="pt-5">
                {ws.is_active ? (
                  <div className="flex flex-col gap-5">
                    <DailyItemsPanel kind="focus" title="My Day focus" description="Daily priorities scoped strictly to your Personal workspace." />
                    <DailyItemsPanel kind="reminder" title="Reminders" description="Private personal reminders and follow-ups." />
                  </div>
                ) : (
                  <Notice tone="neutral" title="Switch active workspace to manage My Day" />
                )}
              </TabsPanel>
            ) : null}

            {!isPersonal ? (
              <TabsPanel value="executives" className="pt-5">
                {ws.is_active ? (
                  <ExecutiveOfficePanel />
                ) : (
                  <Notice tone="neutral" title="Switch active workspace to manage the AI Executive Office" />
                )}
              </TabsPanel>
            ) : null}

            <TabsPanel value="projects" className="pt-5">
              {ws.is_active ? (
                <ProjectsTasksPanel
                  defaultKind={isPersonal ? "project" : "product"}
                  title={isPersonal ? "Personal projects" : "Eldrion products & projects"}
                  description={isPersonal ? "Private initiatives and tasks." : "Company products, initiatives, and tracked tasks."}
                />
              ) : (
                <Notice tone="neutral" title="Switch active workspace to view or edit projects and tasks" />
              )}
            </TabsPanel>

            {isPersonal ? (
              <TabsPanel value="research" className="pt-5">
                {ws.is_active ? (
                  <div className="flex flex-col gap-5">
                    <DailyItemsPanel kind="research" title="Research Lab" description="Papers, technical notes, and references." showUrl />
                    <DailyItemsPanel kind="learning" title="Learning Center" description="Study goals, books, and courses." showUrl />
                  </div>
                ) : (
                  <Notice tone="neutral" title="Switch active workspace to access Research & Learning" />
                )}
              </TabsPanel>
            ) : null}

            <TabsPanel value="intelligence" className="pt-5">
              {ws.is_active ? (
                <IntelligencePanel
                  otherWorkspaceId={otherWs?.id ?? null}
                  otherWorkspaceName={otherWs?.name ?? "other workspace"}
                />
              ) : (
                <Notice tone="neutral" title="Switch active workspace to access scoped intelligence" />
              )}
            </TabsPanel>

            <TabsPanel value="policies" className="pt-5">
              <Panel>
                <PanelHeader>
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="size-4 text-muted-foreground" aria-hidden="true" />
                    <PanelTitle>Autonomy &amp; approval policies</PanelTitle>
                  </div>
                  <Badge>{ws.role_name}</Badge>
                </PanelHeader>
                <PanelBody>
                  {policies.data ? (
                    <PolicyTable
                      workspaceId={ws.id}
                      policies={policies.data}
                      canManage={ws.permissions.includes("policies:manage")}
                      onUpdated={() => void policies.mutate()}
                    />
                  ) : policies.error ? (
                    <Notice tone="danger" title="Could not load policies">
                      {isApiError(policies.error) ? policies.error.message : "Unexpected error."}
                    </Notice>
                  ) : (
                    <SkeletonRows rows={4} />
                  )}
                </PanelBody>
              </Panel>
            </TabsPanel>

            <TabsPanel value="roadmap" className="pt-5">
              <Panel>
                <PanelHeader>
                  <PanelTitle>Platform capabilities</PanelTitle>
                  <Badge variant="strong">Phases 0–7 active</Badge>
                </PanelHeader>
                <PanelBody className="grid gap-3 md:grid-cols-2">
                  {PLANNED_MODULES[kind].map((mod) => (
                    <div key={mod.title} className="rounded-md border border-rule bg-surface-muted p-3.5">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="text-small font-semibold text-foreground">{mod.title}</h3>
                        <Badge>{mod.phase}</Badge>
                      </div>
                      <p className="mt-1 text-caption text-muted-foreground">{mod.summary}</p>
                    </div>
                  ))}
                </PanelBody>
              </Panel>
            </TabsPanel>
          </Tabs>
        </div>
      )}
    </Page>
  );
}
