export type Provenance = "verified" | "user_provided" | "agent_suggestion" | "approved_decision";
export type Confidence = "high" | "medium" | "low";

export interface MemoryItem {
  id: string;
  public_id: string;
  scope: "personal" | "company";
  provenance: Provenance;
  confidence: Confidence | null;
  title: string;
  body: string;
  tags: string[];
  source_ref: string | null;
  created_at: string;
  updated_at: string;
}

export interface ShareItem {
  id: string;
  source_tenant_id: string;
  source_tenant_name: string;
  source_tenant_kind: string;
  target_tenant_id: string;
  target_tenant_name: string;
  target_tenant_kind: string;
  resource_type: "kb_page" | "memory";
  resource_id: string;
  resource_title: string;
  direction: "outbound" | "inbound";
  mode: "read";
  reason: string;
  expires_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface IntelHit {
  source_type: "kb_record" | "memory" | "shared_kb_page" | "shared_memory";
  resource_id: string;
  citation_id: string | null;
  title: string;
  snippet: string;
  provenance: Provenance;
  source_ref: string | null;
  shared: boolean;
  shared_from_kind: string | null;
  shared_from_name: string | null;
}

export interface ContextBundle {
  tenant_id: string;
  query: string;
  include_shared: boolean;
  item_count: number;
  provenance_summary: Record<string, number>;
  context_text: string;
  sources: IntelHit[];
}
