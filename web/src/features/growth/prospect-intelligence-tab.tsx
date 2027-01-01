"use client";

import { Bot, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, isApiError } from "@/lib/api";

interface FactorItem {
  factor: string;
  label: string;
  score: number;
  weight: number;
  explanation: string;
  supporting_evidence: string;
  missing_information: string;
}

interface ProspectItem {
  id: string;
  name: string;
  website: string;
  geography_bucket: string;
  location: string;
  industry: string;
  company_size: string;
  company_description: string;
  evidence_summary: string;
  analyst_hypothesis: string;
  source_url: string;
  official_contact_channel: string;
  verified_public_contact: string;
  contact_verification_status: string;
  decision_maker_role: string;
  recommended_offer_key: string;
  recommended_offer_name: string | null;
  recommended_offer_price_inr: number | null;
  recommended_offer_margin_inr_pct: number | null;
  qualification_status: string;
  total_score_100: number | null;
  score_breakdown: { factors?: FactorItem[]; missing_info?: string[]; disclaimer?: string };
  evidence_freshness_status: string;
  evidence_age_days: number | null;
  recommended_next_action: string;
  research_status: string;
  latest_execution_mode: string | null;
  claims_count: number;
  conflicts_count: number;
}

interface ProspectResponse {
  total: number;
  counts_by_geography: Record<string, number>;
  counts_by_qualification: Record<string, number>;
  stale_count: number;
  verified_contacts_count: number;
  items: ProspectItem[];
}

interface ResearchState {
  company: ProspectItem;
  research_runs: Array<{
    id: string;
    coordination_public_id: string;
    execution_mode: string;
    status: string;
    ceo_recommendation: string;
    conflict_notes: string;
    error_message: string;
    missing_info: string[];
  }>;
  latest_steps: Array<{
    id: string;
    instruction: string;
    status: string;
    position: string;
    confidence: string | null;
    to_agent_name: string | null;
    to_exec_name: string | null;
    error: string;
  }>;
  claims: Array<{
    id: string;
    agent_name: string;
    claim_type: string;
    statement: string;
    source_url: string;
    confidence: string;
    review_status: string;
  }>;
}

function qualLabel(q: string): string {
  if (q === "priority_a") return "Priority A";
  if (q === "priority_b") return "Priority B";
  if (q === "priority_c") return "Priority C";
  if (q === "disqualified") return "Disqualified";
  return "Unqualified";
}

function qualVariant(q: string): "strong" | "attention" | "neutral" {
  if (q === "priority_a") return "strong";
  if (q === "priority_b") return "attention";
  return "neutral";
}

function safeHref(url: string): string | null {
  const trimmed = (url || "").trim();
  if (trimmed.startsWith("https://") || trimmed.startsWith("http://") || trimmed.startsWith("mailto:")) {
    return trimmed;
  }
  return null;
}

