import { expect, test } from "vitest";
import { newConversation, newTurn, type Conversation } from "./chat";
import { toCsv, toJson, toMarkdown } from "./export";
import type { Done, Source } from "./types";

const source = { number: 1, label: "Article 50(1)", text: "Providers shall" } as Source;
const other = { number: 2, label: "Article 4", text: "Literacy" } as Source;

function conversation(question: string): Conversation {
  const turn = {
    ...newTurn(question, "m"),
    status: "done" as const,
    text: 'Yes, "always" [1].',
    sources: [source, other],
    done: { cited: [1], model: "m", cost_usd: 0.002, seconds: 9 } as Done,
  };
  return { ...newConversation(), turns: [turn, newTurn("Still running?", "m")] };
}

test("a table has one row per answer, with names instead of numbers", () => {
  const rows = toCsv(conversation("Must it?")).trim().split("\r\n");
  expect(rows).toHaveLength(2);
  expect(rows[1]).toBe('Must it?,"Yes, ""always"" (Art. 50(1)).",Article 50(1),,m,0.002,9');
});

test("a question that looks like a formula stays text in a spreadsheet", () => {
  expect(toCsv(conversation("=1+1"))).toContain("'=1+1,");
});

test("only cited sources are exported", () => {
  expect(toMarkdown(conversation("Must it?"))).not.toContain("Literacy");
  expect(JSON.parse(toJson(conversation("Must it?"))).turns[0].sources).toHaveLength(1);
});
