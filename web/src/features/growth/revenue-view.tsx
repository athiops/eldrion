"use client";

import { CheckCircle2, Plus, Send, ShieldAlert, TrendingUp } from "lucide-react";
import { useState, type FormEvent } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { Page } from "@/components/ui/page";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonRows } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsPanel, TabsTab } from "@/components/ui/tabs";
import { api, isApiError } from "@/lib/api";

import { AcquisitionTab } from "./acquisition-tab";
import { GrowthOperationsTab } from "./operations-tab";
import { ProspectIntelligenceTab } from "./prospect-intelligence-tab";
import { SalesExecutionTab } from "./sales-execution-tab";

interface FounderBrief {
  actual_revenue: {
    booked_usd: number;
    invoiced_usd: number;
    collected_usd: number;
    receivables_usd: number;
    overdue_invoices: number;
    gross_margin_usd: number;
    gross_margin_pct: number;
    simulated_excluded_usd: number;
  };
  below_target_offers_count: number;
  renewals_due_30d: number;
  ranked_actions: Array<{ priority: number; kind: string; title: string; impact_usd?: number | null }>;
}

interface OfferRow {
  id: string;
  package_key?: string;
  service_category?: string;
  name: string;
  billing_model: string;
  price_usd: string;
  price_inr?: string | null;
  estimated_cost_usd: string;
  infra_cost_usd?: number;
  third_party_cost_usd?: number;
  total_cost_usd?: number;
  target_margin_pct: string;
  delivery_hours_est: string;
  timeline_weeks?: number;
  gross_margin_usd: number;
  gross_margin_pct: number;
  gross_margin_inr?: number | null;
  gross_margin_inr_pct?: number | null;
  effective_hourly_rate_usd: number | null;
  below_target_margin: boolean;
  pricing_status?: string;
  pricing_approval_status?: string;
  evidence_basis: string;
}

interface PipelineRow {
  id: string;
  title: string;
  stage: string;
  company_name: string | null;
  total_score: number;
  estimated_value_usd: string | null;
  evidence_summary: string;
  source_url: string;
  is_simulated: boolean;
  recommended_next_action: string;
}

interface OutreachRow {
  id: string;
  channel: string;
  subject: string;
  status: string;
  decision_status: string | null;
  contact_name: string | null;
  is_simulated: boolean;
}

interface RetentionRow {
  id: string;
  company_name: string;
  offer_name: string | null;
  contract_value_usd: string;
  renewal_date: string | null;
  health_status: string;
  is_overdue: boolean;
  is_simulated: boolean;
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-rule bg-surface-muted px-3.5 py-2.5">
      <p className="text-caption text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-lg font-semibold text-foreground tabular">{value}</p>
    </div>
  );
}

