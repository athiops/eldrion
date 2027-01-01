import type { Metadata } from "next";

import { CommandView } from "@/features/workspaces/mode-views";

export const metadata: Metadata = { title: "Command" };

export default function CommandPage() {
  return <CommandView />;
}
