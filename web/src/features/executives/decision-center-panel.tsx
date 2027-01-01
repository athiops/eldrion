"use client";

import { Lock, Plug, Plus, Scale } from "lucide-react";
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
import { connectorsApi } from "@/features/connectors/api";
import { isApiError } from "@/lib/api";

import { executivesApi } from "./api";
import { useDecisionCenter, useDepartments, useExecutives } from "./hooks";

export function DecisionCenterPanel() {
  const dc = useDecisionCenter(true);
  const execs = useExecutives(true);
  const depts = useDepartments(true);

  const [decisionTitle, setDecisionTitle] = useState("");
  const [decisionCat, setDecisionCat] = useState("strategy");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const ceo = execs.data?.find((e) => e.role_key === "ceo");

  const addDecision = async (e: FormEvent) => {
    e.preventDefault();
    if (!decisionTitle.trim() || !ceo) return;
    setBusyId("propose");
    setErr(null);
    try {
      await executivesApi.proposeDecision({
        requesting_executive_id: ceo.id,
        category: decisionCat,
        title: decisionTitle.trim(),
      });
      setDecisionTitle("");
      await Promise.all([dc.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not propose decision.");
    } finally {
      setBusyId(null);
    }
  };

  const actExecutiveDecision = async (id: string, decision: "approved" | "rejected" | "revision_requested") => {
    setBusyId(id);
    setErr(null);
    try {
      await executivesApi.decide(id, decision, `Founder decision: ${decision}`);
      await Promise.all([dc.mutate(), depts.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not record decision.");
    } finally {
      setBusyId(null);
    }
  };

  const actConnectorApproval = async (id: string, approve: boolean) => {
    setBusyId(id);
    setErr(null);
    try {
      if (approve) {
        await connectorsApi.approve(id);
      } else {
        await connectorsApi.reject(id);
      }
      await dc.mutate();
    } catch (error) {
      setErr(
        isApiError(error)
          ? error.message
          : "Could not process connector approval (it may have expired or already been decided).",
      );
      await dc.mutate();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="Decision Center error">{err}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <Scale className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Executive Decisions</PanelTitle>
              <PanelDescription>
                Approve, reject, or request revision on executive proposals. Sensitive domains are permanently locked.
              </PanelDescription>
            </div>
          </div>
          <Badge variant={dc.data?.pending_decisions_count ? "attention" : "neutral"}>
            {dc.data?.pending_decisions_count ?? 0} pending
          </Badge>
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
            <Button type="submit" variant="secondary" size="sm" disabled={busyId !== null || !decisionTitle.trim() || !ceo}>
              <Plus size={14} aria-hidden="true" />
              Propose
            </Button>
          </form>

          {dc.isLoading ? (
            <SkeletonRows rows={3} />
          ) : !dc.data?.decisions.length ? (
            <EmptyState title="No executive decisions yet" description="Proposals requiring founder authority appear here." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Proposal</TableHead>
                  <TableHead>Type / category</TableHead>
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
                          <Button size="sm" variant="primary" disabled={busyId === d.id} onClick={() => void actExecutiveDecision(d.id, "approved")}>Approve</Button>
                          <Button size="sm" variant="secondary" disabled={busyId === d.id} onClick={() => void actExecutiveDecision(d.id, "revision_requested")}>Revise</Button>
                          <Button size="sm" variant="ghost" disabled={busyId === d.id} onClick={() => void actExecutiveDecision(d.id, "rejected")}>Reject</Button>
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
          <div className="flex items-center gap-2">
            <Plug className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Connector Approvals (Demarly Approval Engine)</PanelTitle>
              <PanelDescription>
                Live tool-write and connector-access gates reused directly from Demarly&apos;s approval queue.
              </PanelDescription>
            </div>
          </div>
          <Badge variant={dc.data?.pending_connector_approvals_count ? "attention" : "neutral"}>
            {dc.data?.pending_connector_approvals_count ?? 0} pending
          </Badge>
        </PanelHeader>
        <PanelBody>
          {dc.isLoading ? (
            <SkeletonRows rows={2} />
          ) : !dc.data?.connector_approvals.length ? (
            <EmptyState
              title="No connector approvals"
              description="Pending and historical connector write or access requests from agents appear here."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Request</TableHead>
                  <TableHead>Connector / scope</TableHead>
                  <TableHead>Requester</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {dc.data.connector_approvals.map((a) => (
                  <TableRow key={a.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{a.title}</div>
                      <div className="text-caption text-muted-foreground">
                        {a.workspace_name} · {a.kind}
                        {a.error ? ` · Error: ${a.error}` : ""}
                      </div>
                    </TableCell>
                    <TableCell className="text-caption">
                      <div><Badge variant="neutral">{a.toolkit ?? "connector"}</Badge></div>
                      <div className="mt-0.5 text-muted-foreground">{a.requested_scope}</div>
                    </TableCell>
                    <TableCell className="text-caption text-muted-foreground">
                      {a.agent_name ?? a.link_label ?? "Agent"}
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center gap-1.5">
                        <StatusPill status={a.is_expired ? "expired" : a.status} variant="plain" />
                      </div>
                    </TableCell>
                    <TableCell className="flex justify-end gap-1">
                      {a.status === "pending" && !a.is_expired ? (
                        <>
                          <Button size="sm" variant="primary" disabled={busyId === a.id} onClick={() => void actConnectorApproval(a.id, true)}>
                            Approve
                          </Button>
                          <Button size="sm" variant="ghost" disabled={busyId === a.id} onClick={() => void actConnectorApproval(a.id, false)}>
                            Reject
                          </Button>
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
    </div>
  );
}