export function GrowthRevenueView() {
  const brief = useSWR("/growth/founder-brief", () => api.get<FounderBrief>("/growth/founder-brief"));
  const offers = useSWR("/growth/offers", () => api.get<OfferRow[]>("/growth/offers"));
  const pipeline = useSWR("/growth/pipeline", () => api.get<PipelineRow[]>("/growth/pipeline"));
  const outreach = useSWR("/growth/outreach", () => api.get<OutreachRow[]>("/growth/outreach"));
  const retention = useSWR("/growth/retention", () => api.get<RetentionRow[]>("/growth/retention"));

  const [offerName, setOfferName] = useState("");
  const [offerPrice, setOfferPrice] = useState("5000");
  const [offerCost, setOfferCost] = useState("1500");
  const [offerHours, setOfferHours] = useState("20");
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const addOffer = async (e: FormEvent) => {
    e.preventDefault();
    if (!offerName.trim()) return;
    setErr(null);
    setMsg(null);
    try {
      await api.post("/growth/offers", {
        name: offerName.trim(),
        price_usd: Number(offerPrice) || 0,
        estimated_cost_usd: Number(offerCost) || 0,
        delivery_hours_est: Number(offerHours) || 0,
      });
      setOfferName("");
      setMsg("Service offer saved.");
      await Promise.all([offers.mutate(), brief.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not save offer.");
    }
  };

  const submitOutreach = async (id: string) => {
    setErr(null);
    try {
      await api.post(`/growth/outreach/${encodeURIComponent(id)}/submit-approval`);
      setMsg("Submitted to Founder Decision Center for approval.");
      await Promise.all([outreach.mutate(), brief.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not submit outreach.");
    }
  };

  const seedPhase7Packages = async () => {
    setErr(null);
    setMsg(null);
    try {
      await api.post("/growth/offers/seed-phase7");
      setMsg("Three Phase 7 benchmark-backed service packages ready.");
      await Promise.all([offers.mutate(), brief.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not seed service packages.");
    }
  };

  const requestOfferApproval = async (id: string) => {
    setErr(null);
    setMsg(null);
    try {
      await api.post(`/growth/offers/${encodeURIComponent(id)}/request-pricing-approval`);
      setMsg("Offer pricing submitted to Founder Decision Center (finance lock).");
      await offers.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not request pricing approval.");
    }
  };

  const rev = brief.data?.actual_revenue;

  return (
    <Page>
      <PageHeader
        slug="Revenue engine"
        title="Growth & Revenue"
        description="Evidence-backed offers, profitability tracking, verified prospects, founder-gated outreach, and separated actual vs simulated revenue."
      />
      {err ? <Notice tone="danger" title="Growth error">{err}</Notice> : null}
      {msg ? <Notice tone="success" title="Updated">{msg}</Notice> : null}

      <Tabs defaultValue="brief" className="mt-4 flex flex-col gap-4">
        <div className="relative">
          <TabsList aria-label="Growth sections" className="snap-x snap-mandatory gap-4 pr-8 sm:pr-0">
            <TabsTab value="brief" className="snap-start">Revenue Brief</TabsTab>
            <TabsTab value="offers" className="snap-start">Offers</TabsTab>
            <TabsTab value="intel" className="snap-start">Prospect Intelligence</TabsTab>
            <TabsTab value="acquisition" className="snap-start">Acquisition</TabsTab>
            <TabsTab value="sales" className="snap-start">Sales</TabsTab>
            <TabsTab value="pipeline" className="snap-start">Pipeline</TabsTab>
            <TabsTab value="outreach" className="snap-start">Outreach</TabsTab>
            <TabsTab value="retention" className="snap-start">Retention</TabsTab>
            <TabsTab value="operations" className="snap-start">Ledger &amp; Ops</TabsTab>
          </TabsList>
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 right-0 w-8 bg-gradient-to-l from-background to-transparent sm:hidden"
          />
        </div>

        <TabsPanel value="brief" className="flex flex-col gap-4">
          {brief.error ? (
            <Notice tone="attention" title="Switch to Eldrion HQ to access Growth & Revenue">
              {isApiError(brief.error) ? brief.error.message : "Growth is restricted to company workspaces."}
            </Notice>
          ) : !rev ? (
            <SkeletonRows rows={3} />
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <Metric label="Booked (actual)" value={`$${rev.booked_usd.toLocaleString()}`} />
                <Metric label="Invoiced (actual)" value={`$${rev.invoiced_usd.toLocaleString()}`} />
                <Metric label="Collected (actual)" value={`$${rev.collected_usd.toLocaleString()}`} />
                <Metric label="Receivables" value={`$${rev.receivables_usd.toLocaleString()}`} />
                <Metric label="Gross margin" value={`${rev.gross_margin_pct}%`} />
                <Metric label="Simulated excl." value={`$${rev.simulated_excluded_usd.toLocaleString()}`} />
              </div>

              <Panel>
                <PanelHeader>
                  <div className="flex items-center gap-2">
                    <TrendingUp className="size-4 text-muted-foreground" aria-hidden="true" />
                    <div>
                      <PanelTitle>Ranked Founder Revenue Actions</PanelTitle>
                      <PanelDescription>Highest-value actual actions to close, collect, or protect revenue.</PanelDescription>
                    </div>
                  </div>
                </PanelHeader>
                <PanelBody>
                  {brief.data?.ranked_actions.length === 0 ? (
                    <EmptyState title="No revenue actions queued" description="Add verified prospects, offers, or invoices to populate actions." />
                  ) : (
                    <ul className="divide-y divide-rule rounded-md border border-rule">
                      {(brief.data?.ranked_actions ?? []).map((act, idx) => (
                        <li key={`${act.kind}-${idx}`} className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-caption">
                          <div className="flex items-center gap-2">
                            <Badge variant={act.priority <= 2 ? "strong" : "neutral"}>P{act.priority}</Badge>
                            <span className="font-medium text-foreground">{act.title}</span>
                          </div>
                          {act.impact_usd ? <span className="text-muted-foreground tabular">${act.impact_usd.toLocaleString()}</span> : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </PanelBody>
              </Panel>
            </>
          )}
        </TabsPanel>

        <TabsPanel value="offers" className="flex flex-col gap-4">
          <Panel>
            <PanelHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <PanelTitle>Service Offers &amp; Unit Economics</PanelTitle>
                  <PanelDescription>USD &amp; INR prices, multi-line costs (labor + infra + third-party), gross margin, and approval status.</PanelDescription>
                </div>
                <Button type="button" size="sm" variant="secondary" onClick={() => void seedPhase7Packages()}>
                  Seed Phase 7 packages
                </Button>
              </div>
            </PanelHeader>
            <PanelBody className="flex flex-col gap-4">
              <form onSubmit={(e) => void addOffer(e)} className="flex flex-wrap gap-2">
                <Input value={offerName} onChange={(e) => setOfferName(e.target.value)} placeholder="Offer name..." className="min-w-[12rem] flex-1" aria-label="Offer name" />
                <Input type="number" value={offerPrice} onChange={(e) => setOfferPrice(e.target.value)} className="w-28" aria-label="Price USD" placeholder="Price" />
                <Input type="number" value={offerCost} onChange={(e) => setOfferCost(e.target.value)} className="w-28" aria-label="Cost USD" placeholder="Cost" />
                <Input type="number" value={offerHours} onChange={(e) => setOfferHours(e.target.value)} className="w-24" aria-label="Hours" placeholder="Hours" />
                <Button type="submit" size="sm" variant="primary" disabled={!offerName.trim()}>
                  <Plus size={13} aria-hidden="true" />
                  Add offer
                </Button>
              </form>
              {!offers.data?.length ? (
                <EmptyState title="No offers yet" description="Create your first priced offer above to track margins." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Offer</TableHead>
                      <TableHead>Price (USD / INR)</TableHead>
                      <TableHead>Total cost</TableHead>
                      <TableHead>Gross margin</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Approval</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {offers.data.map((o) => (
                      <TableRow key={o.id}>
                        <TableCell>
                          <div className="font-medium text-foreground">{o.name}</div>
                          {o.timeline_weeks ? (
                            <div className="text-caption text-muted-foreground">{o.timeline_weeks} wk · {o.delivery_hours_est} h</div>
                          ) : null}
                        </TableCell>
                        <TableCell className="tabular">
                          <div>${Number(o.price_usd).toLocaleString()}</div>
                          {o.price_inr ? (
                            <div className="text-caption text-muted-foreground">₹{Number(o.price_inr).toLocaleString("en-IN")}</div>
                          ) : null}
                        </TableCell>
                        <TableCell className="tabular">
                          <div>${Number(o.total_cost_usd ?? o.estimated_cost_usd).toLocaleString()}</div>
                          {(o.infra_cost_usd || o.third_party_cost_usd) ? (
                            <div className="text-caption text-muted-foreground">
                              L ${Number(o.estimated_cost_usd)} · I ${o.infra_cost_usd ?? 0} · 3P ${o.third_party_cost_usd ?? 0}
                            </div>
                          ) : null}
                        </TableCell>
                        <TableCell>
                          <Badge variant={o.below_target_margin ? "attention" : "strong"}>
                            {o.gross_margin_pct}% USD{o.gross_margin_inr_pct != null ? ` / ${o.gross_margin_inr_pct}% INR` : ""}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <Badge variant={o.pricing_status === "validated_market" ? "strong" : "neutral"}>
                            {o.pricing_status ?? "estimate"}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          {o.pricing_approval_status === "pending_approval" ? (
                            <StatusPill status="pending" variant="plain" />
                          ) : o.pricing_approval_status === "approved" ? (
                            <StatusPill status="approved" variant="plain" />
                          ) : (
                            <Button size="sm" variant="secondary" onClick={() => void requestOfferApproval(o.id)}>
                              Request approval
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </PanelBody>
          </Panel>
        </TabsPanel>

        <TabsPanel value="intel">
          <ProspectIntelligenceTab />
        </TabsPanel>

        <TabsPanel value="acquisition">
          <AcquisitionTab />
        </TabsPanel>

        <TabsPanel value="sales">
          <SalesExecutionTab />
        </TabsPanel>

        <TabsPanel value="pipeline">
          <Panel>
            <PanelHeader>
              <div>
                <PanelTitle>Prospects &amp; Acquisition Pipeline</PanelTitle>
                <PanelDescription>Real prospects are strictly tagged separately from simulated records.</PanelDescription>
              </div>
            </PanelHeader>
            <PanelBody>
              {!pipeline.data?.length ? (
                <EmptyState title="No pipeline items yet" description="Add verified companies and evidence-backed leads via the API or Growth workflows." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Opportunity</TableHead>
                      <TableHead>Stage</TableHead>
                      <TableHead>Score</TableHead>
                      <TableHead>Est. value</TableHead>
                      <TableHead>Source</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {pipeline.data.map((p) => (
                      <TableRow key={p.id}>
                        <TableCell>
                          <div className="flex items-center gap-1.5 font-medium text-foreground">
                            {p.title}
                            {p.is_simulated ? <Badge variant="neutral">Simulated</Badge> : <Badge variant="strong">Actual</Badge>}
                          </div>
                          <div className="text-caption text-muted-foreground">{p.company_name ?? "No company"}</div>
                        </TableCell>
                        <TableCell><StatusPill status={p.stage} variant="plain" /></TableCell>
                        <TableCell className="tabular">{p.total_score}/100</TableCell>
                        <TableCell className="tabular">{p.estimated_value_usd ? `$${Number(p.estimated_value_usd).toLocaleString()}` : "—"}</TableCell>
                        <TableCell className="max-w-xs truncate text-caption text-muted-foreground">{p.source_url || "—"}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </PanelBody>
          </Panel>
        </TabsPanel>

        <TabsPanel value="outreach">
          <Panel>
            <PanelHeader>
              <div className="flex items-center gap-2">
                <ShieldAlert className="size-4 text-muted-foreground" aria-hidden="true" />
                <div>
                  <PanelTitle>Outreach &amp; Founder Approvals</PanelTitle>
                  <PanelDescription>Every external outreach or proposal requires explicit founder approval before sending.</PanelDescription>
                </div>
              </div>
            </PanelHeader>
            <PanelBody>
              {!outreach.data?.length ? (
                <EmptyState title="No outreach drafts yet" description="Drafted client messages appear here for founder review." />
              ) : (
                <ul className="divide-y divide-rule rounded-md border border-rule">
                  {outreach.data.map((o) => (
                    <li key={o.id} className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-caption">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="neutral">{o.channel}</Badge>
                        {o.is_simulated ? <Badge variant="neutral">Simulated</Badge> : null}
                        <span className="font-medium text-foreground">{o.subject}</span>
                        <StatusPill status={o.status} variant="plain" />
                      </div>
                      {o.status === "draft" ? (
                        <Button size="sm" variant="primary" onClick={() => void submitOutreach(o.id)}>
                          <Send size={12} aria-hidden="true" />
                          Submit for approval
                        </Button>
                      ) : o.status === "sent" ? (
                        <span className="inline-flex items-center gap-1 text-foreground">
                          <CheckCircle2 size={13} aria-hidden="true" />
                          Sent
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </PanelBody>
          </Panel>
        </TabsPanel>

        <TabsPanel value="retention">
          <Panel>
            <PanelHeader>
              <div>
                <PanelTitle>Customer Retention &amp; Renewals</PanelTitle>
                <PanelDescription>Track active contracts, renewal dates, churn risks, and expansion opportunities.</PanelDescription>
              </div>
            </PanelHeader>
            <PanelBody>
              {!retention.data?.length ? (
                <EmptyState title="No active customer accounts yet" description="Winning real deals populates customer retention tracking." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Customer</TableHead>
                      <TableHead>Contract value</TableHead>
                      <TableHead>Renewal</TableHead>
                      <TableHead>Health</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {retention.data.map((r) => (
                      <TableRow key={r.id}>
                        <TableCell className="font-medium text-foreground">{r.company_name}</TableCell>
                        <TableCell className="tabular">${Number(r.contract_value_usd).toLocaleString()}</TableCell>
                        <TableCell className="tabular">
                          {r.renewal_date ?? "—"} {r.is_overdue ? <Badge variant="attention">Overdue</Badge> : null}
                        </TableCell>
                        <TableCell><StatusPill status={r.health_status} variant="plain" /></TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </PanelBody>
          </Panel>
        </TabsPanel>

        <TabsPanel value="operations">
          <GrowthOperationsTab />
        </TabsPanel>
      </Tabs>
    </Page>
  );
}
