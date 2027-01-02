// The navigation registry (SPEC §3 "Web navigation"). The shell renders exactly these items;
// feature packages never edit the shell. Order is fixed: Desk, Agents, Connectors, Knowledge,
// then Settings at the bottom of the rail.
import { BookOpen, Building2, Code2, Gauge, Mail, Network, Plug, Rows3, Settings2, TrendingUp, User, type LucideIcon } from "lucide-react";

import { SURFACES } from "@/lib/brand";

export type NavItem = {
  key: "command" | "personal" | "hq" | "growth" | "email" | "engineering" | "desk" | "agents" | "connectors" | "knowledge" | "settings";
  label: string;
  href: string;
  icon: LucideIcon;
  /** Extra path prefixes that should highlight this item (e.g. handoff pages live under Desk). */
  alsoMatches?: string[];
};

export const NAV_MAIN: NavItem[] = [
  { key: "command", label: SURFACES.command, href: "/command", icon: Gauge },
  { key: "personal", label: SURFACES.personal, href: "/personal", icon: User },
  { key: "hq", label: SURFACES.hq, href: "/hq", icon: Building2 },
  { key: "growth", label: "Growth", href: "/growth", icon: TrendingUp },
  { key: "engineering", label: SURFACES.engineering, href: "/engineering", icon: Code2 },
  { key: "email", label: SURFACES.email, href: "/email", icon: Mail },
  { key: "desk", label: SURFACES.desk, href: "/desk", icon: Rows3, alsoMatches: ["/handoffs"] },
  { key: "agents", label: SURFACES.agents, href: "/agents", icon: Network },
  { key: "connectors", label: SURFACES.connectors, href: "/connectors", icon: Plug },
  { key: "knowledge", label: SURFACES.knowledge, href: "/knowledge", icon: BookOpen },
];

export const NAV_FOOTER: NavItem[] = [
  { key: "settings", label: SURFACES.settings, href: "/settings", icon: Settings2 },
];

export const NAV_ITEMS: NavItem[] = [...NAV_MAIN, ...NAV_FOOTER];

function matchesPrefix(pathname: string, prefix: string): boolean {
  return pathname === prefix || pathname.startsWith(prefix + "/");
}

export function isNavActive(item: NavItem, pathname: string | null | undefined): boolean {
  if (!pathname) return false;
  return [item.href, ...(item.alsoMatches ?? [])].some((p) => matchesPrefix(pathname, p));
}

export function activeNavItem(pathname: string | null | undefined): NavItem | undefined {
  return NAV_ITEMS.find((item) => isNavActive(item, pathname));
}
