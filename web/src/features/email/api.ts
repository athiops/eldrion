import { api } from "@/lib/api";

import type {
  EmailAccount,
  EmailDraft,
  EmailFollowup,
  EmailOAuthStatus,
  EmailPriority,
  EmailProvider,
  EmailSendResult,
  EmailThread,
  EmailThreadDetail,
  EmailTone,
  FollowupStatus,
} from "./types";

export const emailApi = {
  oauthStatus: () => api.get<EmailOAuthStatus>("/email/oauth-status"),
  accounts: () => api.get<EmailAccount[]>("/email/accounts"),
  connectAccount: (body: {
    provider: EmailProvider;
    address: string;
    display_name?: string;
    scopes?: string[];
    oauth_token?: string;
  }) => api.post<EmailAccount>("/email/accounts", body),
  disconnectAccount: (id: string) => api.del<void>(`/email/accounts/${encodeURIComponent(id)}`),
  threads: (priority?: EmailPriority | "all") => {
    const qs = priority && priority !== "all" ? `?priority=${encodeURIComponent(priority)}` : "";
    return api.get<EmailThread[]>(`/email/threads${qs}`);
  },
  thread: (id: string) => api.get<EmailThreadDetail>(`/email/threads/${encodeURIComponent(id)}`),
  escalateEnquiry: (threadId: string) =>
    api.post<{ id: string; stage: string; title?: string }>(
      `/email/threads/${encodeURIComponent(threadId)}/escalate-enquiry`,
    ),
  drafts: () => api.get<EmailDraft[]>("/email/drafts"),
  createDraft: (body: {
    account_id: string;
    thread_id?: string | null;
    recipient: string;
    subject: string;
    tone: EmailTone;
    custom_note?: string;
    body_text?: string;
    idempotency_key?: string;
  }) => api.post<EmailDraft>("/email/drafts", body),
  updateDraft: (id: string, body: { subject?: string; body_text?: string; tone?: EmailTone }) =>
    api.patch<EmailDraft>(`/email/drafts/${encodeURIComponent(id)}`, body),
  submitDraftApproval: (id: string) =>
    api.post<EmailDraft>(`/email/drafts/${encodeURIComponent(id)}/submit-approval`),
  sendDraft: (id: string) => api.post<EmailSendResult>(`/email/drafts/${encodeURIComponent(id)}/send`),
  followups: () => api.get<EmailFollowup[]>("/email/followups"),
  createFollowup: (body: { account_id: string; thread_id: string; promised_action: string; due_date: string }) =>
    api.post<EmailFollowup>("/email/followups", body),
  updateFollowup: (id: string, status: FollowupStatus) =>
    api.patch<EmailFollowup>(`/email/followups/${encodeURIComponent(id)}`, { status }),
};
