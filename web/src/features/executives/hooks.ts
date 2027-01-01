"use client";

import useSWR from "swr";

import { executivesApi } from "./api";

export function useExecutives(enabled = true) {
  return useSWR(enabled ? "/executives" : null, () => executivesApi.list());
}

export function useProviderStatus(enabled = true) {
  return useSWR(enabled ? "/executives/provider-status" : null, () => executivesApi.providerStatus());
}

export function useExecutiveRevisions(executiveId: string | null) {
  return useSWR(
    executiveId ? `/executives/${executiveId}/revisions` : null,
    () => executivesApi.revisions(executiveId!),
  );
}

export function useDepartments(enabled = true) {
  return useSWR(enabled ? "/executives/departments" : null, () => executivesApi.departments());
}

export function useObjectives(enabled = true, includeArchived = false) {
  return useSWR(
    enabled ? `/executives/objectives?archived=${includeArchived}` : null,
    () => executivesApi.objectives(includeArchived),
  );
}

export function useDecisionCenter(enabled = true) {
  return useSWR(enabled ? "/executives/decision-center" : null, () => executivesApi.decisionCenter());
}

export function useCoordinationRuns(enabled = true) {
  return useSWR(enabled ? "/executives/coordination" : null, () => executivesApi.coordination());
}

export function useExecutiveReports(enabled = true) {
  return useSWR(enabled ? "/executives/reports" : null, () => executivesApi.reports());
}

export function useWorkforce(enabled = true) {
  return useSWR(enabled ? "/executives/workforce" : null, () => executivesApi.workforce());
}

export function useDeliverables(enabled = true) {
  return useSWR(enabled ? "/executives/deliverables" : null, () => executivesApi.deliverables());
}

export function useOperationalAlerts(enabled = true) {
  return useSWR(enabled ? "/executives/alerts" : null, () => executivesApi.alerts());
}

export function useCeoPicture(enabled = true) {
  return useSWR(enabled ? "/executives/ceo/picture" : null, () => executivesApi.ceoPicture());
}

export function useExecutiveAudit(enabled = true) {
  return useSWR(enabled ? "/executives/audit" : null, () => executivesApi.audit());
}
