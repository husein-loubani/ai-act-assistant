import type { Metadata } from "next";
import { LawPage } from "@/components/LawPage";

export const metadata: Metadata = { title: "Read the law" };

export default async function Page({ params }: PageProps<"/law/[document]/[key]">) {
  const { document, key } = await params;
  return <LawPage document={document} provision={key} />;
}
