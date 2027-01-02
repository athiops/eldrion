export type LifecycleStage =
  | "idea"
  | "market_validation"
  | "requirements"
  | "architecture"
  | "design"
  | "development"
  | "testing"
  | "security_review"
  | "release"
  | "monitoring"
  | "iteration";

export type HealthStatus = "healthy" | "degraded" | "at_risk" | "paused";
export type ArtifactKind =
  | "prd"
  | "tech_spec"
  | "adr"
  | "design_spec"
  | "roadmap"
  | "test_report"
  | "security_review"
  | "changelog"
  | "build_evidence";
export type ArtifactStatus = "draft" | "in_review" | "approved" | "superseded";
export type IssueKind = "bug" | "tech_debt" | "security_finding" | "improvement";
export type Severity = "low" | "medium" | "high" | "critical";
export type IssueStatus = "open" | "in_progress" | "resolved" | "accepted_risk" | "wont_fix";

export interface EngineeringIntegrations {
  github: "configured" | "blocked_unconfigured";
  vercel: "configured" | "blocked_unconfigured";
}

export interface ProductRow {
  id: string;
  public_id: string;
  name: string;
  summary: string;
  target_users: string;
  problem_statement: string;
  mvp_scope: string;
  repo_url: string;
  branch_name: string;
  lifecycle_stage: LifecycleStage;
  health_status: HealthStatus;
  owner_name: string | null;
  owner_role: string | null;
  artifact_count: number;
  open_issues: number;
  release_count: number;
  growth_pipeline_item_id: string | null;
  created_at: string;
}

export interface ProductArtifact {
  id: string;
  product_id: string;
  kind: ArtifactKind;
  title: string;
  version: number;
  body_markdown: string;
  evidence_ref: string;
  status: ArtifactStatus;
  created_at: string;
}

export interface ProductIssue {
  id: string;
  product_id: string;
  kind: IssueKind;
  severity: Severity;
  title: string;
  description: string;
  evidence_ref: string;
  status: IssueStatus;
  created_at: string;
}

export interface ProductRelease {
  id: string;
  product_id: string;
  version: string;
  branch_name: string;
  commit_sha: string;
  changelog_markdown: string;
  tests_passed: boolean;
  test_evidence_ref: string;
  security_reviewed: boolean;
  security_ref: string;
  status: string;
  decision_id: string | null;
  deployed_at: string | null;
  created_at: string;
}

export interface DeployReleaseResult extends ProductRelease {
  deployed?: boolean;
  deployment_mode?: string;
  external_deploy_status?: string;
  message?: string;
}

export interface BootstrapResult {
  department_id: string;
  department_name: string;
  specialists: Array<{ agent_id: string; name: string; reports_role: string }>;
}
