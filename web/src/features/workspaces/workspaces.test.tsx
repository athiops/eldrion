import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CommandView, WorkspaceModeView } from "./mode-views";

afterEach(() => cleanup());

vi.mock("@/features/work/hooks", () => ({
  useWorkProjects: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useWorkTasks: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useWorkDaily: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
}));

vi.mock("@/features/intelligence/hooks", () => ({
  useMemories: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useShares: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
}));

vi.mock("@/features/executives/hooks", () => ({
  useExecutives: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useProviderStatus: () => ({
    data: { configured: false, source: "none", mode: "rules", base_url: null, default_model: null, has_api_key: false },
    isLoading: false,
    mutate: vi.fn(),
  }),
  useExecutiveRevisions: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useDepartments: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useObjectives: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useDecisionCenter: () => ({
    data: {
      decisions: [],
      connector_approvals: [],
      pending_decisions_count: 0,
      pending_connector_approvals_count: 0,
      pending_total: 0,
    },
    isLoading: false,
    mutate: vi.fn(),
  }),
  useCoordinationRuns: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useExecutiveReports: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useWorkforce: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useDeliverables: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
  useOperationalAlerts: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
}));

vi.mock("./hooks", () => ({
  useCommandSummary: () => ({
    data: {
      mode: "command",
      isolation: "strict_federated_read_only",
      organization_name: "Eldrion",
      personal: {
        workspace_id: "ws-personal",
        name: "Personal",
        slug: "personal",
        kind: "personal",
        role_key: "founder",
        counts: { agents: 0, threads: 0, kb_pages: 1, pending_approvals: 0, members: 1, policies: 9, locked_policies: 6 },
      },
      company: {
        workspace_id: "ws-company",
        name: "Eldrion HQ",
        slug: "eldrion-hq",
        kind: "company",
        role_key: "founder",
        counts: { agents: 2, threads: 3, kb_pages: 0, pending_approvals: 1, members: 1, policies: 9, locked_policies: 6 },
      },
    },
    error: undefined,
    isLoading: false,
    mutate: vi.fn(),
  }),
  useWorkspaces: () => ({
    data: [
      {
        id: "ws-company",
        organization_id: "org-1",
        organization_name: "Eldrion",
        kind: "company",
        name: "Eldrion HQ",
        slug: "eldrion-hq",
        timezone: "UTC",
        role_key: "founder",
        role_name: "Founder",
        permissions: ["workspace:read", "policies:manage"],
        is_active: true,
      },
    ],
    error: undefined,
    isLoading: false,
    mutate: vi.fn(),
  }),
  useWorkspaceDetail: () => ({
    data: {
      counts: { agents: 2, threads: 3, kb_pages: 0, pending_approvals: 1, members: 1, policies: 9, locked_policies: 6 },
    },
  }),
  useWorkspacePolicies: () => ({
    data: [
      {
        id: "pol-1",
        key: "finance.actions",
        label: "Financial actions",
        description: "Budgets, expenses, and financial operations.",
        domain: "finance",
        autonomy_level: 1,
        requires_human_approval: true,
        locked_approval: true,
        updated_at: "2027-01-01T00:00:00Z",
      },
    ],
    mutate: vi.fn(),
  }),
}));

describe("Eldrion workspace views", () => {
  it("renders federated Command cards with strict isolation notice", () => {
    render(<CommandView />);
    expect(screen.getByText("Strict workspace isolation active")).toBeTruthy();
    expect(screen.getByText("Eldrion HQ")).toBeTruthy();
    expect(screen.getByText("Personal")).toBeTruthy();
    expect(screen.getByText("Private")).toBeTruthy();
    expect(screen.getByText("Company")).toBeTruthy();
  });

  it("renders workspace tabs cleanly", () => {
    render(<WorkspaceModeView kind="company" />);
    expect(screen.getByRole("heading", { name: "Eldrion HQ" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Executive Office" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Products & projects" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Intelligence" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Governance" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Roadmap" })).toBeTruthy();
  });
});
