// Product and surface names live here so a rename is a one-line change.
// The orchestrator shares the product name.

export const PRODUCT_NAME = "Eldrion Command Center";
export const ORCHESTRATOR_NAME = "Eldrion";

export const SURFACES = {
  command: "Command",
  personal: "Personal",
  hq: "Eldrion HQ",
  desk: "Desk",
  agents: "Agents",
  agentMap: "Agent map",
  connectors: "Connectors",
  knowledge: "Knowledge",
  register: "Register",
  handoff: "Handoff",
  handoffs: "Handoffs",
  sources: "Sources",
  links: "Links",
  settings: "Settings",
} as const;

export const TAGLINE = "Unified personal and company AI operating environment.";

export const SYSTEMS_CTA = "Private internal deployment for Eldrion.";

/** Public brand asset paths (served from web/public/brand). */
export const BRAND_ASSETS = {
  lockup: "/brand/demarly.svg",
  lockupReverse: "/brand/demarly-reverse.svg",
  mark: "/brand/mark.svg",
  markReverse: "/brand/mark-reverse.svg",
  markSmall: "/brand/mark-small.svg",
  markSmallReverse: "/brand/mark-small-reverse.svg",
} as const;
