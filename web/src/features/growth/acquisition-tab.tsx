"use client";

import { ClipboardCheck, RefreshCw, Target } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, isApiError } from "@/lib/api";

interface Dossier {
  rank_final: number;
  disposition: string;
  company_name: string;
  location: string;
  industry: string;
  product_summary: string;
  recommended_offer_key: string;
  verified_facts: string[];
  eldrion_hypotheses: string[];
  unknowns: string[];
  decision_maker_public: string;
  public_contact_channels: string[];
  recommended_next_action: string;
  rationale_summary: string;
}

interface AcquisitionPack {
  recommended_first_prospect: string;
  secondary_opportunities: string[];
  deferred_opportunities: string[];
  dossiers: Dossier[];
  delivery_readiness_playbook: Array<{ step: number; name: string; owner: string; output: string }>;
}

interface RevenueExecution {
  actual_vs_target: {
    target_collected_inr: number;
    actual_collected_inr_est: number;
    remaining_gap_inr: number;
    progress_pct: number;
    forecast_usd: number;
  };
  funnel_actual_only: Record<string, number>;
  daily_acquisition_plan: Record<string, string | string[]>;
  blocked_actions: string[];
  simulated_excluded_usd: number;
}

function dispBadge(d: string): "strong" | "attention" | "neutral" {
  if (d === "pursue_primary") return "strong";
  if (d === "pursue_secondary") return "attention";
  return "neutral";
}

function dispLabel(d: string): string {
  if (d === "pursue_primary") return "Primary #1";
  if (d === "pursue_secondary") return "Secondary";
  if (d === "defer_partner") return "Defer (Partner)";
  return "Defer (Backlog)";
}

