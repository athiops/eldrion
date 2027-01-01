"use client";

import { FileText, Send, ShieldAlert } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, isApiError } from "@/lib/api";

interface DailyBriefing {
  generated_at: string;
  metrics: {
    prospects: number;
    qualified_opportunities: number;
    conversations: number;
    meetings: number;
    proposals: number;
    quotations: number;
    won_contracts: number;
    lost_contracts: number;
    booked_usd: number;
    invoiced_usd: number;
    collected_usd: number;
    receivables_usd: number;
    gross_margin_pct: number;
    reply_rate_pct: number;
    win_rate_pct: number;
    lost_reasons: Record<string, number>;
    email_oauth_status: { gmail: string; outlook: string };
  };
  questions: {
    q1_approach_today: string[];
    q2_strongest_evidence: Array<{ name: string; score: number | null; contact: string }>;
    q3_best_commercial_potential: string[];
    q4_overdue_follow_ups: Array<{ id: string; subject: string; follow_up_due_date: string }>;
    q5_replied_prospects: Array<{ id: string; company_name: string; summary: string }>;
    q6_proposals_needing_review: Array<{
      id: string;
      title: string;
      version_number: number;
      currency: string;
      net_amount: string;
      gross_margin_pct: string;
      company_name: string;
    }>;
    q7_stalled_opportunities: Array<{ id: string; title: string; stage: string; stalled_reason: string }>;
    q8_margin_or_delivery_risks: {
      below_target_offers: Array<{ name: string; gross_margin_pct: number }>;
      below_target_quotations: Array<{ public_id: string; gross_margin_pct: string }>;
    };
    q9_payments_needing_attention: {
      receivables_usd: number;
      overdue_invoices: number;
      collected_usd: number;
    };
    q10_top_three_founder_actions: Array<{ priority: string; action: string }>;
  };
  assumptions_and_missing_info: string[];
}

interface ProposalRow {
  id: string;
  public_id: string;
  company_name: string;
  title: string;
  version_number: number;
  currency: string;
  net_amount: string;
  gross_margin_pct: string;
  status: string;
  decision_status: string | null;
  is_simulated: boolean;
}

interface QuotationRow {
  id: string;
  public_id: string;
  company_name: string;
  version_number: number;
  currency: string;
  net_amount: string;
  discount_pct: string;
  gross_margin_pct: string;
  below_target_margin: boolean;
  status: string;
  invalidation_reason: string;
}

function Tile({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
      <p className="text-caption text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-base font-semibold text-foreground tabular">{value}</p>
    </div>
  );
}

