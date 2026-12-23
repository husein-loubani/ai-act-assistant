import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ChatProvider } from "@/lib/ChatProvider";
import { newConversation, newTurn } from "@/lib/chat";
import { ConversationBar } from "./ConversationBar";

const asked = {
  ...newConversation(1),
  serverId: "s1",
  turns: [{ ...newTurn("What is a deep fake?", "small"), status: "done" as const }],
};

beforeEach(() => {
  const saved = { conversations: [asked], active: asked.id, draft: "" };
  sessionStorage.setItem("ai-act-conversations", JSON.stringify(saved));
  vi.stubGlobal("fetch", async () => new Response("{}"));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a deleted conversation can be brought back", async () => {
  render(
    <ChatProvider>
      <ConversationBar />
    </ChatProvider>,
  );
  await userEvent.click(screen.getByRole("button", { name: "Conversations" }));
  await userEvent.click(screen.getByRole("button", { name: "Delete: What is a deep fake?" }));
  expect(screen.queryByRole("button", { name: "What is a deep fake?" })).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "Undo" }));

  expect(screen.getByRole("button", { name: "What is a deep fake?" })).toBeDefined();
});
