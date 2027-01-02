import { api } from "@/lib/api";

import type {
  ArtifactKind,
  ArtifactStatus,
  BootstrapResult,
  DeployReleaseResult,
  EngineeringIntegrations,
  HealthStatus,
  IssueKind,
  IssueStatus,
  LifecycleStage,
  ProductArtifact,
  ProductIssue,
  ProductRelease,
  ProductRow,
  Severity,
} from "./types";

export const engineeringApi = {
  integrations: () => api.get<EngineeringIntegrations>("/engineering/integrations"),
  bootstrap: () => api.post<BootstrapResult>("/engineering/bootstrap"),
  products: () => api.get<ProductRow[]>("/engineering/products"),
  createProduct: (body: {
    name: string;
    summary?: string;
    target_users?: string;
    problem_statement?: string;
    mvp_scope?: string;
    repo_url?: string;
    branch_name?: string;
  }) => api.post<ProductRow>("/engineering/products", body),
  updateProduct: (
    id: string,
    body: {
      lifecycle_stage?: LifecycleStage;
      health_status?: HealthStatus;
      summary?: string;
      mvp_scope?: string;
      repo_url?: string;
      branch_name?: string;
    },
  ) => api.patch<ProductRow>(`/engineering/products/${encodeURIComponent(id)}`, body),
  artifacts: (productId: string) =>
    api.get<ProductArtifact[]>(`/engineering/products/${encodeURIComponent(productId)}/artifacts`),
  createArtifact: (
    productId: string,
    body: {
      kind: ArtifactKind;
      title: string;
      body_markdown?: string;
      evidence_ref?: string;
      status?: ArtifactStatus;
    },
  ) => api.post<ProductArtifact>(`/engineering/products/${encodeURIComponent(productId)}/artifacts`, body),
  issues: (productId: string) =>
    api.get<ProductIssue[]>(`/engineering/products/${encodeURIComponent(productId)}/issues`),
  createIssue: (
    productId: string,
    body: {
      kind: IssueKind;
      severity: Severity;
      title: string;
      description?: string;
      evidence_ref?: string;
    },
  ) => api.post<ProductIssue>(`/engineering/products/${encodeURIComponent(productId)}/issues`, body),
  updateIssue: (id: string, body: { status?: IssueStatus; severity?: Severity; evidence_ref?: string }) =>
    api.patch<ProductIssue>(`/engineering/issues/${encodeURIComponent(id)}`, body),
  releases: (productId: string) =>
    api.get<ProductRelease[]>(`/engineering/products/${encodeURIComponent(productId)}/releases`),
  createRelease: (
    productId: string,
    body: {
      version: string;
      branch_name?: string;
      commit_sha?: string;
      changelog_markdown?: string;
      tests_passed?: boolean;
      test_evidence_ref?: string;
      security_reviewed?: boolean;
      security_ref?: string;
    },
  ) => api.post<ProductRelease>(`/engineering/products/${encodeURIComponent(productId)}/releases`, body),
  updateRelease: (
    id: string,
    body: {
      tests_passed?: boolean;
      test_evidence_ref?: string;
      security_reviewed?: boolean;
      security_ref?: string;
      commit_sha?: string;
    },
  ) => api.patch<ProductRelease>(`/engineering/releases/${encodeURIComponent(id)}`, body),
  submitReleaseApproval: (id: string) =>
    api.post<ProductRelease>(`/engineering/releases/${encodeURIComponent(id)}/submit-approval`),
  deployRelease: (
    id: string,
    body?: { confirm_manual_deploy?: boolean; deployment_url?: string; evidence_ref?: string },
  ) => api.post<DeployReleaseResult>(`/engineering/releases/${encodeURIComponent(id)}/deploy`, body ?? {}),
};
