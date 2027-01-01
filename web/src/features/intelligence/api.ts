import { api } from "@/lib/api";

import type { ContextBundle, MemoryItem, Provenance, ShareItem } from "./types";

export const intelligenceApi = {
  memories: () => api.get<MemoryItem[]>("/intelligence/memories"),
  createMemory: (body: { title: string; body: string; provenance: Provenance; tags?: string[] }) =>
    api.post<MemoryItem>("/intelligence/memories", body),
  archiveMemory: (id: string) => api.del(`/intelligence/memories/${encodeURIComponent(id)}`),
  shares: () => api.get<ShareItem[]>("/intelligence/shares"),
  createShare: (body: {
    target_tenant_id: string;
    resource_type: "kb_page" | "memory";
    resource_id: string;
    reason?: string;
  }) => api.post<ShareItem>("/intelligence/shares", body),
  revokeShare: (id: string) => api.del(`/intelligence/shares/${encodeURIComponent(id)}`),
  assembleContext: (body: { query: string; include_shared: boolean; limit?: number }) =>
    api.post<ContextBundle>("/intelligence/context", body),
};
