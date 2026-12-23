import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ChatProvider } from "@/lib/ChatProvider";
import { newConversation, newTurn } from "@/lib/chat";
import { AskPage } from "./AskPage";

const source = {
  number: 1,
  label: "Article 50(1)",
  heading: "",
  about: "AI Act",
  document: "ai_act",
  provision: "art_50",
  refs: ["ai_act/art_50.1"],
  rank: "law",
};
const turn = {
  ...newTurn("Must my bot say so?", "small"),
  status: "done",
  text: "Yes [1].",
  sources: [source],
};
const provision = {
  document: "ai_act",
  document_title: "AI Act",
  rank: "law",
  key: "art_50",
  name: "Article 50",
  title: "Transparency",
  division: [],
  applies: [],
  lines: [{ text: "Providers tell people.", label: "1.", depth: 0, ref: "ai_act/art_50.1" }],
  url: "https://example.test",
  previous: null,
  next: null,
};
const ANSWERS: Record<string, unknown> = {
  "/api/options": { models: [], default_model: "", max_question_chars: 20, has_key: true },
  "/api/stages": [],
  "/api/documents/ai_act/art_50": provision,
};

beforeEach(() => {
  const talk = { ...newConversation(1), serverId: "s1", turns: [turn] };
  const saved = { conversations: [talk], active: talk.id, draft: "" };
  sessionStorage.setItem("ai-act-conversations", JSON.stringify(saved));
  Element.prototype.scrollIntoView = () => {};
  vi.stubGlobal("fetch", async (path: string) => new Response(JSON.stringify(ANSWERS[path] ?? {})));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("closing the law leads back to the name that opened it", async () => {
  render(
    <ChatProvider>
      <AskPage />
    </ChatProvider>,
  );
  const name = (await screen.findAllByRole("button", { name: "Art. 50(1)" }))[0]!;
  await userEvent.click(name);
  await screen.findByText("Providers tell people.");
  await userEvent.click(screen.getByRole("button", { name: "Close" }));

  expect(document.activeElement).toBe(name);
  expect(name.isConnected).toBe(true);
});
