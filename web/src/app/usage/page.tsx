import type { Metadata } from "next";
import { UsagePage } from "@/components/UsagePage";

export const metadata: Metadata = { title: "Usage" };

export default function Page() {
  return <UsagePage />;
}
