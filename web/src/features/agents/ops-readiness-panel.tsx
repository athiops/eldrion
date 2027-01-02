"use client";

import { Activity, AlertTriangle, CheckCircle2, Mail, Server } from "lucide-react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";

interface OpsReadinessPayload {
  workspace_kind: string;
  verification_matrix: {
    automated_tests: string;
    mocked_execution: string;
    live_llm_verified: boolean;
    live_email_verified: boolean;
    live_external_agent_verified: boolean;
  };
  llm_provider: {
    status: string;
    configured: boolean;
    model: string | null;
    has_api_key: boolean;
    verification?: {
      verified: boolean;
      status: string;
      checked_at: string | null;
      latency_ms: number | null;
      error: string;
    };
    providers?: Record<string, { configured: boolean; missing: string[] }>;
    usage: {
      total_runs: number;
      completed_runs: number;
      failed_runs: number;
      tokens_used: number;
      cost_usd: number;
      last_successful_execution_at: string | null;
      last_error: string;
    };
  };
  email: {
    oauth_status: { gmail: string; outlook: string; gmail_missing?: string[]; outlook_missing?: string[] };
    accounts: Array<{ id: string; provider: string; address: string; status: string }>;
    live_verified: boolean;
  };
  engineering?: {
    github: string;
    vercel: string;
    github_missing?: string[];
    vercel_missing?: string[];
  };
  external_agents: {
    priority_five: Array<{
      provider_key: string;
      status: string;
      linked_count: number;
      connected_count: number;
      cli_binary_found: boolean | null;
      last_error: string;
    }>;
    total_registered: number;
    connected_count: number;
    unhealthy_count: number;
  };
  blocked_integrations: Array<{ integration: string; status: string; missing: string }>;
  required_founder_actions: string[];
  rotation_guidance?: string[];
}

export function OpsReadinessPanel() {
  const { data, error } = useSWR("/ops-readiness", () =>
    api.get<OpsReadinessPayload>("/ops-readiness"),
  );
  if (error || !data) return null;

  const vm = data.verification_matrix;
  const llm = data.llm_provider;

  return (
    <Panel className="mt-6">
      <PanelHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="size-4 text-muted-foreground" aria-hidden="true" />
            <div>
              <PanelTitle>Live Operations Readiness</PanelTitle>
              <PanelDescription>
                Real provider, email, and priority-5 external agent health. Mocked tests are strictly separated from live verification.
              </PanelDescription>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <Badge variant={vm.live_llm_verified ? "strong" : "attention"}>
              LLM: {vm.live_llm_verified ? "Live" : "Blocked"}
            </Badge>
            <Badge variant={vm.live_email_verified ? "strong" : "attention"}>
              Email: {vm.live_email_verified ? "Live" : "Blocked"}
            </Badge>
            <Badge variant={vm.live_external_agent_verified ? "strong" : "attention"}>
              Agents: {vm.live_external_agent_verified ? "Live" : "Unlinked"}
            </Badge>
          </div>
        </div>
      </PanelHeader>
      <PanelBody className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-caption">
          <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
            <p className="text-muted-foreground">LLM provider</p>
            <p className="mt-0.5 font-medium text-foreground">{llm.status}</p>
            <p className="text-muted-foreground tabular">{llm.usage.tokens_used.toLocaleString()} tok · ${llm.usage.cost_usd.toFixed(4)}</p>
          </div>
          <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
            <div className="flex items-center gap-1 text-muted-foreground"><Mail size={12} aria-hidden="true" />Email OAuth</div>
            <p className="mt-0.5 font-medium text-foreground">Gmail: {data.email.oauth_status.gmail === "configured" ? "Ready" : "Blocked"}</p>
            <p className="text-muted-foreground">Outlook: {data.email.oauth_status.outlook === "configured" ? "Ready" : "Blocked"}</p>
          </div>
          <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
            <div className="flex items-center gap-1 text-muted-foreground"><Server size={12} aria-hidden="true" />External agents</div>
            <p className="mt-0.5 font-medium text-foreground tabular">{data.external_agents.connected_count} connected / {data.external_agents.total_registered}</p>
            <p className="text-muted-foreground tabular">{data.external_agents.unhealthy_count} unhealthy</p>
          </div>
          <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
            <div className="flex items-center gap-1 text-muted-foreground"><CheckCircle2 size={12} aria-hidden="true" />Mock vs Live</div>
            <p className="mt-0.5 font-medium text-foreground">Automated tests separate</p>
            <p className="text-muted-foreground">Mocked != live verified</p>
          </div>
        </div>

        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Priority provider</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Host CLI</TableHead>
              <TableHead>Linked / Connected</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.external_agents.priority_five.map((p) => (
              <TableRow key={p.provider_key}>
                <TableCell className="font-medium text-foreground">{p.provider_key}</TableCell>
                <TableCell><StatusPill status={p.status} variant="plain" /></TableCell>
                <TableCell className="text-caption text-muted-foreground">
                  {p.cli_binary_found === null ? "N/A (cloud)" : p.cli_binary_found ? "Installed (unlinked)" : "Not installed"}
                </TableCell>
                <TableCell className="tabular text-caption">{p.linked_count} / {p.connected_count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>

        {data.engineering ? (
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 text-caption">
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="font-medium text-foreground">GitHub: {data.engineering.github === "configured" ? "Configured" : "Unconfigured"}</p>
              {data.engineering.github_missing?.length ? (
                <p className="text-muted-foreground">Missing: {data.engineering.github_missing.join(", ")}</p>
              ) : null}
            </div>
            <div className="rounded-md border border-rule bg-surface-muted px-3 py-2">
              <p className="font-medium text-foreground">Vercel: {data.engineering.vercel === "configured" ? "Configured" : "Unconfigured"}</p>
              {data.engineering.vercel_missing?.length ? (
                <p className="text-muted-foreground">Missing: {data.engineering.vercel_missing.join(", ")}</p>
              ) : null}
            </div>
          </div>
        ) : null}

        {llm.providers ? (
          <div className="flex flex-wrap gap-2 text-caption">
            {Object.entries(llm.providers).map(([name, info]) => (
              <Badge key={name} variant={info.configured ? "strong" : "neutral"}>
                {name}: {info.configured ? "Configured" : `Unconfigured (${info.missing.join(", ")})`}
              </Badge>
            ))}
          </div>
        ) : null}

        {data.required_founder_actions.length > 0 ? (
          <div className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
            <p className="flex items-center gap-1.5 font-medium text-foreground">
              <AlertTriangle size={13} aria-hidden="true" />
              Required founder actions to activate live operations
            </p>
            <ul className="mt-1.5 list-disc space-y-1 pl-5 text-muted-foreground">
              {data.required_founder_actions.map((act, i) => (
                <li key={i}>{act}</li>
              ))}
            </ul>
          </div>
        ) : null}

        {data.rotation_guidance?.length ? (
          <div className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
            <p className="font-medium text-foreground">Credential rotation guidance</p>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
              {data.rotation_guidance.map((g, i) => (
                <li key={i}>{g}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </PanelBody>
    </Panel>
  );
}
