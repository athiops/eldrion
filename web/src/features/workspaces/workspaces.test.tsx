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
  useCeoPicture: () => ({ data: undefined, isLoading: false, mutate: vi.fn() }),
  useExecutiveAudit: () => ({ data: [], isLoading: false, mutate: vi.fn() }),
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
      company_operations: {
        priorities: [{ id: "p1", title: "Ship Eldrion v2", status: "active", department_name: "Engineering", due_date: "2027-01-15" }],
        active_projects: [{ id: "pr1", title: "Core Platform", status: "active", priority: "critical", target_date: "2027-01-20" }],
        workforce: { total_agents: 2, busy_agents: 1, open_handoffs: 2 },
        pending_decisions: 1,
        pending_connector_approvals: 1,
        alerts: [{ id: "al1", alert_kind: "overdue_task", severity: "critical", title: "Overdue audit", recommended_action: "Assign owner", requires_founder_approval: false }],
        recent_deliverables: [{ id: "dl1", kind: "strategy_doc", title: "Q1 Plan", status: "in_review", created_at: "2027-01-01T00:00:00Z" }],
        upcoming_deadlines: [{ kind: "milestone", title: "Beta cutoff", due_date: "2027-01-10", status: "open" }],
      },
      personal_overview: {
        focus_open: [{ id: "f1", title: "Read distributed systems paper", item_kind: "focus", day_date: "2027-01-01" }],
        upcoming_deadlines: [],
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
    expect(screen.getByText("Ship Eldrion v2")).toBeTruthy();
    expect(screen.getByText("Overdue audit")).toBeTruthy();
    expect(screen.getByText("Core Platform")).toBeTruthy();
    expect(screen.getByText("Read distributed systems paper")).toBeTruthy();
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