export function AcquisitionTab() {
  const pack = useSWR("/growth/acquisition-dossiers", () =>
    api.get<AcquisitionPack>("/growth/acquisition-dossiers"),
  );
  const exec = useSWR("/growth/revenue-execution", () =>
    api.get<RevenueExecution>("/growth/revenue-execution"),
  );
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const seedPack = async () => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.post<{
        dossiers_updated: number;
        proposals_created: number;
        proposals_existing: number;
      }>("/growth/acquisition-dossiers/seed");
      setMsg(
        `Seeded ${res.dossiers_updated} revalidated dossiers & ${res.proposals_created} new draft proposals ` +
          `(${res.proposals_existing} already present). Zero outreach sent; ₹0 revenue recorded.`,
      );
      await exec.mutate();
    } catch (e) {
      setErr(isApiError(e) ? e.message : "Could not seed acquisition pack.");
    } finally {
      setBusy(false);
    }
  };

  if (pack.error || exec.error) {
    return (
      <Notice tone="attention" title="Switch to Eldrion HQ">
        Acquisition dossiers are restricted to company workspaces.
      </Notice>
    );
  }
  if (!pack.data || !exec.data) return <SkeletonRows rows={4} />;

  const avt = exec.data.actual_vs_target;
  const f = exec.data.funnel_actual_only;

  return (
    <div className="flex flex-col gap-4">
      {err ? <Notice tone="danger" title="Acquisition error">{err}</Notice> : null}
      {msg ? <Notice tone="attention" title="Updated">{msg}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Target className="size-4 text-muted-foreground" aria-hidden="true" />
              <div>
                <PanelTitle>Path to ₹1,00,000 Actual Collected Revenue</PanelTitle>
                <PanelDescription>
                  Actual vs Forecast vs Target vs Blocked. Simulated records (${exec.data.simulated_excluded_usd.toLocaleString()}) strictly excluded.
                </PanelDescription>
              </div>
            </div>
            <Button size="sm" variant="primary" disabled={busy} onClick={() => void seedPack()}>
              <RefreshCw size={12} aria-hidden="true" />
              Load Top-5 dossiers &amp; 3 drafts
            </Button>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-3">
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-6 text-caption">
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="text-muted-foreground">Target</p>
              <p className="mt-0.5 font-semibold text-foreground tabular">₹{avt.target_collected_inr.toLocaleString("en-IN")}</p>
            </div>
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="text-muted-foreground">Actual collected</p>
              <p className="mt-0.5 font-semibold text-foreground tabular">₹{avt.actual_collected_inr_est.toLocaleString("en-IN")}</p>
            </div>
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="text-muted-foreground">Remaining gap</p>
              <p className="mt-0.5 font-semibold text-foreground tabular">₹{avt.remaining_gap_inr.toLocaleString("en-IN")}</p>
            </div>
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="text-muted-foreground">Forecast (unbooked)</p>
              <p className="mt-0.5 font-semibold text-foreground tabular">${avt.forecast_usd.toLocaleString()}</p>
            </div>
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="text-muted-foreground">Prospects / Contacted</p>
              <p className="mt-0.5 font-semibold text-foreground tabular">{f.research_prospects} / {f.contacted_prospects}</p>
            </div>
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="text-muted-foreground">Won / Pending apr.</p>
              <p className="mt-0.5 font-semibold text-foreground tabular">{f.won_deals} / {f.pending_founder_approvals}</p>
            </div>
          </div>

          {exec.data.blocked_actions.length > 0 ? (
            <Notice tone="attention" title="Blocked external actions">
              {exec.data.blocked_actions.join(" ")}
            </Notice>
          ) : null}
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Top-5 Revalidated Acquisition Dossiers</PanelTitle>
            <PanelDescription>
              Primary: {pack.data.recommended_first_prospect} · Secondary: {pack.data.secondary_opportunities.join(", ")} · Deferred: {pack.data.deferred_opportunities.join(", ")}
            </PanelDescription>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-3">
          {pack.data.dossiers.map((d) => (
            <div key={d.company_name} className="rounded-md border border-rule bg-surface-muted p-3.5 text-caption">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold text-foreground">
                  #{d.rank_final} {d.company_name} <span className="font-normal text-muted-foreground">· {d.location}</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge variant={dispBadge(d.disposition)}>{dispLabel(d.disposition)}</Badge>
                  <Badge variant="neutral">{d.recommended_offer_key}</Badge>
                </div>
              </div>
              <p className="mt-1.5 text-foreground">{d.rationale_summary}</p>
              <div className="mt-2 grid gap-2 md:grid-cols-3">
                <div>
                  <p className="font-medium text-foreground">Verified facts</p>
                  <ul className="mt-0.5 list-disc pl-4 text-muted-foreground">
                    {d.verified_facts.slice(0, 3).map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-foreground">Eldrion hypothesis</p>
                  <p className="mt-0.5 text-muted-foreground">{d.eldrion_hypotheses[0]}</p>
                </div>
                <div>
                  <p className="font-medium text-foreground">Unknowns / Discovery</p>
                  <ul className="mt-0.5 list-disc pl-4 text-muted-foreground">
                    {d.unknowns.slice(0, 3).map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </div>
              </div>
              <p className="mt-2 text-muted-foreground">
                <span className="font-medium text-foreground">Next action:</span> {d.recommended_next_action}
              </p>
            </div>
          ))}
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <ClipboardCheck className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>First-Customer Delivery Readiness Pack (14 Steps)</PanelTitle>
              <PanelDescription>Reusable small-team execution playbook from signed deposit through retention.</PanelDescription>
            </div>
          </div>
        </PanelHeader>
        <PanelBody>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>#</TableHead>
                <TableHead>Step</TableHead>
                <TableHead>Owner</TableHead>
                <TableHead>Required output</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pack.data.delivery_readiness_playbook.map((s) => (
                <TableRow key={s.step}>
                  <TableCell className="tabular">{s.step}</TableCell>
                  <TableCell className="font-medium text-foreground">{s.name}</TableCell>
                  <TableCell className="text-caption text-muted-foreground">{s.owner}</TableCell>
                  <TableCell className="text-caption text-muted-foreground">{s.output}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </PanelBody>
      </Panel>
    </div>
  );
}
