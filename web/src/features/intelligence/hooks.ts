"use client";

import { useApi } from "@/lib/swr";

import type { MemoryItem, ShareItem } from "./types";

export function useMemories(enabled = true) {
  return useApi<MemoryItem[]>(enabled ? "/intelligence/memories" : null);
}

export function useShares(enabled = true) {
  return useApi<ShareItem[]>(enabled ? "/intelligence/shares" : null);
}
