/** A conversation as a file. Everything is made in the browser, except the PDF. */

import { withLabels } from "./citations";
import { citedSources, type Conversation, titleOf, type Turn } from "./chat";

export type ExportFormat = "pdf" | "md" | "csv" | "json";

const answered = (conversation: Conversation) =>
  conversation.turns.filter((turn) => turn.status === "done");

/** A cell that begins with one of these would run as a formula in a spreadsheet. */
const FORMULA = /^[=+\-@\t\r]/;

function cell(value: string | number): string {
  if (typeof value === "number") return String(value);
  const text = FORMULA.test(value) ? `'${value}` : value;
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function toCsv(conversation: Conversation): string {
  const rows = answered(conversation).map((turn) => [
    turn.question,
    withLabels(turn.text, turn.sources),
    citedSources(turn).map((source) => source.label).join("; "),
    turn.tools.map((tool) => tool.title).join("; "),
    turn.done?.model ?? "",
    turn.done?.cost_usd ?? 0,
    turn.done?.seconds ?? 0,
  ]);
  const head = ["question", "answer", "sources", "tools", "model", "cost_usd", "seconds"];
  return [head, ...rows].map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
}

export function toMarkdown(conversation: Conversation): string {
  const parts = answered(conversation).map((turn) => {
    const sources = citedSources(turn).map((source) => `- **${source.label}**: ${source.text}`);
    const list = sources.length ? `\n\nSources:\n\n${sources.join("\n")}` : "";
    return `## ${turn.question}\n\n${withLabels(turn.text, turn.sources)}${list}\n`;
  });
  return `# ${titleOf(conversation)}\n\n${parts.join("\n")}`;
}

export function toJson(conversation: Conversation): string {
  const turns = answered(conversation).map((turn) => ({
    question: turn.question,
    answer: turn.text,
    sources: citedSources(turn),
    tools: turn.tools,
    model: turn.done?.model,
    cost_usd: turn.done?.cost_usd,
    seconds: turn.done?.seconds,
  }));
  return JSON.stringify({ description: conversation.description, turns }, null, 2);
}

/** The body of the request for a PDF. */
export function toPdfTurns(conversation: Conversation) {
  return answered(conversation).map((turn: Turn) => ({
    question: turn.question,
    answer: turn.text,
    sources: citedSources(turn),
  }));
}

export function download(content: Blob, name: string): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(content);
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}
