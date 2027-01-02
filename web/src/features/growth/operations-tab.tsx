"use client";

import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, isApiError } from "@/lib/api";

interface MarketRow {
  id: string;
  name: string;
  industry: string;
  geography: string;
  data_provenance: string;
  demand_summary: string;
}

interface CompetitorRow {
  id: string;
  name: string;
  website: string;
  positioning: string;
  differentiation_opportunity: string;
}

interface RevenueSummary {
  booked_usd?: number;
  invoiced_usd?: number;
  collected_usd?: number;
  receivables_usd?: number;
  refunds_usd?: number;
  operating_cost_usd?: number;
  delivery_cost_usd?: number;
  gross_margin_usd?: number;
  gross_margin_pct?: number;
  simulated_excluded_usd?: number;
}

interface LedgerRow {
  id: string;
  entry_kind: string;
  amount_usd: string;
  status: string;
  description?: string;
  reference_id?: string;
  is_simulated: boolean;
  entry_date?: string;
}

interface ApprovalHistoryRow {
  id: string;
  entity_type: string;
  action: string;
  note: string;
  created_at: string;
}

interface ConversionMetrics {
  counts_by_stage?: Record<string, number>;
  counts_by_event_kind?: Record<string, number>;
  lost_reasons?: Record<string, number>;
  proposals_count?: number;
  quotations_count?: number;
}

