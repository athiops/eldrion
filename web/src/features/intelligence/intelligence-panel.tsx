"use client";

import { CheckCircle2, FileCheck2, Plus, Share2, Sparkles, Trash2, User } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { isApiError } from "@/lib/api";

import { intelligenceApi } from "./api";
import { useMemories, useShares } from "./hooks";
import type { ContextBundle, Provenance } from "./types";

const PROVENANCE_META: Record<Provenance, { label: string; icon: typeof User }> = {
  verified: { label: "Verified", icon: CheckCircle2 },
  user_provided: { label: "User provided", icon: User },
  agent_suggestion: { label: "Agent suggestion", icon: Sparkles },
  approved_decision: { label: "Approved decision", icon: FileCheck2 },
};

function ProvenanceBadge({ value }: { value: Provenance }) {
  const meta = PROVENANCE_META[value];
  const Icon = meta.icon;
  return (
    <Badge variant={value === "verified" || value === "approved_decision" ? "strong" : "neutral"}>
      <Icon aria-hidden="true" />
      {meta.label}
    </Badge>
  );
}

export function IntelligencePanel({
  otherWorkspaceId,
  otherWorkspaceName,
}: {
  otherWorkspaceId: string | null;
  otherWorkspaceName: string;
}) {
  const memories = useMemories(true);
  const shares = useShares(true);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [provenance, setProvenance] = useState<Provenance>("user_provided");
  const [tags, setTags] = useState("");
  const [ctxQuery, setCtxQuery] = useState("");
  const [includeShared, setIncludeShared] = useState(false);
  const [bundle, setBundle] = useState<ContextBundle | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const addMemory = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !body.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await intelligenceApi.createMemory({
        title: title.trim(),
        body: body.trim(),
        provenance,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      setTitle("");
      setBody("");
      setTags("");
      await memories.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not save memory.");
    } finally {
      setBusy(false);
    }
  };

  const shareMemory = async (memoryId: string) => {
    if (!otherWorkspaceId) return;
    setErr(null);
    try {
      await intelligenceApi.createShare({
        target_tenant_id: otherWorkspaceId,
        resource_type: "memory",
        resource_id: memoryId,
        reason: `Explicitly shared with ${otherWorkspaceName}`,
      });
      await shares.mutate();
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not create share.");
    }
  };

  const previewContext = async (e: FormEvent) => {
    e.preventDefault();
    if (!ctxQuery.trim()) return;
    setErr(null);
    try {
      setBundle(await intelligenceApi.assembleContext({ query: ctxQuery.trim(), include_shared: includeShared }));
    } catch (error) {
      setErr(isApiError(error) ? error.message : "Could not assemble context.");
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {err ? <Notice tone="danger" title="Intelligence action failed">{err}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div>
            <PanelTitle>Scoped memories</PanelTitle>
            <PanelDescription>Long-term memory stored strictly in this workspace with source provenance.</PanelDescription>
          </div>
          <Badge>{memories.data?.length ?? 0}</Badge>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-4">
          <form onSubmit={(e) => void addMemory(e)} className="flex flex-col gap-2.5">
            <div className="flex flex-wrap gap-2">
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Memory title..."
                className="min-w-[14rem] flex-1"
                aria-label="Memory title"
              />
              <select
                aria-label="Provenance"
                value={provenance}
                onChange={(e) => setProvenance(e.target.value as Provenance)}
                className="h-9 rounded-md border border-rule bg-surface px-2.5 text-small text-foreground"
              >
                <option value="user_provided">User provided</option>
                <option value="verified">Verified</option>
                <option value="agent_suggestion">Agent suggestion</option>
                <option value="approved_decision">Approved decision</option>
              </select>
              <Input
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                placeholder="Tags (comma-separated)"
                className="min-w-[12rem]"
                aria-label="Tags"
              />
            </div>
            <Textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write durable knowledge, decision rationale, or research context..."
              rows={2}
              aria-label="Memory content"
            />
            <div>
              <Button type="submit" variant="primary" size="sm" disabled={busy || !title.trim() || !body.trim()}>
                <Plus size={14} aria-hidden="true" />
                Save memory
              </Button>
            </div>
          </form>

          {memories.isLoading ? (
            <SkeletonRows rows={2} />
          ) : !memories.data?.length ? (
            <EmptyState title="No memories yet" description="Saved memories stay strictly isolated unless explicitly shared." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Provenance</TableHead>
                  <TableHead>Tags</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {memories.data.map((m) => (
                  <TableRow key={m.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{m.title}</div>
                      <div className="line-clamp-1 text-caption text-muted-foreground">{m.body}</div>
                    </TableCell>
                    <TableCell><ProvenanceBadge value={m.provenance} /></TableCell>
                    <TableCell>
                      <span className="flex flex-wrap gap-1">
                        {m.tags.map((t) => <Badge key={t}>{t}</Badge>)}
                      </span>
                    </TableCell>
                    <TableCell className="flex justify-end gap-1">
                      {otherWorkspaceId ? (
                        <Button size="sm" variant="secondary" onClick={() => void shareMemory(m.id)}>
                          <Share2 size={13} aria-hidden="true" />
                          Share
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Archive ${m.title}`}
                        onClick={() => void intelligenceApi.archiveMemory(m.id).then(() => memories.mutate())}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </Button>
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
            <PanelTitle>Explicit shares</PanelTitle>
            <PanelDescription>Read-only, audited, and revocable cross-workspace grants.</PanelDescription>
          </div>
          <Badge>{(shares.data ?? []).filter((s) => !s.revoked_at).length} active</Badge>
        </PanelHeader>
        <PanelBody>
          {shares.isLoading ? (
            <SkeletonRows rows={2} />
          ) : !shares.data?.length ? (
            <EmptyState title="No shared items" description="Nothing has been shared into or out of this workspace." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Resource</TableHead>
                  <TableHead>Direction</TableHead>
                  <TableHead>Mode</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {shares.data.map((s) => (
                  <TableRow key={s.id}>
                    <TableCell className="font-medium text-foreground">{s.resource_title}</TableCell>
                    <TableCell>
                      <Badge variant="neutral">
                        {s.direction === "outbound" ? `To ${s.target_tenant_name}` : `From ${s.source_tenant_name}`}
                      </Badge>
                    </TableCell>
                    <TableCell><Badge>Read-only</Badge></TableCell>
                    <TableCell><Badge variant={s.revoked_at ? "neutral" : "strong"}>{s.revoked_at ? "Revoked" : "Active"}</Badge></TableCell>
                    <TableCell className="text-right">
                      {!s.revoked_at ? (
                        <Button size="sm" variant="secondary" onClick={() => void intelligenceApi.revokeShare(s.id).then(() => shares.mutate())}>
                          Revoke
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
            <PanelTitle>Context assembly preview</PanelTitle>
            <PanelDescription>Inspect exact bounded, untrusted-delimited context assembled for executives and agents.</PanelDescription>
          </div>
        </PanelHeader>
        <PanelBody className="flex flex-col gap-3">
          <form onSubmit={(e) => void previewContext(e)} className="flex flex-wrap items-center gap-2">
            <Input
              value={ctxQuery}
              onChange={(e) => setCtxQuery(e.target.value)}
              placeholder="Search topic to assemble context..."
              className="min-w-[14rem] flex-1"
              aria-label="Context query"
            />
            <label className="inline-flex items-center gap-1.5 text-caption text-muted-foreground">
              <input type="checkbox" checked={includeShared} onChange={(e) => setIncludeShared(e.target.checked)} />
              Include explicit shares
            </label>
            <Button type="submit" variant="secondary" size="sm" disabled={!ctxQuery.trim()}>
              Assemble
            </Button>
          </form>
          {bundle ? (
            <div className="flex flex-col gap-2">
              <p className="text-caption text-muted-foreground tabular">
                {bundle.item_count} item(s) selected · shared={bundle.include_shared ? "on" : "off"}
              </p>
              <pre className="max-h-64 overflow-auto rounded-md border border-rule bg-surface-muted p-3 text-caption whitespace-pre-wrap text-foreground">
                {bundle.context_text || "(No authorized context matched this query.)"}
              </pre>
            </div>
          ) : null}
        </PanelBody>
      </Panel>
    </div>
  );
}
