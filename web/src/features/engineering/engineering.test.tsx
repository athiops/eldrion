import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";

import { ProductEngineeringView } from "./engineering-view";

afterEach(() => cleanup());

let mockProductsError: ApiError | null = null;

vi.mock("swr", () => ({
  default: (key: string | null) => {
    if (key === "/engineering/integrations") {
      return { data: { github: "blocked_unconfigured", vercel: "blocked_unconfigured" }, mutate: vi.fn() };
    }
    if (key === "/engineering/products") {
      if (mockProductsError) return { data: undefined, error: mockProductsError, isLoading: false, mutate: vi.fn() };
      return {
        data: [
          {
            id: "prod-1",
            public_id: "prd_1",
            name: "Eldrion CLI",
            summary: "Local status CLI",
            target_users: "Founders",
            problem_statement: "Visibility",
            mvp_scope: "Read-only checks",
            repo_url: "",
            branch_name: "main",
            lifecycle_stage: "development",
            health_status: "healthy",
            owner_name: "CPO",
            owner_role: "cpo",
            artifact_count: 2,
            open_issues: 1,
            release_count: 0,
            growth_pipeline_item_id: null,
            created_at: "2027-01-01T00:00:00Z",
          },
        ],
        isLoading: false,
        mutate: vi.fn(),
      };
    }
    return { data: [], isLoading: false, mutate: vi.fn() };
  },
}));

describe("ProductEngineeringView", () => {
  it("renders product portfolio and external integration status honestly", () => {
    mockProductsError = null;
    render(<ProductEngineeringView />);
    expect(screen.getByText("Product engineering & innovation")).toBeTruthy();
    expect(screen.getByText("External engineering integrations")).toBeTruthy();
    expect(screen.getByText("Eldrion CLI")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Bootstrap 9 specialists" })).toBeTruthy();
  });

  it("shows Eldrion HQ workspace gate when Personal workspace gets 403", () => {
    mockProductsError = new ApiError(403, "company_workspace_required", "Company workspace required.");
    render(<ProductEngineeringView />);
    expect(screen.getByText("Company workspace required")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Switch to Eldrion HQ" })).toBeTruthy();
  });
});
