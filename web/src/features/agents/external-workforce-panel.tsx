"use client";

import { Activity, ShieldAlert, ShieldCheck } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { Notice } from "@/components/ui/notice";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, isApiError } from "@/lib/api";

interface ProviderRow {
  provider_key: string;
  label: string;
  family: string;
  support_tier: string;
  mechanism: string;
  auth_mode: string;
  capabilities: string[];
  limitations: string;
  can_execute_programmatically: boolean;
}

interface ExternalAgentRow {
  id: string;
  public_id: string;
  name: string;
  provider_key: string;
  provider_label: string;
  support_tier: string;
  connection_state: string;
  connection_reason: string;
  verified_capabilities: string[];
  allowed_departments: string[] | null;
  allowed_revenue_tasks: string[] | null;
  permission_scopes: string[] | null;
  active_tasks: number;
  last_handoff_state: string | null;
  last_error: string | null;
}

interface ExternalAgentsPayload {
  providers: ProviderRow[];
  agents: ExternalAgentRow[];
}

function tierBadge(tier: string): "strong" | "attention" | "neutral" {
  if (tier === "native_supported") return "strong";
  if (tier === "supported_adapter") return "attention";
  return "neutral";
}

function tierLabel(tier: string): string {
  if (tier === "native_supported") return "Native";
  if (tier === "supported_adapter") return "Adapter";
  if (tier === "user_guided_pull") return "User-guided";
  return "Unsupported";
}

function stateLabel(s: string): string {
  const map: Record<string, string> = {
    connected: "Connected",
    pending: "Pending",
    disconnected: "Disconnected",
    unconfigured: "Unconfigured",
    unsupported: "Unsupported",
    unhealthy: "Unhealthy",
  };
  return map[s] ?? s;
}

export function ExternalWorkforcePanel() {
  const { data, error, mutate } = useSWR("/external-agents", () =>
    api.get<ExternalAgentsPayload>("/external-agents"),
  );
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const checkHealth = async (id: string) => {
    setErr(null);
    setMsg(null);
    try {
      const res = await api.post<{ connection_state: string; reason: string }>(
        `/external-agents/${encodeURIComponent(id)}/health-check`,
      );
      setMsg(`Health check: ${stateLabel(res.connection_state)} — ${res.reason}`);
      await mutate();
    } catch (e) {
      setErr(isApiError(e) ? e.message : "Health check failed.");
    }
  };

  const revoke = async (id: string) => {
    setErr(null);
    setMsg(null);
    try {
      await api.post(`/external-agents/${encodeURIComponent(id)}/revoke`);
      setMsg("Agent and linked credentials revoked immediately.");
      await mutate();
    } catch (e) {
      setErr(isApiError(e) ? e.message : "Could not revoke agent.");
    }
  };

  if (error || !data) return null;

  return (
    <div className="mt-6 flex flex-col gap-4">
      {err ? <Notice tone="danger" title="External agent error">{err}</Notice> : null}
      {msg ? <Notice tone="attention" title="Status">{msg}</Notice> : null}

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2">
            <Activity className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>External Agent Registry &amp; Health</PanelTitle>
              <PanelDescription>
                Real connection states derived from active leases, heartbeats, and OAuth grants. Link existence alone never shows Connected.
              </PanelDescription>
            </div>
          </div>
        </PanelHeader>
        <PanelBody>
          {data.agents.length === 0 ? (
            <p className="text-caption text-muted-foreground">
              No external agents registered in this workspace yet. Use Connect an agent to start a verified handshake.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Agent</TableHead>
                  <TableHead>Provider</TableHead>
                  <TableHead>State</TableHead>
                  <TableHead>Departments</TableHead>
                  <TableHead>Tasks</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.agents.map((a) => (
                  <TableRow key={a.id}>
                    <TableCell>
                      <div className="font-medium text-foreground">{a.name}</div>
                      <div className="text-caption text-muted-foreground">{a.public_id}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={tierBadge(a.support_tier)}>{a.provider_label}</Badge>
                    </TableCell>
                    <TableCell>
                      <StatusPill status={stateLabel(a.connection_state)} variant="plain" />
                    </TableCell>
                    <TableCell className="text-caption text-muted-foreground">
                      {(a.allowed_departments ?? []).join(", ") || "Unassigned"}
                    </TableCell>
                    <TableCell className="tabular text-caption">
                      {a.active_tasks} active{a.last_handoff_state ? ` · ${a.last_handoff_state}` : ""}
                    </TableCell>
                    <TableCell>
                      <div className="flex gap-1.5">
                        <Button size="sm" variant="secondary" onClick={() => void checkHealth(a.id)}>
                          <ShieldCheck size={12} aria-hidden="true" />
                          Check
                        </Button>
                        <Button size="sm" variant="secondary" onClick={() => void revoke(a.id)}>
                          <ShieldAlert size={12} aria-hidden="true" />
                          Revoke
                        </Button>
                      </div>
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
            <PanelTitle>Supported External Agent Providers (Feasibility Matrix)</PanelTitle>
            <PanelDescription>
              Zero invented APIs. Pull-only and manual-only cloud tools are clearly separated from native push/WSS integrations.
            </PanelDescription>
          </div>
        </PanelHeader>
        <PanelBody>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Provider</TableHead>
                <TableHead>Family</TableHead>
                <TableHead>Tier</TableHead>
                <TableHead>Auth</TableHead>
                <TableHead>Mechanism &amp; limitations</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.providers.map((p) => (
                <TableRow key={p.provider_key}>
                  <TableCell className="font-medium text-foreground">{p.label}</TableCell>
                  <TableCell className="text-caption text-muted-foreground">{p.family}</TableCell>
                  <TableCell>
                    <Badge variant={tierBadge(p.support_tier)}>{tierLabel(p.support_tier)}</Badge>
                  </TableCell>
                  <TableCell className="text-caption text-muted-foreground">{p.auth_mode}</TableCell>
                  <TableCell className="text-caption text-muted-foreground">
                    <div className="text-foreground">{p.mechanism}</div>
                    <div>{p.limitations}</div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </PanelBody>
      </Panel>
    </div>
  );
}
