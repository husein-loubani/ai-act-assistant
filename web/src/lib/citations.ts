/** How sources are named in an answer, and which lines of the law they stand for. */

import type { Source } from "./types";

const GUIDELINE = /^(Draft guidelines|Guidelines) .*, paragraph (.+)$/;
const NUMBERS = /(?:\[\d+\])+(?!\()/g;
const LINK = /^#source-(\d+)$/;

/** "Article 50(1)" as lawyers shorten it: "Art. 50(1)". */
export function shortLabel(label: string): string {
  const guideline = GUIDELINE.exec(label);
  if (guideline) return `${guideline[1]}, para. ${guideline[2]}`;
  return label.replace(/^Article /, "Art. ").replace(", points ", ", ").replace(", point ", ", ");
}

/** "ai_act/art_99.3.a" as "Art. 99(3)(a)", for a tool that names a provision by its key. */
export function referenceLabel(reference: string): string {
  const [key = "", ...parts] = reference.slice(reference.indexOf("/") + 1).split(".");
  const [kind, number] = key.split("_");
  if (kind === "anx") return `Annex ${number}${parts.length ? `, ${parts.join(".")}` : ""}`;
  return `Art. ${number}${parts.map((part) => `(${part})`).join("")}`;
}

export function splitReference(reference: string): { document: string; key: string } {
  const [document = "", rest = ""] = reference.split("/");
  return { document, key: rest.split(".")[0] ?? "" };
}

/**
 * Turn the numbers of an answer into links the Markdown renderer hands back to us. Two parts of
 * one long paragraph are two sources with one name; side by side only the first is shown.
 */
export function linkNumbers(text: string, sources: Source[] = []): string {
  const nameOf = (number: string) =>
    sources.find((item) => item.number === Number(number))?.label ?? number;
  return text.replace(NUMBERS, (run) => {
    const byName = new Map<string, string>();
    for (const number of run.match(/\d+/g) ?? []) {
      if (!byName.has(nameOf(number))) byName.set(nameOf(number), number);
    }
    return [...byName.values()].map((number) => `[${number}](#source-${number})`).join("");
  });
}

export function linkedNumber(href: string | undefined): number | undefined {
  const match = LINK.exec(href ?? "");
  return match ? Number(match[1]) : undefined;
}

/** An answer with names instead of numbers, for a file that is read without the app. */
export function withLabels(text: string, sources: Source[]): string {
  return text.replace(/\[(\d+)\]/g, (whole, number) => {
    const source = sources.find((item) => item.number === Number(number));
    return source ? `(${shortLabel(source.label)})` : whole;
  });
}

/** Whether a line belongs to what was cited; a single reference includes the points below it. */
export function isCited(ref: string, cited: string[]): boolean {
  if (cited.includes(ref)) return true;
  return cited.length === 1 && ref.startsWith(`${cited[0]}.`);
}
