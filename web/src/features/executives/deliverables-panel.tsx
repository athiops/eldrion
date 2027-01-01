"use client";

import { FileText, Plus } from "lucide-react";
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
import { useDeliverables, useExecutiveReports, useExecutives } from "./hooks";

export function DeliverablesPanel() {
  const delivs = useDeliverables(true);
  const reports = useExecutiveReports(true);
  const execs = useExecutives(true);

  const [title, setTitle] = useState("");
  const [kind, setKind] = useState("strategy_doc");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const ceo = execs.data?.find((e) => e.role_key === "ceo");

  const addDeliverable = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.createDeliverable({
        kind,
        title: title.trim(),
        author_executive_id: ceo?.id,
      });
      setTitle("");
      await delivs.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create deliverable.");
    } finally {
      setBusy(false);
    }
  };

  const buildBrief = async () => {
    if (!ceo) return;
    setBusy(true);
    setErr(null);
    try {
      await executivesApi.generateReport(ceo.id, "company priorities risks blockers");
      await reports.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not generate report.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="Deliverables error">{err}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <FileText className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Deliverables</PanelTitle>
              <PanelDescription>
                Persisted research reports, strategy documents, technical specs, PRDs, marketing plans, and analyses.
              </PanelDescription>
            </div>
          </div>
          <Badge>{delivs.data?.length ?? 0}</Badge>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void addDeliverable(e)} className="flex flex-wrap gap-2">
            <Input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="New deliverable title..."
              className="min-w-[14rem] flex-1"
              aria-label="Deliverable title"
            />
            <select
              aria-label="Deliverable kind"
              value={kind}
              onChange={(e) => setKind(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
            >
              <option value="strategy_doc">Strategy doc</option>
              <option value="research_report">Research report</option>
              <option value="tech_spec">Tech spec</option>
              <option value="product_requirements">Product requirements</option>
              <option value="marketing_plan">Marketing plan</option>
              <option value="financial_analysis">Financial analysis</option>
              <option value="project_plan">Project plan</option>
              <option value="executive_report">Executive report</option>
            </select>
            <Button type="submit" size="sm" variant="primary" disabled={busy || !title.trim()}>
              <Plus size={14} aria-hidden="true" />
              Create
            </Button>
          </form>

          {delivs.isLoading ? (
            <SkeletonRows rows={3} />
          ) : !delivs.data?.length ? (
            <EmptyState title="No deliverables yet" description="Execute a coordination run or create a deliverable above." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Author</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {delivs.data.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="font-medium text-foreground">{d.title}</TableCell>
                    <TableCell><Badge variant="neutral">{d.kind}</Badge></TableCell>
                    <TableCell className="text-caption text-muted-foreground">{d.author_name ?? "Founder"}</TableCell>
                    <TableCell><StatusPill status={d.status} variant="plain" /></TableCell>
                    <TableCell className="text-right">
                      {d.status === "draft" ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            await executivesApi.updateDeliverable(d.id, { status: "approved" });
                            await delivs.mutate();
                          }}
                        >
                          Approve
                        </Button>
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
            <PanelTitle>Executive Briefings</PanelTitle>
            <PanelDescription>Company-scoped reports grounded strictly in verified company intelligence.</PanelDescription>
          </div>
          <Button size="sm" variant="secondary" disabled={busy || !ceo} onClick={() => void buildBrief()}>
            Generate CEO Brief
          </Button>
        </PanelHeader>
        <PanelBody>
          {!reports.data?.length ? (
            <EmptyState title="No briefings yet" description="Generate a CEO brief above or wait for the daily summary job." />
          ) : (
            <ul className="space-y-2">
              {reports.data.map((rep) => (
                <li key={rep.id} className="rounded-md border border-rule bg-surface-muted px-3.5 py-2.5 text-caption">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-foreground">{rep.title}</span>
                    <Badge variant="neutral">{rep.period}</Badge>
                  </div>
                  <p className="mt-1 text-muted-foreground">{rep.summary}</p>
                </li>
              ))}
            </ul>
          )}
        </PanelBody>
      </Panel>
    </div>
  );
}
