import type { Metadata } from "next";

import { WorkspaceModeView } from "@/features/workspaces/mode-views";

export const metadata: Metadata = { title: "Personal" };

export default function PersonalPage() {
  return <WorkspaceModeView kind="personal" />;
}
