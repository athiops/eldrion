import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DecisionCenterPanel } from "./decision-center-panel";
import { DepartmentsOkrPanel } from "./departments-okr-panel";
import { ExecutiveRevisionsPanel } from "./executive-revisions-drawer";
import { WorkforceRunsPanel } from "./workforce-runs-panel";

const approveMock = vi.fn().mockResolvedValue({ status: "executed" });
const rejectMock = vi.fn().mockResolvedValue({ status: "rejected" });
const activateRevMock = vi.fn().mockResolvedValue({
  id: "rev-3",
  version: 3,
  provider_kind: "workspace_default",
  model_name: null,
  model_profile_ref: null,
  mandate: "Lead architecture.",
});

vi.mock("@/features/connectors/api", () => ({
  connectorsApi: {
    approve: (id: string) => approveMock(id),
    reject: (id: string) => rejectMock(id),
  },
}));

vi.mock("./api", () => ({
  executivesApi: {
    activateRevision: (execId: string, revId: string, note: string) => activateRevMock(execId, revId, note),
    createRevision: vi.fn().mockResolvedValue({ version: 3 }),
    updateObjective: vi.fn().mockResolvedValue({}),
    updateKeyResult: vi.fn().mockResolvedValue({}),
    createObjective: vi.fn().mockResolvedValue({}),
    createKeyResult: vi.fn().mockResolvedValue({}),
    archiveObjective: vi.fn().mockResolvedValue({}),
    objectiveHistory: vi.fn().mockResolvedValue([]),
    keyResultHistory: vi.fn().mockResolvedValue([]),
    proposeDecision: vi.fn().mockResolvedValue({}),
    decide: vi.fn().mockResolvedValue({}),
  },
}));