export function ProspectIntelligenceTab() {
  const [geo, setGeo] = useState("");
  const [qual, setQual] = useState("");
  const [offerKey, setOfferKey] = useState("");
  const [sortBy, setSortBy] = useState("score_desc");
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const qs = new URLSearchParams();
  if (geo) qs.set("geography", geo);
  if (qual) qs.set("qualification", qual);
  if (offerKey) qs.set("offer_key", offerKey);
  if (search.trim()) qs.set("search", search.trim());
  qs.set("sort_by", sortBy);
  const key = `/growth/prospects?${qs.toString()}`;

  const data = useSWR(key, () => api.get<ProspectResponse>(key));
  const research = useSWR(
    selectedId ? `/growth/prospects/${selectedId}/research` : null,
    () => api.get<ResearchState>(`/growth/prospects/${encodeURIComponent(selectedId ?? "")}/research`),
  );

  const selected = data.data?.items.find((i) => i.id === selectedId) ?? null;

  const seedProspects = async () => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.post<{ total_catalog: number; created: number; preserved: number }>(
        "/growth/prospects/seed-phase7",
      );
      setMsg(`Loaded ${res.total_catalog} real prospects (${res.created} created, ${res.preserved} preserved).`);
      await data.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not seed prospects.");
    } finally {
      setBusy(false);
    }
  };

  const triggerResearch = async (companyId: string) => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.post<ResearchState>(`/growth/prospects/${encodeURIComponent(companyId)}/research`);
      const latest = res.research_runs[0];
      if (latest?.execution_mode === "provider_blocked") {
        setMsg("10-step plan queued. Live LLM research is BLOCKED (no provider configured — zero facts fabricated).");
      } else {
        setMsg(`10-step research run finished (${latest?.status ?? "updated"}).`);
      }
      await Promise.all([data.mutate(), research.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not run research workflow.");
    } finally {
      setBusy(false);
    }
  };

  const rescore = async (companyId: string) => {
    setBusy(true);
    setErr(null);
    try {
      await api.post(`/growth/prospects/${encodeURIComponent(companyId)}/score`);
      setMsg("Recomputed 10-factor prospect score.");
      await Promise.all([data.mutate(), research.mutate()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not rescore prospect.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {err ? <Notice tone="danger" title="Prospect Intelligence error">{err}</Notice> : null}
      {msg ? <Notice tone="attention" title="Status">{msg}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <PanelTitle>Prospect Intelligence (30-Company Research Pipeline)</PanelTitle>
              <PanelDescription>
                Verified public evidence separated from analyst hypotheses. Conservative 10-factor scoring and real agent coordination state.
              </PanelDescription>
            </div>
            <Button type="button" size="sm" variant="primary" disabled={busy} onClick={() => void seedProspects()}>
              <RefreshCw size={12} aria-hidden="true" />
              Seed 30 prospects
            </Button>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          {data.data ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-caption text-muted-foreground">Prospects</p>
                <p className="text-lg font-semibold text-foreground tabular">{data.data.total}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-caption text-muted-foreground">Priority A</p>
                <p className="text-lg font-semibold text-foreground tabular">{data.data.counts_by_qualification.priority_a ?? 0}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-caption text-muted-foreground">Priority B</p>
                <p className="text-lg font-semibold text-foreground tabular">{data.data.counts_by_qualification.priority_b ?? 0}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-caption text-muted-foreground">Verified emails</p>
                <p className="text-lg font-semibold text-foreground tabular">{data.data.verified_contacts_count}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-caption text-muted-foreground">Stale / missing</p>
                <p className="text-lg font-semibold text-foreground tabular">{data.data.stale_count}</p>
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[12rem] flex-1">
              <Search size={13} className="pointer-events-none absolute top-2.5 left-2.5 text-muted-foreground" aria-hidden="true" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search company, location, industry..."
                className="pl-8"
                aria-label="Search prospects"
              />
            </div>
            <select
              aria-label="Filter geography"
              value={geo}
              onChange={(e) => setGeo(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-caption text-foreground"
            >
              <option value="">All geographies</option>
              <option value="bengaluru">Bengaluru</option>
              <option value="chennai">Chennai</option>
              <option value="hosur">Hosur</option>
              <option value="rest_of_india">Rest of India</option>
              <option value="international">International</option>
            </select>
            <select
              aria-label="Filter qualification"
              value={qual}
              onChange={(e) => setQual(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-caption text-foreground"
            >
              <option value="">All priorities</option>
              <option value="priority_a">Priority A</option>
              <option value="priority_b">Priority B</option>
              <option value="priority_c">Priority C</option>
              <option value="disqualified">Disqualified</option>
            </select>
            <select
              aria-label="Filter service package"
              value={offerKey}
              onChange={(e) => setOfferKey(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-caption text-foreground"
            >
              <option value="">All packages</option>
              <option value="ai-workflow-engineering">AI &amp; Workflow</option>
              <option value="custom-software-engineering">Custom Software</option>
              <option value="business-automation-integration">Automation &amp; Integration</option>
            </select>
            <select
              aria-label="Sort prospects"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="h-9 rounded-md border border-rule bg-surface px-2.5 text-caption text-foreground"
            >
              <option value="score_desc">Score (high to low)</option>
              <option value="score_asc">Score (low to high)</option>
              <option value="name_asc">Name (A-Z)</option>
              <option value="freshness_oldest">Oldest evidence</option>
            </select>
          </div>

          {!data.data ? (
            <SkeletonRows rows={4} />
          ) : data.data.items.length === 0 ? (
            <EmptyState
              title="No researched prospects loaded"
              description="Click 'Seed 30 prospects' to load verified Chennai, Bengaluru, Hosur, India, and global companies."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Company</TableHead>
                  <TableHead>Qualification</TableHead>
                  <TableHead>Score</TableHead>
                  <TableHead>Freshness</TableHead>
                  <TableHead>Contact</TableHead>
                  <TableHead>Recommended offer</TableHead>
                  <TableHead>Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.data.items.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{item.name}</div>
                      <div className="text-caption text-muted-foreground">{item.location} · {item.industry}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={qualVariant(item.qualification_status)}>{qualLabel(item.qualification_status)}</Badge>
                    </TableCell>
                    <TableCell className="tabular font-medium text-foreground">
                      {item.total_score_100 ?? 0}/100
                    </TableCell>
                    <TableCell>
                      <Badge variant={item.evidence_freshness_status === "fresh" ? "neutral" : "attention"}>
                        {item.evidence_freshness_status}
                        {item.evidence_age_days !== null ? ` (${item.evidence_age_days}d)` : ""}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-caption text-muted-foreground">
                      {item.verified_public_contact ? (
                        <span className="inline-flex items-center gap-1 text-foreground">
                          <ShieldCheck size={12} aria-hidden="true" />
                          {item.verified_public_contact}
                        </span>
                      ) : (
                        "Official form only"
                      )}
                    </TableCell>
                    <TableCell className="text-caption">
                      <div className="text-foreground">{item.recommended_offer_key || "—"}</div>
                      {item.recommended_offer_price_inr ? (
                        <div className="text-muted-foreground tabular">
                          ₹{item.recommended_offer_price_inr.toLocaleString("en-IN")} · {item.recommended_offer_margin_inr_pct}%
                        </div>
                      ) : null}
                    </TableCell>
                    <TableCell>
                      <Button size="sm" variant="secondary" onClick={() => setSelectedId(item.id)}>
                        Inspect
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </PanelBody>
      </Panel>

      {selected ? (
        <Panel>
          <PanelHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <PanelTitle>{selected.name} — Research Profile &amp; Agent Workforce</PanelTitle>
                <PanelDescription>{selected.company_description}</PanelDescription>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" disabled={busy} onClick={() => void rescore(selected.id)}>
                  Rescore
                </Button>
                <Button size="sm" variant="primary" disabled={busy} onClick={() => void triggerResearch(selected.id)}>
                  <Bot size={13} aria-hidden="true" />
                  Run 10-step research
                </Button>
              </div>
            </div>
          </PanelHeader>
          <PanelBody className="flex flex-col gap-4">
            <div className="grid gap-3 md:grid-cols-2">
              <div className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
                <p className="font-medium text-foreground">Verified public evidence</p>
                <p className="mt-1 text-muted-foreground">{selected.evidence_summary || "None recorded."}</p>
                {safeHref(selected.source_url) ? (
                  <a href={safeHref(selected.source_url) ?? undefined} target="_blank" rel="noreferrer" className="mt-1 inline-block text-foreground underline">
                    Source URL
                  </a>
                ) : null}
              </div>
              <div className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
                <p className="font-medium text-foreground">Analyst hypothesis (unconfirmed)</p>
                <p className="mt-1 text-muted-foreground">{selected.analyst_hypothesis || "None recorded."}</p>
                <p className="mt-2 text-muted-foreground">
                  Decision-maker role: <span className="text-foreground">{selected.decision_maker_role || "Unknown"}</span>
                </p>
                <p className="mt-1 text-muted-foreground">
                  Next action: <span className="text-foreground">{selected.recommended_next_action}</span>
                </p>
              </div>
            </div>

            {selected.score_breakdown?.factors?.length ? (
              <div>
                <p className="mb-2 text-caption font-medium text-foreground">10-Factor Score Breakdown ({selected.total_score_100}/100)</p>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Factor</TableHead>
                      <TableHead>Score</TableHead>
                      <TableHead>Explanation</TableHead>
                      <TableHead>Missing info</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {selected.score_breakdown.factors.map((f) => (
                      <TableRow key={f.factor}>
                        <TableCell className="font-medium text-foreground">{f.label}</TableCell>
                        <TableCell className="tabular">{f.score}/{f.weight}</TableCell>
                        <TableCell className="text-caption text-muted-foreground">{f.explanation}</TableCell>
                        <TableCell className="text-caption text-muted-foreground">{f.missing_information || "—"}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            ) : null}

            {research.data ? (
              <div className="flex flex-col gap-3">
                <div className="flex flex-wrap items-center gap-2 text-caption">
                  <span className="font-medium text-foreground">Agent Workforce Status:</span>
                  {research.data.research_runs[0] ? (
                    <>
                      <StatusPill status={research.data.research_runs[0].status} variant="plain" />
                      <Badge variant="neutral">mode: {research.data.research_runs[0].execution_mode}</Badge>
                      {research.data.research_runs[0].error_message ? (
                        <span className="text-muted-foreground">{research.data.research_runs[0].error_message}</span>
                      ) : null}
                    </>
                  ) : (
                    <span className="text-muted-foreground">No 10-step run triggered yet.</span>
                  )}
                </div>

                {research.data.latest_steps.length > 0 ? (
                  <ul className="divide-y divide-rule rounded-md border border-rule text-caption">
                    {research.data.latest_steps.map((s) => (
                      <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                        <span className="text-foreground">{s.instruction}</span>
                        <div className="flex items-center gap-2">
                          <span className="text-muted-foreground">{s.to_agent_name ?? s.to_exec_name ?? "—"}</span>
                          <StatusPill status={s.status} variant="plain" />
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : null}
          </PanelBody>
        </Panel>
      ) : null}
    </div>
  );
}
