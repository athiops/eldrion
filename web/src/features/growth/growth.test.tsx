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
    if (key.startsWith("/growth/prospects?")) {
      return {
        data: {
          total: 1,
          counts_by_geography: { bengaluru: 1 },
          counts_by_qualification: { priority_a: 1 },
          stale_count: 0,
          verified_contacts_count: 1,
          items: [
            {
              id: "p1",
              name: "Hiver",
              website: "https://hiverhq.com",
              geography_bucket: "bengaluru",
              location: "Bengaluru, India",
              industry: "B2B SaaS / AI",
              company_size: "200-500",
              company_description: "AI customer service",
              evidence_summary: "Active Bengaluru AI hiring",
              analyst_hypothesis: "Audit hypothesis",
              source_url: "https://hiverhq.com/careers",
              official_contact_channel: "https://hiverhq.com/careers",
              verified_public_contact: "jobs@hiverhq.com",
              contact_verification_status: "verified",
              decision_maker_role: "VP Engineering",
              recommended_offer_key: "ai-workflow-engineering",
              recommended_offer_name: "AI & Workflow Engineering",
              recommended_offer_price_inr: 175000,
              recommended_offer_margin_inr_pct: 64,
              qualification_status: "priority_a",
              total_score_100: 76,
              score_breakdown: { factors: [] },
              evidence_freshness_status: "fresh",
              evidence_age_days: 0,
              recommended_next_action: "Founder reviews dossier",
              research_status: "blocked_provider",
              latest_execution_mode: "provider_blocked",
              claims_count: 1,
              conflicts_count: 0,
            },
          ],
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
    expect(screen.getByText("Prospect Intelligence")).toBeTruthy();
  });
});
