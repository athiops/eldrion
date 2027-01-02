export type EmailProvider = "gmail" | "outlook" | "local_test";
export type EmailPriority = "urgent" | "important" | "requires_reply" | "follow_up" | "informational" | "low_priority";
export type EmailTone = "professional" | "formal" | "friendly" | "concise" | "technical" | "client_facing" | "academic";
export type FollowupStatus = "open" | "drafted" | "completed" | "cancelled";

export interface EmailOAuthStatus {
  providers: {
    gmail: "configured" | "blocked_unconfigured";
    outlook: "configured" | "blocked_unconfigured";
  };
  specialists: Array<{ name: string; role?: string; description?: string }> | string[];
}

export interface EmailAccount {
  id: string;
  provider: EmailProvider;
  address: string;
  display_name: string;
  scopes: string[];
  status: string;
  has_credentials: boolean;
  last_sync_at: string | null;
  created_at: string;
}

export interface EmailThread {
  id: string;
  account_id: string;
  account_address: string;
  account_provider: EmailProvider;
  provider_thread_id: string;
  subject: string;
  category: string;
  priority: EmailPriority;
  status: string;
  opportunity_detected: boolean;
  is_phishing_suspect: boolean;
  summary?: string;
  last_message_at: string;
}

export interface EmailMessage {
  id: string;
  thread_id: string;
  direction: "inbound" | "outbound";
  sender: string;
  recipients: string[];
  subject: string;
  body_text: string;
  received_at: string;
}

export interface EmailThreadDetail extends EmailThread {
  messages: EmailMessage[];
}

export interface EmailDraft {
  id: string;
  account_id: string;
  thread_id: string | null;
  sending_account: string;
  sending_provider: EmailProvider;
  recipient: string;
  subject: string;
  tone: EmailTone;
  body_text: string;
  status: string;
  approval_id: string | null;
  approval_status: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface EmailSendResult {
  id: string;
  status: string;
  sent?: boolean;
  duplicate_prevented?: boolean;
  provider_status?: string;
  transport?: string;
  sending_account?: string;
  message?: string;
}

export interface EmailFollowup {
  id: string;
  account_id: string;
  account_address: string;
  thread_id: string;
  thread_subject: string;
  promised_action: string;
  due_date: string;
  status: FollowupStatus;
}
