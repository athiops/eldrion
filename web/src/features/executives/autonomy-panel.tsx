"use client";

import { Lock, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { isApiError } from "@/lib/api";

import { executivesApi } from "./api";

export function AutonomyPanel() {
  const levels = useSWR("/executives/autonomy/levels", () => executivesApi.autonomyLevels());
  const [domain, setDomain] = useState("finance");
  const [actionKind, setActionKind] = useState("external_transfer");
  const [requiredLevel, setRequiredLevel] = useState("4");
  const [result, setResult] = useState<{
    allowed: boolean;
    requires_founder_approval: boolean;
    reason: string;
    effective_level?: number;
  } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleEvaluate = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setResult(null);
    try {
      const res = await executivesApi.evaluateAutonomy({
        domain: domain.trim(),
        action_kind: actionKind.trim(),
        required_level: Number(requiredLevel),
      });
      setResult(res);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not evaluate autonomy gate.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Graduated autonomy levels (0–4)</PanelTitle>
              <PanelDescription>Server-side governance boundaries enforced before executives or agents execute sensitive actions.</PanelDescription>
            </div>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          {levels.isLoading ? (
            <SkeletonRows rows={3} />
          ) : levels.error ? (
            <Notice tone="danger" title="Could not load autonomy levels">
              {isApiError(levels.error) ? levels.error.message : "Unexpected error."}
            </Notice>
          ) : (
            <>
              <div className="grid gap-2.5 md:grid-cols-5">
                {Object.entries(levels.data?.levels ?? {}).map(([lvl, label]) => (
                  <div key={lvl} className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
                    <Badge variant={lvl === "4" ? "attention" : "neutral"}>Level {lvl}</Badge>
                    <p className="mt-1.5 font-medium text-foreground">{label}</p>
                  </div>
                ))}
              </div>
              <div className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
                <p className="flex items-center gap-1.5 font-semibold text-foreground">
                  <Lock size={13} aria-hidden="true" />
                  Mandatory founder-approval categories (cannot be bypassed)
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {(levels.data?.mandatory_founder_categories ?? []).map((cat) => (
                    <Badge key={cat} variant="strong">{cat.replace(/_/g, " ")}</Badge>
                  ))}
                </div>
              </div>
            </>
          )}
        </PanelBody>
      </Panel>

      <Panel>
        <PanelHeader>
          <PanelTitle>Autonomy gate simulator</PanelTitle>
          <PanelDescription>Test how the server evaluates any proposed action against current workspace autonomy policies.</PanelDescription>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-3">
          <form onSubmit={(e) => void handleEvaluate(e)} className="grid gap-3 md:grid-cols-4">
            <Input value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="Domain (e.g. finance)" aria-label="Domain" />
            <Input value={actionKind} onChange={(e) => setActionKind(e.target.value)} placeholder="Action kind" aria-label="Action kind" />
            <select
              className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground"
              value={requiredLevel}
              onChange={(e) => setRequiredLevel(e.target.value)}
              aria-label="Required autonomy level"
            >
              <option value="0">Level 0 (Observe)</option>
              <option value="1">Level 1 (Recommend)</option>
              <option value="2">Level 2 (Internal)</option>
              <option value="3">Level 3 (Multi-agent)</option>
              <option value="4">Level 4 (Founder approval)</option>
            </select>
            <Button type="submit" size="sm" variant="primary" disabled={busy}>Evaluate gate</Button>
          </form>
          {err ? <Notice tone="danger" title="Evaluation failed">{err}</Notice> : null}
          {result ? (
            <Notice
              tone={result.requires_founder_approval ? "attention" : result.allowed ? "success" : "danger"}
              title={
                result.requires_founder_approval
                  ? "Founder approval required"
                  : result.allowed
                    ? "Allowed within delegated autonomy"
                    : "Blocked by autonomy policy"
              }
            >
              {result.reason}
              {typeof result.effective_level === "number" ? ` (effective level: ${result.effective_level})` : ""}
            </Notice>
          ) : null}
        </PanelBody>
      </Panel>
    </div>
  );
}
