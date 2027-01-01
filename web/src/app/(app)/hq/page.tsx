import type { Metadata } from "next";

import { WorkspaceModeView } from "@/features/workspaces/mode-views";

export const metadata: Metadata = { title: "Eldrion HQ" };

export default function HqPage() {
  return <WorkspaceModeView kind="company" />;
}