export function SalesExecutionTab() {
  const briefing = useSWR("/growth/daily-briefing", () => api.get<DailyBriefing>("/growth/daily-briefing"));
  const proposals = useSWR("/growth/proposals", () => api.get<ProposalRow[]>("/growth/proposals"));
  const quotes = useSWR("/growth/quotations", () => api.get<QuotationRow[]>("/growth/quotations"));
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const submitProposal = async (id: string) => {
    setErr(null);
    setMsg(null);
    try {
      await api.post(`/growth/proposals/${encodeURIComponent(id)}/submit-approval`);
      setMsg("Proposal submitted to Founder Decision Center.");
      await Promise.all([proposals.mutate(), briefing.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not submit proposal.");
    }
  };

  const submitQuote = async (id: string) => {
    setErr(null);
    setMsg(null);
    try {
      await api.post(`/growth/quotations/${encodeURIComponent(id)}/submit-approval`);
      setMsg("Quotation submitted for founder pricing approval.");
      await quotes.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not submit quotation.");
    }
  };

  const m = briefing.data?.metrics;
  const q = briefing.data?.questions;

  return (
    <div className="flex flex-col gap-4">
      {err ? <Notice tone="danger" title="Sales execution error">{err}</Notice> : null}
      {msg ? <Notice tone="success" title="Updated">{msg}</Notice> : null}

      {briefing.error ? (
        <Notice tone="attention" title="Switch to Eldrion HQ">
          {isApiError(briefing.error) ? briefing.error.message : "Restricted to company workspaces."}
        </Notice>
      ) : !m || !q ? (
        <SkeletonRows rows={4} />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-6">
            <Tile label="Prospects" value={m.prospects} />
            <Tile label="Qualified" value={m.qualified_opportunities} />
            <Tile label="Replies" value={m.conversations} />
            <Tile label="Meetings" value={m.meetings} />
            <Tile label="Proposals" value={m.proposals} />
            <Tile label="Quotations" value={m.quotations} />
            <Tile label="Won" value={m.won_contracts} />
            <Tile label="Lost" value={m.lost_contracts} />
            <Tile label="Booked (USD)" value={`$${m.booked_usd.toLocaleString()}`} />
            <Tile label="Invoiced (USD)" value={`$${m.invoiced_usd.toLocaleString()}`} />
            <Tile label="Collected (USD)" value={`$${m.collected_usd.toLocaleString()}`} />
            <Tile label="Reply / Win %" value={`${m.reply_rate_pct}% / ${m.win_rate_pct}%`} />
          </div>

          <Panel>
            <PanelHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <PanelTitle>CEO / CRO Daily Revenue Briefing (10 Decision Questions)</PanelTitle>
                  <PanelDescription>
                    Actual records only (simulated excluded). Gmail OAuth: {m.email_oauth_status.gmail} · Outlook: {m.email_oauth_status.outlook}
                  </PanelDescription>
                </div>
                <Badge variant="neutral">Target: ₹1,00,000 collected</Badge>
              </div>
            </PanelHeader>
            <PanelBody className="grid gap-3 md:grid-cols-2 text-caption">
              <div className="rounded-md border border-rule bg-surface-muted p-3">
                <p className="font-medium text-foreground">1. Approach today</p>
                <p className="mt-1 text-muted-foreground">{q.q1_approach_today.join(", ") || "None queued yet."}</p>
                <p className="mt-2 font-medium text-foreground">2. Strongest evidence</p>
                <p className="mt-1 text-muted-foreground">
                  {q.q2_strongest_evidence.map((x) => `${x.name} (${x.score ?? 0})`).join(", ") || "None yet."}
                </p>
                <p className="mt-2 font-medium text-foreground">3. Best commercial potential</p>
                <p className="mt-1 text-muted-foreground">{q.q3_best_commercial_potential.join(", ") || "None yet."}</p>
                <p className="mt-2 font-medium text-foreground">4. Overdue follow-ups</p>
                <p className="mt-1 text-muted-foreground">{q.q4_overdue_follow_ups.length} overdue</p>
                <p className="mt-2 font-medium text-foreground">5. Replies received</p>
                <p className="mt-1 text-muted-foreground">{q.q5_replied_prospects.length} reply thread(s)</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted p-3">
                <p className="font-medium text-foreground">6. Proposals needing review</p>
                <p className="mt-1 text-muted-foreground">{q.q6_proposals_needing_review.length} pending</p>
                <p className="mt-2 font-medium text-foreground">7. Stalled opportunities</p>
                <p className="mt-1 text-muted-foreground">{q.q7_stalled_opportunities.length} stalled (&gt;14d)</p>
                <p className="mt-2 font-medium text-foreground">8. Margin / delivery risks</p>
                <p className="mt-1 text-muted-foreground">
                  {q.q8_margin_or_delivery_risks.below_target_offers.length} offer(s),{" "}
                  {q.q8_margin_or_delivery_risks.below_target_quotations.length} quote(s) below floor
                </p>
                <p className="mt-2 font-medium text-foreground">9. Payments &amp; receivables</p>
                <p className="mt-1 text-muted-foreground">
                  ${q.q9_payments_needing_attention.receivables_usd.toLocaleString()} receivable ·{" "}
                  {q.q9_payments_needing_attention.overdue_invoices} overdue
                </p>
                <p className="mt-2 font-medium text-foreground">10. Top 3 founder actions today</p>
                <ul className="mt-1 list-disc pl-4 text-muted-foreground">
                  {q.q10_top_three_founder_actions.map((a, i) => (
                    <li key={i}>{a.action}</li>
                  ))}
                </ul>
              </div>
            </PanelBody>
          </Panel>
        </>
      )}

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <FileText className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Versioned Proposals</PanelTitle>
              <PanelDescription>Proposals never count as revenue; founder approval required before external delivery.</PanelDescription>
            </div>
          </div>
        </PanelHeader>
        <PanelBody>
          {!proposals.data?.length ? (
            <EmptyState title="No proposals drafted yet" description="Create versioned proposals via POST /api/growth/proposals." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Proposal</TableHead>
                  <TableHead>Version</TableHead>
                  <TableHead>Net amount</TableHead>
                  <TableHead>Margin</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {proposals.data.map((p) => (
                  <TableRow key={p.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{p.title}</div>
                      <div className="text-caption text-muted-foreground">{p.company_name} · {p.public_id}</div>
                    </TableCell>
                    <TableCell className="tabular">v{p.version_number}</TableCell>
                    <TableCell className="tabular">{p.currency} {Number(p.net_amount).toLocaleString()}</TableCell>
                    <TableCell className="tabular">{p.gross_margin_pct}%</TableCell>
                    <TableCell><StatusPill status={p.status} variant="plain" /></TableCell>
                    <TableCell>
                      {p.status === "draft" ? (
                        <Button size="sm" variant="primary" onClick={() => void submitProposal(p.id)}>
                          <Send size={12} aria-hidden="true" />
                          Submit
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
          <div className="flex items-center gap-2">
            <ShieldAlert className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Quotations &amp; Pricing Approvals</PanelTitle>
              <PanelDescription>Editing prices, discounts, or costs automatically invalidates prior approvals.</PanelDescription>
            </div>
          </div>
        </PanelHeader>
        <PanelBody>
          {!quotes.data?.length ? (
            <EmptyState title="No quotations created yet" description="Create versioned quotations via POST /api/growth/quotations." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Quote</TableHead>
                  <TableHead>Net amount</TableHead>
                  <TableHead>Discount</TableHead>
                  <TableHead>Margin</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {quotes.data.map((qt) => (
                  <TableRow key={qt.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{qt.company_name}</div>
                      <div className="text-caption text-muted-foreground">{qt.public_id} · v{qt.version_number}</div>
                    </TableCell>
                    <TableCell className="tabular">{qt.currency} {Number(qt.net_amount).toLocaleString()}</TableCell>
                    <TableCell className="tabular">{qt.discount_pct}%</TableCell>
                    <TableCell>
                      <Badge variant={qt.below_target_margin ? "attention" : "strong"}>{qt.gross_margin_pct}%</Badge>
                    </TableCell>
                    <TableCell><StatusPill status={qt.status} variant="plain" /></TableCell>
                    <TableCell>
                      {qt.status === "draft" ? (
                        <Button size="sm" variant="secondary" onClick={() => void submitQuote(qt.id)}>
                          Submit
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
    </div>
  );
}
