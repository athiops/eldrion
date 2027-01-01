import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { GrowthRevenueView } from "./revenue-view";

afterEach(() => cleanup());

vi.mock("swr", () => ({
  default: (key: string) => {
    if (key === "/growth/founder-brief") {
      return {
        data: {
          actual_revenue: {
            booked_usd: 10000,
            invoiced_usd: 5000,
            collected_usd: 5000,
            receivables_usd: 0,
            overdue_invoices: 0,
            gross_margin_usd: 7000,
            gross_margin_pct: 70,
            simulated_excluded_usd: 99000,
          },
          below_target_offers_count: 0,
          renewals_due_30d: 0,
          ranked_actions: [{ priority: 2, kind: "approve_outreach", title: "Approve Hiver pilot email" }],
        },
      };
    }
    return { data: [] };
  },
}));

describe("GrowthRevenueView", () => {
  it("displays separated actual revenue and excludes simulated totals from commercial figures", () => {
    render(<GrowthRevenueView />);
    expect(screen.getByText("$10,000")).toBeTruthy();
    expect(screen.getByText("70%")).toBeTruthy();
    expect(screen.getByText("$99,000")).toBeTruthy();
    expect(screen.getByText("Approve Hiver pilot email")).toBeTruthy();
  });
});