vi.mock("./hooks", () => ({
  useExecutives: () => ({
    data: [{ id: "ex-ceo", role_key: "ceo", display_name: "AI CEO", title: "CEO" }],
    isLoading: false,
    mutate: vi.fn(),
  }),
  useExecutiveRevisions: () => ({
    data: [
      {
        id: "rev-2",
        version: 2,
        provider_kind: "openrouter",
        model_name: "openai/gpt-oss-20b",
        model_profile_ref: "openai/gpt-oss-20b",
        mandate: "Lead architecture.",
        change_note: "Model switch",
        created_by_name: "Founder",
        is_active: true,
        restored_from_revision_id: null,
        created_at: "2027-01-01T00:00:00Z",
      },
      {
        id: "rev-1",
        version: 1,
        provider_kind: "workspace_default",
        model_name: null,
        model_profile_ref: null,
        mandate: "Lead architecture.",
        change_note: "Initial seed",
        created_by_name: null,
        is_active: false,
        restored_from_revision_id: null,
        created_at: "2027-01-01T00:00:00Z",
      },
    ],
    isLoading: false,
    mutate: vi.fn(),
  }),
  useDepartments: () => ({
    data: [
      {
        id: "d-eng",
        slug: "engineering",
        name: "Technology and Engineering",
        owner_display_name: "AI CTO",
        assigned_agents: 1,
        active_objectives: 1,
        pending_decisions: 0,
      },
    ],
    isLoading: false,
    mutate: vi.fn(),
  }),
  useObjectives: () => ({
    data: [
      {
        id: "obj-1",
        department_id: "d-eng",
        department_name: "Technology and Engineering",
        owner_display_name: "AI CTO",
        title: "Ship Phase 4",
        review_period: "2027-Q1",
        status: "active",
        due_date: "2026-12-31",
        evidence_summary: "",
        progress_pct: 50,
        is_overdue: true,
        archived_at: null,
        linked_project_title: "Eldrion Core",
        key_results: [],
      },
    ],
    isLoading: false,
    mutate: vi.fn(),
  }),
  useDecisionCenter: () => ({
    data: {
      decisions: [
        {
          id: "dec-1",
          title: "Q2 Cloud Budget",
          category: "finance",
          requesting_name: "AI CFO",
          requires_founder_approval: true,
          status: "pending",
        },
      ],
      connector_approvals: [
        {
          id: "apr-1",
          title: "Connect GitHub",
          kind: "connector_request",
          workspace_name: "Eldrion HQ",
          toolkit: "github",
          requested_scope: "repo:read",
          agent_name: "Ops Bot",
          link_label: null,
          status: "pending",
          is_expired: false,
          error: null,
        },
      ],
      pending_decisions_count: 1,
      pending_connector_approvals_count: 1,
      pending_total: 2,
    },
    isLoading: false,
    mutate: vi.fn(),
  }),
  useWorkforce: () => ({
    data: [
      {
        id: "ag-1",
        public_id: "ag_1",
        name: "Ops Worker",
        title: "Specialist",
        capabilities: "ops",
        adapter_type: "mailbox",
        status: "ready",
        is_orchestrator: false,
        open_handoffs: 1,
        departments: [{ department_id: "d-eng", department_name: "Engineering", role_label: "Executor", allowed_scopes: [] }],
      },
    ],
    isLoading: false,
    mutate: vi.fn(),
  }),
  useCoordinationRuns: () => ({
    data: [
      {
        id: "run-1",
        public_id: "crd_1",
        objective: "Verify backup plan",
        status: "running",
        initiator_name: "AI CEO",
        max_depth: 3,
        max_steps: 12,
        step_count: 1,
        tokens_used: 0,
        execution_budget_tokens: 50000,
        provider_calls: 0,
        conflict_summary: "",
        ceo_consolidation: "",
        created_at: "2027-01-01T00:00:00Z",
        steps: [
          {
            id: "step-1",
            from_role: "ceo",
            to_role: "cto",
            to_agent_name: null,
            handoff_id: null,
            depth: 0,
            instruction: "Audit backups",
            status: "failed",
            position: "",
            error: "Timeout",
            model_used: null,
            provider_used: null,
            blocking_objections: [],
            latency_ms: null,
          },
        ],
      },
    ],
    isLoading: false,
    mutate: vi.fn(),
  }),
  useOperationalAlerts: () => ({
    data: [
      {
        id: "al-1",
        alert_kind: "department_bottleneck",
        severity: "critical",
        entity_type: "department",
        entity_id: "d-eng",
        title: "Engineering bottleneck",
        details: "2 blocked OKRs",
        confidence: "high",
        recommended_action: "Rebalance workforce",
        responsible_role: "cto",
        requires_founder_approval: true,
        resolved_at: null,
        created_at: "2027-01-01T00:00:00Z",
      },
    ],
    isLoading: false,
    mutate: vi.fn(),
  }),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("Phase 4 Executive Office deferred Phase 3 panels", () => {
  it("3A: displays revision history and triggers rollback via activateRevision", async () => {
    render(
      <ExecutiveRevisionsPanel
        executive={{
          id: "ex-cto",
          role_key: "cto",
          title: "Chief Technology Officer",
          display_name: "AI CTO",
          reports_to_executive_id: null,
          status: "active",
          department_id: "d-eng",
          department_name: "Engineering",
          active_revision: {
            id: "rev-2",
            version: 2,
            mandate: "Lead architecture.",
            responsibilities: [],
            domain_boundaries: [],
            context_requirements: [],
            reporting_obligations: [],
            escalation_conditions: [],
            conflict_policy: "escalate_to_ceo_and_founder",
            policy_domain: "engineering",
            can_delegate_to: [],
            bound_agent_id: null,
            provider_kind: "openrouter",
            model_name: "openai/gpt-oss-20b",
            model_profile_ref: "openai/gpt-oss-20b",
            change_note: "Model switch",
            restored_from_revision_id: null,
            created_by: null,
            created_at: "2027-01-01T00:00:00Z",
          },
        }}
        providerStatus={{ configured: false, source: "none", mode: "rules", base_url: null, default_model: null, has_api_key: false }}
        onUpdated={vi.fn().mockResolvedValue(undefined)}
        onClose={vi.fn()}
      />,
    );

    expect(screen.getByText("openai/gpt-oss-20b")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Restore/i }));
    await waitFor(() => {
      expect(activateRevMock).toHaveBeenCalledWith("ex-cto", "rev-1", "Rolled back to v1");
    });
  });

  it("3B: shows overdue objective badge and real progress percentage", () => {
    render(<DepartmentsOkrPanel />);
    expect(screen.getByText("Ship Phase 4")).toBeTruthy();
    expect(screen.getByText("Overdue")).toBeTruthy();
    expect(screen.getByText("50%")).toBeTruthy();
  });

  it("3C: renders connector approvals alongside decisions and calls Demarly approval API", async () => {
    render(<DecisionCenterPanel />);
    expect(screen.getByText("Q2 Cloud Budget")).toBeTruthy();
    expect(screen.getByText("Connect GitHub")).toBeTruthy();
    expect(screen.getByText("repo:read")).toBeTruthy();

    const approveButtons = screen.getAllByRole("button", { name: "Approve" });
    expect(approveButtons.length).toBe(2);
    fireEvent.click(approveButtons[1]);
    await waitFor(() => {
      expect(approveMock).toHaveBeenCalledWith("apr-1");
    });
  });

  it("Phase 5: shows autonomy level selector and proactive intelligence findings with retry/dispatch", () => {
    render(<WorkforceRunsPanel />);
    expect(screen.getByText("Engineering bottleneck")).toBeTruthy();
    expect(screen.getByText("Recommended: Rebalance workforce")).toBeTruthy();
    expect(screen.getByText("Founder approval")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Retry/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Dispatch/i })).toBeTruthy();
    expect(screen.getAllByText("Ops Worker").length).toBeGreaterThanOrEqual(1);
  });
});
