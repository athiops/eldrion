"use client";

import { History, RotateCcw, Save } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { isApiError } from "@/lib/api";

import { executivesApi } from "./api";
import { useExecutiveRevisions } from "./hooks";
import type { ExecutiveItem, ProviderStatus } from "./types";

interface Props {
  executive: ExecutiveItem;
  providerStatus: ProviderStatus | undefined;
  onUpdated: () => Promise<unknown>;
  onClose: () => void;
}

export function ExecutiveRevisionsPanel({ executive, providerStatus, onUpdated, onClose }: Props) {
  const revisions = useExecutiveRevisions(executive.id);
  const active = executive.active_revision;

  const [providerKind, setProviderKind] = useState(active?.provider_kind ?? "workspace_default");
  const [modelName, setModelName] = useState(active?.model_name ?? active?.model_profile_ref ?? "");
  const [autonomyLevel, setAutonomyLevel] = useState(String(active?.autonomy_level ?? 1));
  const [mandate, setMandate] = useState(active?.mandate ?? "");
  const [changeNote, setChangeNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const saveRevision = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setOkMsg(null);
    try {
      const created = await executivesApi.createRevision(executive.id, {
        provider_kind: providerKind,
        model_name: modelName.trim() || undefined,
        model_profile_ref: modelName.trim() || undefined,
        autonomy_level: Number(autonomyLevel),
        mandate: mandate.trim() !== active?.mandate ? mandate.trim() : undefined,
        change_note: changeNote.trim() || "Updated model/provider configuration",
      });
      setChangeNote("");
      setOkMsg(`Saved and activated revision v${created.version}. Policies and permissions preserved.`);
      await Promise.all([revisions.mutate(), onUpdated()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not save executive revision.");
    } finally {
      setBusy(false);
    }
  };

  const rollback = async (revisionId: string, version: number) => {
    setBusy(true);
    setErr(null);
    setOkMsg(null);
    try {
      const restored = await executivesApi.activateRevision(
        executive.id,
        revisionId,
        `Rolled back to v${version}`,
      );
      setOkMsg(`Restored configuration from v${version} as new active revision v${restored.version}.`);
      setProviderKind(restored.provider_kind);
      setModelName(restored.model_name ?? restored.model_profile_ref ?? "");
      setMandate(restored.mandate);
      await Promise.all([revisions.mutate(), onUpdated()]);
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not restore revision.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel>
      <PanelHeader>
        <div>
          <PanelTitle>{executive.display_name} — Model &amp; Revision Manager</PanelTitle>
          <PanelDescription>
            {executive.title}. Model updates never alter locked governance policies or delegation boundaries.
          </PanelDescription>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="strong">v{active?.version ?? 1}</Badge>
          <Button size="sm" variant="ghost" onClick={onClose}>Close</Button>
        </div>
      </PanelHeader>
      <PanelBody className="flex flex-col gap-4">
        {providerStatus && !providerStatus.configured ? (
          <Notice tone="attention" title="Workspace LLM provider not configured">
            Model selections persist safely as executive revisions. Configure{" "}
            <code className="font-mono text-caption">ROUTER_MODEL_BASE_URL</code> and{" "}
            <code className="font-mono text-caption">ROUTER_MODEL</code> (or Orchestrator settings) to execute live calls.
          </Notice>
        ) : null}
        {err ? <Notice tone="danger" title="Configuration error">{err}</Notice> : null}
        {okMsg ? <Notice tone="success" title="Revision activated">{okMsg}</Notice> : null}

        <form onSubmit={(e) => void saveRevision(e)} className="grid gap-3 rounded-md border border-rule bg-surface-muted p-3.5">
          <div className="grid gap-3 md:grid-cols-2">
            <label className="flex flex-col gap-1 text-caption text-muted-foreground">
              Provider
              <select
                aria-label="Provider kind"
                value={providerKind}
                onChange={(e) => setProviderKind(e.target.value)}
                className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
              >
                <option value="workspace_default">Workspace default</option>
                <option value="openrouter">OpenRouter</option>
                <option value="openai_compatible">OpenAI-compatible endpoint</option>
                <option value="anthropic_compatible">Anthropic-compatible endpoint</option>
              </select>
            </label>
            <label className="flex flex-col gap-1 text-caption text-muted-foreground">
              Model identifier (override)
              <Input
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                placeholder={providerStatus?.default_model ?? "e.g. openai/gpt-oss-20b"}
                aria-label="Model identifier"
              />
            </label>
            <label className="flex flex-col gap-1 text-caption text-muted-foreground">
              Autonomy level (0-4)
              <select
                aria-label="Autonomy level"
                value={autonomyLevel}
                onChange={(e) => setAutonomyLevel(e.target.value)}
                className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
              >
                <option value="0">Level 0 · Observe &amp; report</option>
                <option value="1">Level 1 · Research &amp; recommend</option>
                <option value="2">Level 2 · Reversible internal tasks</option>
                <option value="3">Level 3 · Multi-agent coordination</option>
                <option value="4">Level 4 · Founder approval required</option>
              </select>
            </label>
          </div>
          <label className="flex flex-col gap-1 text-caption text-muted-foreground">
            Role mandate
            <textarea
              value={mandate}
              onChange={(e) => setMandate(e.target.value)}
              rows={2}
              aria-label="Role mandate"
              className="rounded-md border border-rule bg-surface px-2.5 py-2 text-small text-foreground"
            />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <Input
              value={changeNote}
              onChange={(e) => setChangeNote(e.target.value)}
              placeholder="Change reason / audit note..."
              className="min-w-[14rem] flex-1"
              aria-label="Change note"
            />
            <Button type="submit" size="sm" variant="primary" disabled={busy}>
              <Save size={14} aria-hidden="true" />
              Save &amp; activate revision
            </Button>
          </div>
        </form>

        <div>
          <h4 className="mb-2 flex items-center gap-1.5 text-small font-semibold text-foreground">
            <History className="size-4 text-muted-foreground" aria-hidden="true" />
            Revision history
          </h4>
          {revisions.isLoading ? (
            <SkeletonRows rows={3} />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Version</TableHead>
                  <TableHead>Provider / model</TableHead>
                  <TableHead>Change note</TableHead>
                  <TableHead>Author</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(revisions.data ?? []).map((rev) => (
                  <TableRow key={rev.id}>
                    <TableCell className="tabular font-medium text-foreground">
                      v{rev.version}{" "}
                      {rev.is_active ? <Badge variant="strong">Active</Badge> : null}
                      {rev.restored_from_revision_id ? <Badge variant="neutral">Rollback</Badge> : null}
                    </TableCell>
                    <TableCell className="text-caption">
                      <div>{rev.provider_kind}</div>
                      <div className="text-muted-foreground">{rev.model_name ?? rev.model_profile_ref ?? "Workspace default"}</div>
                    </TableCell>
                    <TableCell className="text-caption text-muted-foreground">{rev.change_note || "Initial seed"}</TableCell>
                    <TableCell className="text-caption text-muted-foreground">{rev.created_by_name ?? "System"}</TableCell>
                    <TableCell className="text-right">
                      {!rev.is_active ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={busy}
                          onClick={() => void rollback(rev.id, rev.version)}
                        >
                          <RotateCcw size={13} aria-hidden="true" />
                          Restore
                        </Button>
                      ) : null}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </div>
      </PanelBody>
    </Panel>
  );
}
