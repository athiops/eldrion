import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { EmailIntelligenceView } from "./email-view";

afterEach(() => cleanup());

vi.mock("@/features/workspaces/hooks", () => ({
  useWorkspaces: () => ({
    data: [{ id: "ws-1", name: "Personal", kind: "personal", is_active: true, role_name: "Owner", role_key: "owner", permissions: [] }],
  }),
}));

vi.mock("swr", () => ({
  default: (key: string | null) => {
    if (key === "/email/oauth-status") {
      return {
        data: {
          providers: { gmail: "blocked_unconfigured", outlook: "blocked_unconfigured" },
          specialists: ["Email Monitoring Agent"],
        },
        mutate: vi.fn(),
      };
    }
    if (key === "/email/accounts") {
      return {
        data: [
          {
            id: "acc-1",
            provider: "gmail",
            address: "me@personal.test",
            display_name: "Personal",
            scopes: ["mail.read"],
            status: "pending_oauth",
            has_credentials: false,
            last_sync_at: null,
            created_at: "2027-01-01T00:00:00Z",
          },
        ],
        mutate: vi.fn(),
      };
    }
    if (key?.startsWith("/email/threads")) {
      return {
        data: [
          {
            id: "thr-1",
            account_id: "acc-1",
            account_address: "me@personal.test",
            account_provider: "gmail",
            provider_thread_id: "p1",
            subject: "University deadline reminder",
            category: "education",
            priority: "important",
            status: "open",
            opportunity_detected: false,
            is_phishing_suspect: false,
            last_message_at: "2027-01-01T00:00:00Z",
          },
        ],
        isLoading: false,
        mutate: vi.fn(),
      };
    }
    if (key === "/email/drafts") return { data: [], mutate: vi.fn() };
    if (key === "/email/followups") return { data: [], mutate: vi.fn() };
    return { data: null, isLoading: false, mutate: vi.fn() };
  },
}));

describe("EmailIntelligenceView", () => {
  it("renders workspace identity, honest OAuth blocked banner, and inbox thread", () => {
    render(<EmailIntelligenceView />);
    expect(screen.getByText("Personal private identity")).toBeTruthy();
    expect(screen.getByText("Live OAuth email providers are not configured")).toBeTruthy();
    expect(screen.getByText("University deadline reminder")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Urgent" }));
    expect(screen.getByRole("button", { name: "Urgent" })).toBeTruthy();
  });
});
