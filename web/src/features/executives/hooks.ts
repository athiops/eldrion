"use client";

import { useApi } from "@/lib/swr";

import type { CoordinationRunItem, DecisionCenterData, DepartmentItem, ExecutiveItem, ExecutiveReportItem } from "./types";

export function useExecutives(enabled = true) {
  return useApi<ExecutiveItem[]>(enabled ? "/executives" : null);
}

export function useDepartments(enabled = true) {
  return useApi<DepartmentItem[]>(enabled ? "/executives/departments" : null);
}

export function useDecisionCenter(enabled = true) {
  return useApi<DecisionCenterData>(enabled ? "/executives/decision-center" : null);
}

export function useCoordinationRuns(enabled = true) {
  return useApi<CoordinationRunItem[]>(enabled ? "/executives/coordination" : null);
}

export function useExecutiveReports(enabled = true) {
  return useApi<ExecutiveReportItem[]>(enabled ? "/executives/reports" : null);
}
