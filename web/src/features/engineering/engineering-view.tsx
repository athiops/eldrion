"use client";

import { CheckCircle2, Code2, Plus, Rocket, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import useSWR from "swr";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { isApiError } from "@/lib/api";

import { engineeringApi } from "./api";
import type { ArtifactKind, IssueKind, IssueStatus, LifecycleStage, Severity } from "./types";

const STAGES: LifecycleStage[] = [
  "idea",
  "market_validation",
  "requirements",
  "architecture",
  "design",
  "development",
  "testing",
  "security_review",
  "release",
  "monitoring",
  "iteration",
];

const ARTIFACT_KINDS: ArtifactKind[] = [
  "prd",
  "tech_spec",
  "adr",
  "design_spec",
  "roadmap",
  "test_report",
  "security_review",
  "changelog",
  "build_evidence",
];

export function ProductEngineeringView() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ tone: "neutral" | "danger" | "attention"; title: string; detail: string } | null>(null);

  // Create product form
  const [name, setName] = useState("");
  const [summary, setSummary] = useState("");
  const [mvpScope, setMvpScope] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [branchName, setBranchName] = useState("main");

  // Artifact form
  const [artKind, setArtKind] = useState<ArtifactKind>("prd");
  const [artTitle, setArtTitle] = useState("");
  const [artBody, setArtBody] = useState("");
  const [artEvidence, setArtEvidence] = useState("");

  // Issue form
  const [issKind, setIssKind] = useState<IssueKind>("bug");
  const [issSeverity, setIssSeverity] = useState<Severity>("medium");
  const [issTitle, setIssTitle] = useState("");
  const [issDesc, setIssDesc] = useState("");

  // Release form
  const [relVersion, setRelVersion] = useState("");
  const [relBranch, setRelBranch] = useState("");
  const [relSha, setRelSha] = useState("");
  const [relChangelog, setRelChangelog] = useState("");
  const [relTestsOk, setRelTestsOk] = useState(false);
  const [relTestRef, setRelTestRef] = useState("");
  const [relSecOk, setRelSecOk] = useState(false);
  const [relSecRef, setRelSecRef] = useState("");

  // Manual deploy confirmation
  const [deployUrl, setDeployUrl] = useState("");
  const [deployRef, setDeployRef] = useState("");

  const integrations = useSWR("/engineering/integrations", () => engineeringApi.integrations());
  const products = useSWR("/engineering/products", () => engineeringApi.products());
  const activeProductId = selectedId ?? products.data?.[0]?.id ?? null;

  const artifacts = useSWR(
    activeProductId ? `/engineering/products/${activeProductId}/artifacts` : null,
    () => engineeringApi.artifacts(activeProductId!),
  );
  const issues = useSWR(
    activeProductId ? `/engineering/products/${activeProductId}/issues` : null,
    () => engineeringApi.issues(activeProductId!),
  );
  const releases = useSWR(
    activeProductId ? `/engineering/products/${activeProductId}/releases` : null,
    () => engineeringApi.releases(activeProductId!),
  );

  const isForbidden = products.error && isApiError(products.error) && products.error.status === 403;

  const showError = (title: string, err: unknown) => {
    setFeedback({
      tone: "danger",
      title,
      detail: isApiError(err) ? err.message : "Operation failed.",
    });
  };

  const handleBootstrap = async () => {
    setBusyId("bootstrap");
    setFeedback(null);
    try {
      const res = await engineeringApi.bootstrap();
      setFeedback({
        tone: "neutral",
        title: "Engineering workforce ready",
        detail: `Verified ${res.specialists.length} specialist agents under ${res.department_name}.`,
      });
    } catch (err) {
      showError("Bootstrap failed", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateProduct = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusyId("create-product");
    setFeedback(null);
    try {
      const created = await engineeringApi.createProduct({
        name: name.trim(),
        summary: summary.trim(),
        mvp_scope: mvpScope.trim(),
        repo_url: repoUrl.trim(),
        branch_name: branchName.trim(),
      });
      setName("");
      setSummary("");
      setMvpScope("");
      setRepoUrl("");
      setSelectedId(created.id);
      await products.mutate();
      setFeedback({ tone: "neutral", title: "Product created", detail: `${created.name} added in idea stage.` });
    } catch (err) {
      showError("Could not create product", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleStageChange = async (productId: string, lifecycle_stage: LifecycleStage) => {
    setBusyId(productId);
    setFeedback(null);
    try {
      await engineeringApi.updateProduct(productId, { lifecycle_stage });
      await products.mutate();
      setFeedback({ tone: "neutral", title: "Lifecycle stage updated", detail: `Moved to ${lifecycle_stage.replace("_", " ")}.` });
    } catch (err) {
      showError("Stage transition blocked", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateArtifact = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProductId || !artTitle.trim()) return;
    setBusyId("create-artifact");
    setFeedback(null);
    try {
      await engineeringApi.createArtifact(activeProductId, {
        kind: artKind,
        title: artTitle.trim(),
        body_markdown: artBody,
        evidence_ref: artEvidence.trim(),
      });
      setArtTitle("");
      setArtBody("");
      setArtEvidence("");
      await Promise.all([artifacts.mutate(), products.mutate()]);
      setFeedback({ tone: "neutral", title: "Artifact saved", detail: "Versioned specification recorded." });
    } catch (err) {
      showError("Could not create artifact", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateIssue = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProductId || !issTitle.trim()) return;
    setBusyId("create-issue");
    setFeedback(null);
    try {
      await engineeringApi.createIssue(activeProductId, {
        kind: issKind,
        severity: issSeverity,
        title: issTitle.trim(),
        description: issDesc.trim(),
      });
      setIssTitle("");
      setIssDesc("");
      await Promise.all([issues.mutate(), products.mutate()]);
    } catch (err) {
      showError("Could not create issue", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleIssueStatus = async (id: string, status: IssueStatus) => {
    setBusyId(id);
    try {
      await engineeringApi.updateIssue(id, { status });
      await Promise.all([issues.mutate(), products.mutate()]);
    } catch (err) {
      showError("Could not update issue", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateRelease = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProductId || !relVersion.trim()) return;
    setBusyId("create-release");
    setFeedback(null);
    try {
      await engineeringApi.createRelease(activeProductId, {
        version: relVersion.trim(),
        branch_name: relBranch.trim(),
        commit_sha: relSha.trim(),
        changelog_markdown: relChangelog,
        tests_passed: relTestsOk,
        test_evidence_ref: relTestRef.trim(),
        security_reviewed: relSecOk,
        security_ref: relSecRef.trim(),
      });
      setRelVersion("");
      setRelBranch("");
      setRelSha("");
      setRelChangelog("");
      setRelTestsOk(false);
      setRelTestRef("");
      setRelSecOk(false);
      setRelSecRef("");
      await Promise.all([releases.mutate(), products.mutate()]);
      setFeedback({ tone: "neutral", title: "Release candidate created", detail: "Pass tests, security review, and founder approval before deploying." });
    } catch (err) {
      showError("Could not create release", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleSubmitApproval = async (releaseId: string) => {
    setBusyId(releaseId);
    setFeedback(null);
    try {
      await engineeringApi.submitReleaseApproval(releaseId);
      await releases.mutate();
      setFeedback({ tone: "neutral", title: "Submitted for founder approval", detail: "Decide in Eldrion HQ Executive Decision Center." });
    } catch (err) {
      showError("Approval gate rejected", err);
    } finally {
      setBusyId(null);
    }
  };

  const handleDeploy = async (releaseId: string, confirmManual: boolean) => {
    setBusyId(releaseId);
    setFeedback(null);
    try {
      const res = await engineeringApi.deployRelease(releaseId, {
        confirm_manual_deploy: confirmManual,
        deployment_url: deployUrl.trim(),
        evidence_ref: deployRef.trim(),
      });
      await releases.mutate();
      if (res.deployed) {
        setFeedback({ tone: "neutral", title: "Release marked deployed (manual confirmation)", detail: `Recorded with mode: ${res.deployment_mode}.` });
        setDeployUrl("");
        setDeployRef("");
      } else {
        setFeedback({
          tone: "attention",
          title: `Release awaiting external deploy (${res.external_deploy_status ?? "blocked"})`,
          detail: res.message ?? "No live GitHub/Vercel deploy transport ran.",
        });
      }
    } catch (err) {
      showError("Deploy gate blocked", err);
    } finally {
      setBusyId(null);
    }
  };

  const ghStatus = integrations.data?.github ?? "blocked_unconfigured";
  const vcStatus = integrations.data?.vercel ?? "blocked_unconfigured";
  const selectedProduct = products.data?.find((p) => p.id === activeProductId) ?? null;

  return (
    <Page>
      <PageHeader
        slug="Eldrion HQ · R&D"
        title="Product engineering & innovation"
        description="Manage product lifecycle from idea to release with evidence-backed PRDs, ADRs, security reviews, and founder-approved deployments."
        actions={
          !isForbidden ? (
            <Button size="sm" variant="secondary" disabled={busyId === "bootstrap"} onClick={() => void handleBootstrap()}>
              Bootstrap 9 specialists
            </Button>
          ) : null
        }
      />

      {isForbidden ? (
        <Notice
          tone="attention"
          title="Company workspace required"
          action={<Link href="/hq" className={buttonVariants({ variant: "primary", size: "sm" })}>Switch to Eldrion HQ</Link>}
        >
          Product Engineering is isolated to the Eldrion HQ company workspace and is never exposed inside Personal.
        </Notice>
      ) : (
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

          <Notice tone={ghStatus === "configured" && vcStatus === "configured" ? "neutral" : "attention"} title="External engineering integrations">
            <div className="flex flex-wrap items-center gap-3 text-caption">
              <span className="inline-flex items-center gap-1.5">
                GitHub: <StatusPill status={ghStatus === "configured" ? "connected" : "offline"} label={ghStatus === "configured" ? "Configured" : "Blocked"} variant="plain" />
              </span>
              <span className="inline-flex items-center gap-1.5">
                Vercel: <StatusPill status={vcStatus === "configured" ? "connected" : "offline"} label={vcStatus === "configured" ? "Configured" : "Blocked"} variant="plain" />
              </span>
              <span className="text-muted-foreground">
                Deployments never execute or record as deployed without passing tests, security review, founder approval, and explicit confirmation.
              </span>
            </div>
          </Notice>

          <Tabs defaultValue="portfolio">
            <TabsList>
              <TabsTab value="portfolio">Portfolio ({products.data?.length ?? 0})</TabsTab>
              <TabsTab value="artifacts">Artifacts ({artifacts.data?.length ?? 0})</TabsTab>
              <TabsTab value="issues">Issues &amp; debt ({issues.data?.length ?? 0})</TabsTab>
              <TabsTab value="releases">Releases ({releases.data?.length ?? 0})</TabsTab>
            </TabsList>

            <TabsPanel value="portfolio" className="pt-5">
              <div className="flex flex-col gap-5">
                <Panel>
                  <PanelHeader>
                    <PanelTitle>New product</PanelTitle>
                    <PanelDescription>Create a product record in the idea stage to track specs, issues, and releases.</PanelDescription>
                  </PanelHeader>
                  <PanelBody>
                    <form onSubmit={(e) => void handleCreateProduct(e)} className="grid gap-3 md:grid-cols-2">
                      <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Product name" aria-label="Product name" />
                      <Input value={repoUrl} onChange={(e) => setRepoUrl(e.target.value)} placeholder="Repository URL (optional)" aria-label="Repository URL" />
                      <Input value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="Short summary" aria-label="Summary" />
                      <Input value={branchName} onChange={(e) => setBranchName(e.target.value)} placeholder="Default branch" aria-label="Default branch" />
                      <div className="md:col-span-2">
                        <Input value={mvpScope} onChange={(e) => setMvpScope(e.target.value)} placeholder="MVP scope (optional)" aria-label="MVP scope" />
                      </div>
                      <div>
                        <Button type="submit" size="sm" variant="primary" disabled={busyId === "create-product"}>
                          <Plus className="mr-1 size-4" aria-hidden="true" />Add product
                        </Button>
                      </div>
                    </form>
                  </PanelBody>
                </Panel>

                {products.isLoading ? (
                  <SkeletonRows rows={3} />
                ) : !products.data?.length ? (
                  <EmptyState
                    icon={<Code2 className="size-5" aria-hidden="true" />}
                    title="No products registered"
                    description="Add a product above or promote a validated opportunity from Growth."
                  />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Product</TableHead>
                        <TableHead>Lifecycle stage</TableHead>
                        <TableHead>Health</TableHead>
                        <TableHead>Artifacts / Issues / Releases</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {products.data.map((p) => (
                        <TableRow key={p.id} className="cursor-pointer" onClick={() => setSelectedId(p.id)} aria-selected={activeProductId === p.id}>
                          <TableCell>
                            <div className="font-medium text-foreground">{p.name}</div>
                            <div className="text-caption text-muted-foreground">{p.summary || p.public_id}</div>
                          </TableCell>
                          <TableCell>
                            <select
                              className="rounded-md border border-rule bg-surface px-2 py-1 text-caption text-foreground"
                              value={p.lifecycle_stage}
                              onClick={(e) => e.stopPropagation()}
                              disabled={busyId === p.id}
                              aria-label={`Lifecycle stage for ${p.name}`}
                              onChange={(e) => void handleStageChange(p.id, e.target.value as LifecycleStage)}
                            >
                              {STAGES.map((st) => (
                                <option key={st} value={st}>{st.replace("_", " ")}</option>
                              ))}
                            </select>
                          </TableCell>
                          <TableCell><Badge variant={p.health_status === "healthy" ? "strong" : "attention"}>{p.health_status}</Badge></TableCell>
                          <TableCell className="tabular text-caption">{p.artifact_count} / {p.open_issues} / {p.release_count}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </div>
            </TabsPanel>

            <TabsPanel value="artifacts" className="pt-5">
              {!selectedProduct ? (
                <EmptyState title="Select a product first" description="Create or select a product in the Portfolio tab." />
              ) : (
                <div className="flex flex-col gap-5">
                  <Panel>
                    <PanelHeader>
                      <PanelTitle>Add artifact — {selectedProduct.name}</PanelTitle>
                    </PanelHeader>
                    <PanelBody>
                      <form onSubmit={(e) => void handleCreateArtifact(e)} className="grid gap-3 md:grid-cols-2">
                        <select className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground" value={artKind} onChange={(e) => setArtKind(e.target.value as ArtifactKind)} aria-label="Artifact kind">
                          {ARTIFACT_KINDS.map((k) => <option key={k} value={k}>{k.replace("_", " ")}</option>)}
                        </select>
                        <Input value={artTitle} onChange={(e) => setArtTitle(e.target.value)} placeholder="Artifact title" aria-label="Artifact title" />
                        <Input value={artEvidence} onChange={(e) => setArtEvidence(e.target.value)} placeholder="Evidence ref / URL (optional)" aria-label="Evidence ref" className="md:col-span-2" />
                        <Textarea value={artBody} onChange={(e) => setArtBody(e.target.value)} rows={4} placeholder="Markdown content..." aria-label="Artifact body" className="md:col-span-2" />
                        <div><Button type="submit" size="sm" variant="primary" disabled={busyId === "create-artifact"}>Save artifact</Button></div>
                      </form>
                    </PanelBody>
                  </Panel>
                  {!artifacts.data?.length ? (
                    <EmptyState title="No artifacts yet" description="Record PRDs, ADRs, tech specs, and test reports." />
                  ) : (
                    <div className="flex flex-col gap-3">
                      {artifacts.data.map((a) => (
                        <Panel key={a.id}>
                          <PanelHeader>
                            <div>
                              <PanelTitle>{a.title} (v{a.version})</PanelTitle>
                              <PanelDescription>{a.kind.replace("_", " ")}{a.evidence_ref ? ` · ${a.evidence_ref}` : ""}</PanelDescription>
                            </div>
                            <Badge>{a.status}</Badge>
                          </PanelHeader>
                          {a.body_markdown ? <PanelBody><p className="whitespace-pre-wrap text-caption text-muted-foreground">{a.body_markdown}</p></PanelBody> : null}
                        </Panel>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </TabsPanel>

            <TabsPanel value="issues" className="pt-5">
              {!selectedProduct ? (
                <EmptyState title="Select a product first" description="Create or select a product in the Portfolio tab." />
              ) : (
                <div className="flex flex-col gap-5">
                  <Panel>
                    <PanelHeader><PanelTitle>Track issue or technical debt — {selectedProduct.name}</PanelTitle></PanelHeader>
                    <PanelBody>
                      <form onSubmit={(e) => void handleCreateIssue(e)} className="grid gap-3 md:grid-cols-3">
                        <select className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground" value={issKind} onChange={(e) => setIssKind(e.target.value as IssueKind)} aria-label="Issue kind">
                          <option value="bug">bug</option>
                          <option value="tech_debt">tech debt</option>
                          <option value="security_finding">security finding</option>
                          <option value="improvement">improvement</option>
                        </select>
                        <select className="rounded-md border border-rule bg-surface px-3 py-2 text-small text-foreground" value={issSeverity} onChange={(e) => setIssSeverity(e.target.value as Severity)} aria-label="Severity">
                          <option value="low">low</option>
                          <option value="medium">medium</option>
                          <option value="high">high</option>
                          <option value="critical">critical</option>
                        </select>
                        <Input value={issTitle} onChange={(e) => setIssTitle(e.target.value)} placeholder="Issue title" aria-label="Issue title" />
                        <Input value={issDesc} onChange={(e) => setIssDesc(e.target.value)} placeholder="Description" aria-label="Issue description" className="md:col-span-3" />
                        <div><Button type="submit" size="sm" variant="primary" disabled={busyId === "create-issue"}>Add issue</Button></div>
                      </form>
                    </PanelBody>
                  </Panel>
                  {!issues.data?.length ? (
                    <EmptyState title="No issues recorded" description="Track bugs, tech debt, and security findings here." />
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Title</TableHead>
                          <TableHead>Kind / Severity</TableHead>
                          <TableHead>Status</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {issues.data.map((i) => (
                          <TableRow key={i.id}>
                            <TableCell>
                              <div className="font-medium text-foreground">{i.title}</div>
                              {i.description ? <div className="text-caption text-muted-foreground">{i.description}</div> : null}
                            </TableCell>
                            <TableCell><Badge variant={i.severity === "critical" || i.severity === "high" ? "attention" : "neutral"}>{i.kind} · {i.severity}</Badge></TableCell>
                            <TableCell>
                              <select
                                className="rounded-md border border-rule bg-surface px-2 py-1 text-caption text-foreground"
                                value={i.status}
                                disabled={busyId === i.id}
                                aria-label={`Status for ${i.title}`}
                                onChange={(e) => void handleIssueStatus(i.id, e.target.value as IssueStatus)}
                              >
                                <option value="open">open</option>
                                <option value="in_progress">in progress</option>
                                <option value="resolved">resolved</option>
                                <option value="accepted_risk">accepted risk</option>
                                <option value="wont_fix">wont fix</option>
                              </select>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </div>
              )}
            </TabsPanel>

            <TabsPanel value="releases" className="pt-5">
              {!selectedProduct ? (
                <EmptyState title="Select a product first" description="Create or select a product in the Portfolio tab." />
              ) : (
                <div className="flex flex-col gap-5">
                  <Panel>
                    <PanelHeader>
                      <PanelTitle>Create release candidate — {selectedProduct.name}</PanelTitle>
                      <PanelDescription>Tests, security review, and founder approval are mandatory before deployment.</PanelDescription>
                    </PanelHeader>
                    <PanelBody>
                      <form onSubmit={(e) => void handleCreateRelease(e)} className="grid gap-3 md:grid-cols-3">
                        <Input value={relVersion} onChange={(e) => setRelVersion(e.target.value)} placeholder="Version (e.g. 1.0.0)" aria-label="Version" />
                        <Input value={relBranch} onChange={(e) => setRelBranch(e.target.value)} placeholder="Branch" aria-label="Branch" />
                        <Input value={relSha} onChange={(e) => setRelSha(e.target.value)} placeholder="Commit SHA" aria-label="Commit SHA" />
                        <label className="flex items-center gap-2 text-caption text-foreground">
                          <input type="checkbox" checked={relTestsOk} onChange={(e) => setRelTestsOk(e.target.checked)} /> Tests passed
                        </label>
                        <Input value={relTestRef} onChange={(e) => setRelTestRef(e.target.value)} placeholder="Test evidence ref" aria-label="Test evidence" className="md:col-span-2" />
                        <label className="flex items-center gap-2 text-caption text-foreground">
                          <input type="checkbox" checked={relSecOk} onChange={(e) => setRelSecOk(e.target.checked)} /> Security reviewed
                        </label>
                        <Input value={relSecRef} onChange={(e) => setRelSecRef(e.target.value)} placeholder="Security review ref" aria-label="Security review evidence" className="md:col-span-2" />
                        <Textarea value={relChangelog} onChange={(e) => setRelChangelog(e.target.value)} rows={2} placeholder="Changelog markdown..." aria-label="Changelog" className="md:col-span-3" />
                        <div><Button type="submit" size="sm" variant="primary" disabled={busyId === "create-release"}>Create release</Button></div>
                      </form>
                    </PanelBody>
                  </Panel>

                  <Panel>
                    <PanelHeader>
                      <PanelTitle>Manual deployment confirmation details</PanelTitle>
                      <PanelDescription>Used only when confirming an external deployment after founder approval.</PanelDescription>
                    </PanelHeader>
                    <PanelBody className="grid gap-3 md:grid-cols-2">
                      <Input value={deployUrl} onChange={(e) => setDeployUrl(e.target.value)} placeholder="https://app.example.com" aria-label="Deployment URL" />
                      <Input value={deployRef} onChange={(e) => setDeployRef(e.target.value)} placeholder="Evidence ref (e.g. run ID / SHA)" aria-label="Deployment evidence ref" />
                    </PanelBody>
                  </Panel>

                  {!releases.data?.length ? (
                    <EmptyState title="No releases yet" description="Create a release candidate above." />
                  ) : (
                    <div className="flex flex-col gap-3">
                      {releases.data.map((r) => (
                        <Panel key={r.id}>
                          <PanelHeader>
                            <div>
                              <PanelTitle>v{r.version} {r.branch_name ? `(${r.branch_name})` : ""}</PanelTitle>
                              <PanelDescription>{r.commit_sha ? `SHA ${r.commit_sha.slice(0, 12)}` : "No commit SHA"}</PanelDescription>
                            </div>
                            <div className="flex items-center gap-2">
                              <Badge variant={r.tests_passed ? "strong" : "attention"}>{r.tests_passed ? "Tests ok" : "Tests pending"}</Badge>
                              <Badge variant={r.security_reviewed ? "strong" : "attention"}><ShieldCheck className="mr-1 size-3" aria-hidden="true" />{r.security_reviewed ? "Security ok" : "Review pending"}</Badge>
                              <Badge>{r.status}</Badge>
                            </div>
                          </PanelHeader>
                          <PanelBody className="flex flex-wrap gap-2">
                            {r.status !== "deployed" ? (
                              <>
                                {!r.decision_id ? (
                                  <Button size="sm" variant="secondary" disabled={busyId === r.id} onClick={() => void handleSubmitApproval(r.id)}>
                                    <CheckCircle2 className="mr-1 size-4" aria-hidden="true" />Submit for approval
                                  </Button>
                                ) : null}
                                <Button size="sm" variant="secondary" disabled={busyId === r.id} onClick={() => void handleDeploy(r.id, false)}>
                                  <Rocket className="mr-1 size-4" aria-hidden="true" />Check deploy gate
                                </Button>
                                <Button size="sm" variant="primary" disabled={busyId === r.id || !r.decision_id} onClick={() => void handleDeploy(r.id, true)}>
                                  Confirm manual deploy
                                </Button>
                              </>
                            ) : (
                              <span className="text-caption text-muted-foreground">Deployed {r.deployed_at ? `at ${r.deployed_at}` : ""}</span>
                            )}
                          </PanelBody>
                        </Panel>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </TabsPanel>
          </Tabs>
        </div>
      )}
    </Page>
  );
}