export function GrowthOperationsTab() {
  const [notice, setNotice] = useState<{ tone: "neutral" | "danger"; title: string; body: string } | null>(null);
  const [busy, setBusy] = useState(false);

  // Market form
  const [mktName, setMktName] = useState("");
  const [mktIndustry, setMktIndustry] = useState("");
  const [mktGeo, setMktGeo] = useState<"india" | "international" | "global">("india");

  // Competitor form
  const [compName, setCompName] = useState("");
  const [compWeb, setCompWeb] = useState("");
  const [compPos, setCompPos] = useState("");

  // Ledger form
  const [entryKind, setEntryKind] = useState<"booked" | "invoiced" | "collected" | "delivery_cost" | "operating_cost" | "forecast" | "proposed">("delivery_cost");
  const [entryAmt, setEntryAmt] = useState("");
  const [entryRef, setEntryRef] = useState("");
  const [entryDesc, setEntryDesc] = useState("");

  const markets = useSWR("/growth/markets", () => api.get<MarketRow[]>("/growth/markets"));
  const competitors = useSWR("/growth/competitors", () => api.get<CompetitorRow[]>("/growth/competitors"));
  const revSummary = useSWR("/growth/revenue/summary", () => api.get<RevenueSummary>("/growth/revenue/summary"));
  const ledger = useSWR("/growth/revenue", () => api.get<LedgerRow[]>("/growth/revenue"));
  const conversion = useSWR("/growth/conversion-metrics", () => api.get<ConversionMetrics>("/growth/conversion-metrics"));
  const history = useSWR("/growth/approval-history", () => api.get<ApprovalHistoryRow[]>("/growth/approval-history"));

  const addMarket = async (e: FormEvent) => {
    e.preventDefault();
    if (!mktName.trim() || !mktIndustry.trim()) return;
    setBusy(true);
    setNotice(null);
    try {
      await api.post("/growth/markets", {
        name: mktName.trim(),
        industry: mktIndustry.trim(),
        geography: mktGeo,
        data_provenance: "user_provided",
      });
      setMktName("");
      setMktIndustry("");
      await markets.mutate();
      setNotice({ tone: "neutral", title: "Market segment recorded", body: "Added under CMO market intelligence." });
    } catch (err) {
      setNotice({ tone: "danger", title: "Could not add market", body: isApiError(err) ? err.message : "Failed." });
    } finally {
      setBusy(false);
    }
  };

  const addCompetitor = async (e: FormEvent) => {
    e.preventDefault();
    if (!compName.trim()) return;
    setBusy(true);
    setNotice(null);
    try {
      await api.post("/growth/competitors", {
        name: compName.trim(),
        website: compWeb.trim(),
        positioning: compPos.trim(),
        data_provenance: "user_provided",
      });
      setCompName("");
      setCompWeb("");
      setCompPos("");
      await competitors.mutate();
      setNotice({ tone: "neutral", title: "Competitor recorded", body: "Added to competitor intelligence register." });
    } catch (err) {
      setNotice({ tone: "danger", title: "Could not add competitor", body: isApiError(err) ? err.message : "Failed." });
    } finally {
      setBusy(false);
    }
  };

  const addLedger = async (e: FormEvent) => {
    e.preventDefault();
    if (!entryAmt || Number(entryAmt) < 0) return;
    setBusy(true);
    setNotice(null);
    try {
      await api.post("/growth/revenue", {
        entry_kind: entryKind,
        amount_usd: Number(entryAmt),
        status: entryKind === "collected" ? "paid" : "open",
        notes: entryDesc.trim(),
        evidence_ref: entryRef.trim(),
      });
      setEntryAmt("");
      setEntryRef("");
      setEntryDesc("");
      await Promise.all([ledger.mutate(), revSummary.mutate()]);
      setNotice({ tone: "neutral", title: "Ledger entry saved", body: "Actual and simulated records remain strictly separated." });
    } catch (err) {
      setNotice({ tone: "danger", title: "Ledger entry rejected", body: isApiError(err) ? err.message : "Check required transaction evidence." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {notice ? (
        <Notice tone={notice.tone} title={notice.title} action={<Button size="sm" variant="secondary" onClick={() => setNotice(null)}>Dismiss</Button>}>
          {notice.body}
        </Notice>
      ) : null}

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Revenue ledger &amp; profitability</PanelTitle>
            <PanelDescription>Collected revenue requires transaction evidence. Simulated records never enter actual totals.</PanelDescription>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          {revSummary.data ? (
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-caption">
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-muted-foreground">Booked</p>
                <p className="text-lg font-semibold tabular text-foreground">${Number(revSummary.data.booked_usd ?? 0).toLocaleString()}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-muted-foreground">Invoiced</p>
                <p className="text-lg font-semibold tabular text-foreground">${Number(revSummary.data.invoiced_usd ?? 0).toLocaleString()}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-muted-foreground">Collected</p>
                <p className="text-lg font-semibold tabular text-foreground">${Number(revSummary.data.collected_usd ?? 0).toLocaleString()}</p>
              </div>
              <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
                <p className="text-muted-foreground">Simulated excluded</p>
                <p className="text-lg font-semibold tabular text-muted-foreground">${Number(revSummary.data.simulated_excluded_usd ?? 0).toLocaleString()}</p>
              </div>
            </div>
          ) : null}

          <form onSubmit={(e) => void addLedger(e)} className="grid gap-2 md:grid-cols-5">
            <select className="rounded-md border border-rule bg-surface px-2.5 py-2 text-small text-foreground" value={entryKind} onChange={(e) => setEntryKind(e.target.value as typeof entryKind)} aria-label="Entry kind">
              <option value="booked">booked</option>
              <option value="invoiced">invoiced</option>
              <option value="collected">collected</option>
              <option value="delivery_cost">delivery cost</option>
              <option value="operating_cost">operating cost</option>
              <option value="forecast">forecast</option>
              <option value="proposed">proposed</option>
            </select>
            <Input type="number" step="0.01" min="0" value={entryAmt} onChange={(e) => setEntryAmt(e.target.value)} placeholder="Amount (USD)" aria-label="Amount USD" />
            <Input value={entryRef} onChange={(e) => setEntryRef(e.target.value)} placeholder="Evidence ref / tx ID" aria-label="Evidence ref" />
            <Input value={entryDesc} onChange={(e) => setEntryDesc(e.target.value)} placeholder="Note" aria-label="Note" />
            <Button type="submit" size="sm" variant="primary" disabled={busy}>Record entry</Button>
          </form>

          {!ledger.data?.length ? (
            <EmptyState title="No ledger entries recorded" description="Actual collected revenue stays at $0 until verified transactions are recorded." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Kind</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Mode</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {ledger.data.slice(0, 20).map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="font-medium text-foreground">{r.entry_kind}</TableCell>
                    <TableCell className="tabular">${Number(r.amount_usd).toLocaleString()}</TableCell>
                    <TableCell><Badge>{r.status}</Badge></TableCell>
                    <TableCell>{r.is_simulated ? <Badge>Simulated</Badge> : <Badge variant="strong">Actual</Badge>}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </PanelBody>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel>
          <PanelHeader>
            <PanelTitle>Target markets (CMO)</PanelTitle>
            <Badge>{markets.data?.length ?? 0}</Badge>
          </PanelHeader>
          <PanelBody className="flex flex-col gap-3">
            <form onSubmit={(e) => void addMarket(e)} className="flex flex-wrap gap-2">
              <Input value={mktName} onChange={(e) => setMktName(e.target.value)} placeholder="Market segment" className="min-w-[120px] flex-1" aria-label="Market name" />
              <Input value={mktIndustry} onChange={(e) => setMktIndustry(e.target.value)} placeholder="Industry" className="w-32" aria-label="Industry" />
              <select className="rounded-md border border-rule bg-surface px-2 py-1 text-small text-foreground" value={mktGeo} onChange={(e) => setMktGeo(e.target.value as typeof mktGeo)} aria-label="Geography">
                <option value="india">India</option>
                <option value="international">International</option>
                <option value="global">Global</option>
              </select>
              <Button type="submit" size="sm" variant="secondary" disabled={busy}><Plus size={13} aria-hidden="true" />Add</Button>
            </form>
            {markets.isLoading ? <SkeletonRows rows={2} /> : !markets.data?.length ? (
              <p className="text-caption text-muted-foreground">No markets added yet.</p>
            ) : (
              <ul className="divide-y divide-rule text-caption">
                {markets.data.map((m) => (
                  <li key={m.id} className="flex items-center justify-between py-2">
                    <div>
                      <p className="font-medium text-foreground">{m.name}</p>
                      <p className="text-muted-foreground">{m.industry} · {m.geography}</p>
                    </div>
                    <Badge>{m.data_provenance}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </PanelBody>
        </Panel>

        <Panel>
          <PanelHeader>
            <PanelTitle>Competitor intelligence (CMO)</PanelTitle>
            <Badge>{competitors.data?.length ?? 0}</Badge>
          </PanelHeader>
          <PanelBody className="flex flex-col gap-3">
            <form onSubmit={(e) => void addCompetitor(e)} className="flex flex-wrap gap-2">
              <Input value={compName} onChange={(e) => setCompName(e.target.value)} placeholder="Competitor" className="min-w-[120px] flex-1" aria-label="Competitor name" />
              <Input value={compWeb} onChange={(e) => setCompWeb(e.target.value)} placeholder="https://..." className="w-36" aria-label="Competitor website" />
              <Input value={compPos} onChange={(e) => setCompPos(e.target.value)} placeholder="Positioning" className="w-36" aria-label="Positioning" />
              <Button type="submit" size="sm" variant="secondary" disabled={busy}><Plus size={13} aria-hidden="true" />Add</Button>
            </form>
            {competitors.isLoading ? <SkeletonRows rows={2} /> : !competitors.data?.length ? (
              <p className="text-caption text-muted-foreground">No competitors tracked yet.</p>
            ) : (
              <ul className="divide-y divide-rule text-caption">
                {competitors.data.map((c) => (
                  <li key={c.id} className="py-2">
                    <p className="font-medium text-foreground">{c.name}</p>
                    <p className="text-muted-foreground">{c.positioning || c.website || "—"}</p>
                  </li>
                ))}
              </ul>
            )}
          </PanelBody>
        </Panel>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel>
          <PanelHeader><PanelTitle>Conversion metrics</PanelTitle></PanelHeader>
          <PanelBody className="text-caption">
            {!conversion.data ? (
              <p className="text-muted-foreground">No conversion metrics loaded.</p>
            ) : (
              <div className="flex flex-col gap-2">
                <p className="text-muted-foreground">Proposals: <strong className="text-foreground tabular">{conversion.data.proposals_count ?? 0}</strong> · Quotations: <strong className="text-foreground tabular">{conversion.data.quotations_count ?? 0}</strong></p>
                {conversion.data.counts_by_stage ? (
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(conversion.data.counts_by_stage).map(([st, cnt]) => (
                      <Badge key={st}>{st}: {cnt}</Badge>
                    ))}
                  </div>
                ) : null}
              </div>
            )}
          </PanelBody>
        </Panel>

        <Panel>
          <PanelHeader><PanelTitle>Append-only approval history</PanelTitle></PanelHeader>
          <PanelBody className="text-caption">
            {!history.data?.length ? (
              <p className="text-muted-foreground">No commercial approval events recorded yet.</p>
            ) : (
              <ul className="divide-y divide-rule">
                {history.data.slice(0, 12).map((h) => (
                  <li key={h.id} className="flex items-center justify-between gap-2 py-1.5">
                    <span><strong className="text-foreground">{h.entity_type}</strong> · {h.action}</span>
                    <span className="text-muted-foreground tabular">{new Date(h.created_at).toLocaleDateString()}</span>
                  </li>
                ))}
              </ul>
            )}
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
