import type { Metadata } from "next";
import { KeptPage } from "@/components/KeptPage";

export const metadata: Metadata = { title: "Kept answers" };

export default function Page() {
  return <KeptPage />;
}
