"use client";

import { AlertTriangle, CheckCircle2, Mail, Plus, Send, ShieldAlert, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelBody, PanelDescription, PanelHeader, PanelTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Notice } from "@/components/ui/notice";
import { Page } from "@/components/ui/page";
import { PageHeader } from "@/components/ui/page-header";
import { SkeletonRows } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/ui/status-pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsPanel, TabsTab } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useWorkspaces } from "@/features/workspaces/hooks";
import { isApiError } from "@/lib/api";

import { emailApi } from "./api";
import type { EmailPriority, EmailProvider, EmailTone, FollowupStatus } from "./types";

const PRIORITIES: Array<{ value: EmailPriority | "all"; label: string }> = [
  { value: "all", label: "All" },
  { value: "urgent", label: "Urgent" },
  { value: "important", label: "Important" },
  { value: "requires_reply", label: "Requires reply" },
  { value: "follow_up", label: "Follow-up" },
  { value: "informational", label: "Informational" },
  { value: "low_priority", label: "Low priority" },
];

const TONES: EmailTone[] = ["professional", "formal", "friendly", "concise", "technical", "client_facing", "academic"];

export function EmailIntelligenceView() {
  const { data: workspaces } = useWorkspaces();
  const activeWs = workspaces?.find((w) => w.is_active) ?? null;
  const isCompany = activeWs?.kind === "company";

  const [priority, setPriority] = useState<EmailPriority | "all">("all");
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ tone: "neutral" | "danger" | "attention"; title: string; detail: string } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  // Connect account form state
  const [accProvider, setAccProvider] = useState<EmailProvider>("gmail");
  const [accAddress, setAccAddress] = useState("");
  const [accDisplay, setAccDisplay] = useState("");
  const [accToken, setAccToken] = useState("");

  // Draft form state
  const [draftAccountId, setDraftAccountId] = useState("");
  const [draftThreadId, setDraftThreadId] = useState<string | null>(null);
  const [draftRecipient, setDraftRecipient] = useState("");
  const [draftSubject, setDraftSubject] = useState("");
  const [draftTone, setDraftTone] = useState<EmailTone>("professional");
  const [draftBody, setDraftBody] = useState("");

  // Inline draft edit
  const [editingDraftId, setEditingDraftId] = useState<string | null>(null);
  const [editingBody, setEditingBody] = useState("");

  // Follow-up form state
  const [fuAction, setFuAction] = useState("");
  const [fuDue, setFuDue] = useState("");

  const oauth = useSWR("/email/oauth-status", () => emailApi.oauthStatus());
  const accounts = useSWR("/email/accounts", () => emailApi.accounts());
  const threads = useSWR(`/email/threads?priority=${priority}`, () => emailApi.threads(priority));
  const threadDetail = useSWR(
    selectedThreadId ? `/email/threads/${selectedThreadId}` : null,
    () => emailApi.thread(selectedThreadId!),
  );
  const drafts = useSWR("/email/drafts", () => emailApi.drafts());
  const followups = useSWR("/email/followups", () => emailApi.followups());

  const showError = (title: string, err: unknown) => {
    setFeedback({
      tone: "danger",
      title,
      detail: isApiError(err) ? err.message : "Request failed. Verify API connectivity and active workspace.",
    });
  };

  const handleConnect = async (e: FormEvent) => {
    e.preventDefault();
    if (!accAddress.trim()) return;
    setBusyId("connect");
    setFeedback(null);
    try {
      await emailApi.connectAccount({
        provider: accProvider,
        address: accAddress.trim(),
        display_name: accDisplay.trim() || undefined,
        oauth_token: accToken.trim() || undefined,
      });
      setAccAddress("");
      setAccDisplay("");
      setAccToken("");
      await accounts.mutate();
      setFeedback({ tone: "neutral", title: "Account saved", detail: "Account registered inside the active workspace only." });
    } catch (err) {
      showError("Could not connect account", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleDisconnect = async (id: string) => {
    setBusyId(id);
    setFeedback(null);
    try {
      await emailApi.disconnectAccount(id);
      await accounts.mutate();
      setFeedback({ tone: "neutral", title: "Account disconnected", detail: "Stored credentials removed for this mailbox." });
    } catch (err) {
      showError("Could not disconnect account", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateDraft = async (e: FormEvent) => {
    e.preventDefault();
    const accountId = draftAccountId || accounts.data?.[0]?.id;
    if (!accountId || !draftRecipient.trim() || !draftSubject.trim()) return;
    setBusyId("create-draft");
    setFeedback(null);
    try {
      await emailApi.createDraft({
        account_id: accountId,
        thread_id: draftThreadId,
        recipient: draftRecipient.trim(),
        subject: draftSubject.trim(),
        tone: draftTone,
        body_text: draftBody.trim() || undefined,
      });
      setDraftRecipient("");
      setDraftSubject("");
      setDraftBody("");
      setDraftThreadId(null);
      await drafts.mutate();
      setFeedback({ tone: "neutral", title: "Draft created", detail: "Review, edit, and submit for founder approval before sending." });
    } catch (err) {
      showError("Could not create draft", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleSaveDraftEdit = async (id: string) => {
    setBusyId(id);
    setFeedback(null);
    try {
      await emailApi.updateDraft(id, { body_text: editingBody });
      setEditingDraftId(null);
      await drafts.mutate();
      setFeedback({ tone: "neutral", title: "Draft updated", detail: "Saved draft edits in active workspace." });
    } catch (err) {
      showError("Could not update draft", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleSubmitApproval = async (id: string) => {
    setBusyId(id);
    setFeedback(null);
    try {
      await emailApi.submitDraftApproval(id);
      await drafts.mutate();
      setFeedback({ tone: "neutral", title: "Submitted for founder approval", detail: "Pending approval created in Connectors / Approvals." });
    } catch (err) {
      showError("Could not submit approval", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleSendDraft = async (id: string) => {
    setBusyId(id);
    setFeedback(null);
    try {
      const res = await emailApi.sendDraft(id);
      await drafts.mutate();
      if (res.sent) {
        setFeedback({
          tone: "neutral",
          title: res.transport === "local_test_simulator" ? "Recorded via local test simulator" : "Email sent",
          detail: `Sent from ${res.sending_account ?? "account"}.`,
        });
      } else {
        setFeedback({
          tone: "attention",
          title: `Send blocked (${res.provider_status ?? "not_sent"})`,
          detail: res.message ?? "Live OAuth outbound API transport is not connected.",
        });
      }
    } catch (err) {
      showError("Send rejected", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleEscalate = async (threadId: string) => {
    setBusyId(threadId);
    setFeedback(null);
    try {
      const lead = await emailApi.escalateEnquiry(threadId);
      setFeedback({ tone: "neutral", title: "Escalated to Growth pipeline", detail: `Created pipeline item (${lead.stage}).` });
    } catch (err) {
      showError("Could not escalate enquiry", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateFollowup = async (e: FormEvent) => {
    e.preventDefault();
    const detail = threadDetail.data;
    if (!detail || !fuAction.trim() || !fuDue) return;
    setBusyId("fu-create");
    setFeedback(null);
    try {
      await emailApi.createFollowup({
        account_id: detail.account_id,
        thread_id: detail.id,
        promised_action: fuAction.trim(),
        due_date: fuDue,
      });
      setFuAction("");
      setFuDue("");
      await followups.mutate();
      setFeedback({ tone: "neutral", title: "Follow-up tracked", detail: "Added to active workspace follow-up list." });
    } catch (err) {
      showError("Could not create follow-up", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleFollowupStatus = async (id: string, status: FollowupStatus) => {
    setBusyId(id);
    setFeedback(null);
    try {
      await emailApi.updateFollowup(id, status);
      await followups.mutate();
    } catch (err) {
      showError("Could not update follow-up", err);
    } finally {
      setBusyId(null);
    }
  };

  const gmailStatus = oauth.data?.providers.gmail ?? "blocked_unconfigured";
  const outlookStatus = oauth.data?.providers.outlook ?? "blocked_unconfigured";
  const allBlocked = gmailStatus !== "configured" && outlookStatus !== "configured";

  return (
    <Page>
      <PageHeader
        slug={isCompany ? "Company email" : "Personal email"}
        title="Email intelligence"
        description={
          activeWs
            ? `Isolated inbox, triage, reply drafting, and follow-ups for ${activeWs.name}. Personal and Eldrion HQ mailboxes never cross-use identities.`
            : "Isolated mailbox triage, grounded reply drafting, and approval-gated sending."
        }
        actions={
          activeWs ? (
            <Badge variant="strong">{isCompany ? "Eldrion HQ identity" : "Personal private identity"}</Badge>
          ) : null
        }
      />

      <div className="flex flex-col gap-5">
        {feedback ? (
          <Notice
            tone={feedback.tone}
            title={feedback.title}
            action={<Button size="sm" variant="secondary" onClick={() => setFeedback(null)}>Dismiss</Button>}
          >
            {feedback.detail}
          </Notice>
        ) : null}

        <Notice
          tone={allBlocked ? "attention" : "neutral"}
          title={allBlocked ? "Live OAuth email providers are not configured" : "OAuth provider configuration status"}
        >
          <div className="flex flex-wrap items-center gap-3 text-caption">
            <span className="inline-flex items-center gap-1.5">
              Gmail: <StatusPill status={gmailStatus === "configured" ? "connected" : "offline"} label={gmailStatus === "configured" ? "Configured" : "Blocked"} variant="plain" />
            </span>
            <span className="inline-flex items-center gap-1.5">
              Outlook: <StatusPill status={outlookStatus === "configured" ? "connected" : "offline"} label={outlookStatus === "configured" ? "Configured" : "Blocked"} variant="plain" />
            </span>
            <span className="text-muted-foreground">
              Drafting, classification, follow-ups, and founder approval gates work locally. Real Gmail/Outlook sending requires live OAuth credentials and outbound API transport.
            </span>
          </div>
        </Notice>

        <Tabs defaultValue="inbox">
          <TabsList>
            <TabsTab value="inbox">Inbox ({threads.data?.length ?? 0})</TabsTab>
            <TabsTab value="drafts">Drafts ({drafts.data?.length ?? 0})</TabsTab>
            <TabsTab value="followups">Follow-ups ({followups.data?.length ?? 0})</TabsTab>
            <TabsTab value="accounts">Accounts ({accounts.data?.length ?? 0})</TabsTab>
            <TabsTab value="specialists">Specialists</TabsTab>
          </TabsList>

          <TabsPanel value="inbox" className="pt-5">
            <div className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter threads by priority">
                {PRIORITIES.map((p) => (
                  <Button
                    key={p.value}
                    size="sm"
                    variant={priority === p.value ? "primary" : "secondary"}
                    onClick={() => setPriority(p.value)}
                  >
                    {p.label}
                  </Button>
                ))}
              </div>

              {threads.error && !threads.data ? (
                <Notice tone="danger" title="Could not load inbox threads" action={<Button size="sm" variant="secondary" onClick={() => void threads.mutate()}>Retry</Button>}>
                  {isApiError(threads.error) ? threads.error.message : "Verify the API is running."}
                </Notice>
              ) : threads.isLoading ? (
                <SkeletonRows rows={4} />
              ) : !threads.data?.length ? (
                <EmptyState
                  icon={<Mail className="size-5" aria-hidden="true" />}
                  title="No email threads in this workspace"
                  description="Connect a mailbox under Accounts and ingest messages to triage priorities, flag phishing, and draft grounded replies."
                />
              ) : (
                <div className="grid gap-5 lg:grid-cols-2">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Subject</TableHead>
                        <TableHead>Priority</TableHead>
                        <TableHead>Flags</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {threads.data.map((t) => (
                        <TableRow
                          key={t.id}
                          className="cursor-pointer"
                          onClick={() => setSelectedThreadId(t.id)}
                          aria-selected={selectedThreadId === t.id}
                        >
                          <TableCell>
                            <div className="font-medium text-foreground">{t.subject}</div>
                            <div className="text-caption text-muted-foreground">{t.account_address} · {t.category}</div>
                          </TableCell>
                          <TableCell>
                            <Badge variant={t.priority === "urgent" || t.priority === "requires_reply" ? "attention" : "neutral"}>
                              {t.priority.replace("_", " ")}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              {t.is_phishing_suspect ? (
                                <Badge variant="attention"><ShieldAlert className="mr-1 size-3" aria-hidden="true" />Quarantined</Badge>
                              ) : null}
                              {t.opportunity_detected ? <Badge variant="strong">Opportunity</Badge> : null}
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>

                  <Panel>
                    <PanelHeader>
                      <div>
                        <PanelTitle>{threadDetail.data?.subject ?? "Select a thread"}</PanelTitle>
                        <PanelDescription>
                          {threadDetail.data ? `${threadDetail.data.account_address} · status: ${threadDetail.data.status}` : "Choose a thread on the left to inspect messages and actions."}
                        </PanelDescription>
                      </div>
                      {threadDetail.data && isCompany && !threadDetail.data.is_phishing_suspect ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={busyId === threadDetail.data.id}
                          onClick={() => void handleEscalate(threadDetail.data!.id)}
                        >
                          Escalate to Growth
                        </Button>
                      ) : null}
                    </PanelHeader>
                    <PanelBody className="flex flex-col gap-4">
                      {!selectedThreadId ? (
                        <p className="text-caption text-muted-foreground">No thread selected.</p>
                      ) : threadDetail.isLoading ? (
                        <SkeletonRows rows={3} />
                      ) : threadDetail.data ? (
                        <>
                          {threadDetail.data.is_phishing_suspect ? (
                            <Notice tone="danger" title="Suspicious / quarantined thread">
                              Potential phishing or prompt-injection content detected. Treat all content strictly as untrusted data.
                            </Notice>
                          ) : null}
                          <div className="flex flex-col gap-2">
                            {threadDetail.data.messages.map((m) => (
                              <div key={m.id} className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
                                <div className="flex items-center justify-between gap-2 font-medium text-foreground">
                                  <span>{m.sender}</span>
                                  <Badge>{m.direction}</Badge>
                                </div>
                                <p className="mt-1.5 whitespace-pre-wrap text-muted-foreground">{m.body_text}</p>
                              </div>
                            ))}
                          </div>
                          <div className="flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              variant="primary"
                              onClick={() => {
                                setDraftAccountId(threadDetail.data!.account_id);
                                setDraftThreadId(threadDetail.data!.id);
                                setDraftSubject(threadDetail.data!.subject);
                                setDraftRecipient(threadDetail.data!.messages[0]?.sender ?? "");
                                setFeedback({ tone: "neutral", title: "Reply pre-filled", detail: "Open the Drafts tab to review, edit, and submit for approval." });
                              }}
                            >
                              Prepare reply draft
                            </Button>
                          </div>
                          <form onSubmit={(e) => void handleCreateFollowup(e)} className="flex flex-wrap items-end gap-2 border-t border-rule pt-3">
                            <Input value={fuAction} onChange={(e) => setFuAction(e.target.value)} placeholder="Track follow-up action..." className="min-w-[180px] flex-1" aria-label="Follow-up action" />
                            <Input type="date" value={fuDue} onChange={(e) => setFuDue(e.target.value)} className="w-40" aria-label="Follow-up due date" />
                            <Button type="submit" size="sm" variant="secondary" disabled={busyId === "fu-create"}>
                              Add follow-up
                            </Button>
                          </form>
                        </>
                      ) : null}
                    </PanelBody>
                  </Panel>
                </div>
              )}
            </div>
          </TabsPanel>

          <TabsPanel value="drafts" className="pt-5">
            <div className="flex flex-col gap-5">
              <Panel>
                <PanelHeader>
                  <PanelTitle>Create reply draft</PanelTitle>
                  <PanelDescription>Every outbound email requires explicit founder approval before sending.</PanelDescription>
                </PanelHeader>
                <PanelBody>
                  <form onSubmit={(e) => void handleCreateDraft(e)} className="grid gap-3 md:grid-cols-2">
                    <select
                      className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground"
                      value={draftAccountId}
                      onChange={(e) => setDraftAccountId(e.target.value)}
                      aria-label="Sending account"
                    >
                      <option value="">Select sending account...</option>
                      {(accounts.data ?? []).map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.address} ({a.provider})
                        </option>
                      ))}
                    </select>
                    <select
                      className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground"
                      value={draftTone}
                      onChange={(e) => setDraftTone(e.target.value as EmailTone)}
                      aria-label="Tone"
                    >
                      {TONES.map((t) => (
                        <option key={t} value={t}>{t.replace("_", " ")}</option>
                      ))}
                    </select>
                    <Input value={draftRecipient} onChange={(e) => setDraftRecipient(e.target.value)} placeholder="Recipient email address" aria-label="Recipient" />
                    <Input value={draftSubject} onChange={(e) => setDraftSubject(e.target.value)} placeholder="Subject" aria-label="Subject" />
                    <div className="md:col-span-2">
                      <Textarea value={draftBody} onChange={(e) => setDraftBody(e.target.value)} rows={3} placeholder="Optional body text (leave blank for grounded template draft)" aria-label="Draft body" />
                    </div>
                    <div>
                      <Button type="submit" size="sm" variant="primary" disabled={busyId === "create-draft" || !accounts.data?.length}>
                        <Plus className="mr-1 size-4" aria-hidden="true" />Create draft
                      </Button>
                    </div>
                  </form>
                </PanelBody>
              </Panel>

              {!drafts.data?.length ? (
                <EmptyState title="No drafts yet" description="Drafts created here stay isolated to the active workspace until founder-approved." />
              ) : (
                <div className="flex flex-col gap-3">
                  {drafts.data.map((d) => (
                    <Panel key={d.id}>
                      <PanelHeader>
                        <div>
                          <PanelTitle>{d.subject}</PanelTitle>
                          <PanelDescription>From {d.sending_account} ({d.sending_provider}) to {d.recipient} · tone: {d.tone}</PanelDescription>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant={d.status === "sent" ? "strong" : "neutral"}>{d.status}</Badge>
                          {d.approval_status ? <Badge>{`approval: ${d.approval_status}`}</Badge> : null}
                        </div>
                      </PanelHeader>
                      <PanelBody className="flex flex-col gap-3">
                        {editingDraftId === d.id ? (
                          <div className="flex flex-col gap-2">
                            <Textarea value={editingBody} onChange={(e) => setEditingBody(e.target.value)} rows={4} aria-label="Edit draft body" />
                            <div className="flex gap-2">
                              <Button size="sm" variant="primary" disabled={busyId === d.id} onClick={() => void handleSaveDraftEdit(d.id)}>Save</Button>
                              <Button size="sm" variant="secondary" onClick={() => setEditingDraftId(null)}>Cancel</Button>
                            </div>
                          </div>
                        ) : (
                          <p className="whitespace-pre-wrap text-small text-muted-foreground">{d.body_text}</p>
                        )}
                        <div className="flex flex-wrap gap-2">
                          {d.status !== "sent" ? (
                            <>
                              <Button size="sm" variant="secondary" onClick={() => { setEditingDraftId(d.id); setEditingBody(d.body_text); }}>Edit</Button>
                              {!d.approval_id ? (
                                <Button size="sm" variant="secondary" disabled={busyId === d.id} onClick={() => void handleSubmitApproval(d.id)}>
                                  <CheckCircle2 className="mr-1 size-4" aria-hidden="true" />Submit for approval
                                </Button>
                              ) : null}
                              <Button size="sm" variant="primary" disabled={busyId === d.id} onClick={() => void handleSendDraft(d.id)}>
                                <Send className="mr-1 size-4" aria-hidden="true" />Send
                              </Button>
                            </>
                          ) : null}
                        </div>
                      </PanelBody>
                    </Panel>
                  ))}
                </div>
              )}
            </div>
          </TabsPanel>

          <TabsPanel value="followups" className="pt-5">
            {!followups.data?.length ? (
              <EmptyState title="No follow-ups scheduled" description="Open an inbox thread to track promised actions and due dates." />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Action</TableHead>
                    <TableHead>Thread</TableHead>
                    <TableHead>Due</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Update</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {followups.data.map((f) => (
                    <TableRow key={f.id}>
                      <TableCell className="font-medium text-foreground">{f.promised_action}</TableCell>
                      <TableCell className="text-caption text-muted-foreground">{f.thread_subject}</TableCell>
                      <TableCell className="tabular text-caption">{f.due_date}</TableCell>
                      <TableCell><Badge>{f.status}</Badge></TableCell>
                      <TableCell className="text-right">
                        <div className="inline-flex gap-1.5">
                          {f.status !== "completed" ? (
                            <Button size="sm" variant="secondary" disabled={busyId === f.id} onClick={() => void handleFollowupStatus(f.id, "completed")}>
                              Complete
                            </Button>
                          ) : null}
                          {f.status === "open" ? (
                            <Button size="sm" variant="secondary" disabled={busyId === f.id} onClick={() => void handleFollowupStatus(f.id, "cancelled")}>
                              Cancel
                            </Button>
                          ) : null}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </TabsPanel>

          <TabsPanel value="accounts" className="pt-5">
            <div className="flex flex-col gap-5">
              <Panel>
                <PanelHeader>
                  <PanelTitle>Connect mailbox</PanelTitle>
                  <PanelDescription>Credentials are encrypted server-side and never returned to the browser or agents.</PanelDescription>
                </PanelHeader>
                <PanelBody>
                  <form onSubmit={(e) => void handleConnect(e)} className="grid gap-3 md:grid-cols-2">
                    <select
                      className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground"
                      value={accProvider}
                      onChange={(e) => setAccProvider(e.target.value as EmailProvider)}
                      aria-label="Provider"
                    >
                      <option value="gmail">Gmail</option>
                      <option value="outlook">Microsoft Outlook</option>
                      <option value="local_test">Local test mailbox</option>
                    </select>
                    <Input value={accAddress} onChange={(e) => setAccAddress(e.target.value)} placeholder="address@domain.com" aria-label="Email address" />
                    <Input value={accDisplay} onChange={(e) => setAccDisplay(e.target.value)} placeholder="Display name (optional)" aria-label="Display name" />
                    <Input type="password" value={accToken} onChange={(e) => setAccToken(e.target.value)} placeholder="OAuth token (optional)" aria-label="OAuth token" />
                    <div>
                      <Button type="submit" size="sm" variant="primary" disabled={busyId === "connect"}>Connect mailbox</Button>
                    </div>
                  </form>
                </PanelBody>
              </Panel>

              {!accounts.data?.length ? (
                <EmptyState title="No connected mailboxes" description="Connect a Personal or Eldrion HQ mailbox above." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Address</TableHead>
                      <TableHead>Provider</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Credentials</TableHead>
                      <TableHead className="text-right">Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {accounts.data.map((a) => (
                      <TableRow key={a.id}>
                        <TableCell className="font-medium text-foreground">{a.address}</TableCell>
                        <TableCell><Badge>{a.provider}</Badge></TableCell>
                        <TableCell><StatusPill status={a.status === "connected" ? "connected" : "offline"} label={a.status} variant="plain" /></TableCell>
                        <TableCell className="text-caption">{a.has_credentials ? "Stored encrypted" : "None"}</TableCell>
                        <TableCell className="text-right">
                          <Button size="sm" variant="secondary" disabled={busyId === a.id || a.status === "disconnected"} onClick={() => void handleDisconnect(a.id)}>
                            <Trash2 className="mr-1 size-3.5" aria-hidden="true" />Disconnect
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </div>
          </TabsPanel>

          <TabsPanel value="specialists" className="pt-5">
            <Panel>
              <PanelHeader>
                <PanelTitle>Email specialist agents</PanelTitle>
                <PanelDescription>Coordinate classification, response drafting, follow-ups, and thread organisation.</PanelDescription>
              </PanelHeader>
              <PanelBody>
                {!oauth.data?.specialists?.length ? (
                  <p className="text-caption text-muted-foreground">No specialist metadata returned.</p>
                ) : (
                  <div className="grid gap-3 md:grid-cols-2">
                    {oauth.data.specialists.map((s, i) => (
                      <div key={i} className="rounded-md border border-rule bg-surface-muted p-3 text-caption">
                        {typeof s === "string" ? (
                          <p className="font-medium text-foreground">{s}</p>
                        ) : (
                          <>
                            <p className="font-semibold text-foreground">{s.name}</p>
                            {s.role ? <p className="text-muted-foreground">{s.role}</p> : null}
                            {s.description ? <p className="mt-1 text-muted-foreground">{s.description}</p> : null}
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </PanelBody>
            </Panel>
          </TabsPanel>
        </Tabs>

        {!activeWs ? (
          <Notice tone="attention" title="No active workspace detected">
            <AlertTriangle className="mr-1 inline size-4" aria-hidden="true" />Activate Personal or Eldrion HQ before connecting mailboxes.
          </Notice>
        ) : null}
      </div>
    </Page>
  );
}
