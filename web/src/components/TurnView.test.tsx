import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ChatProvider, useChat } from "@/lib/ChatProvider";
import { newConversation, newTurn } from "@/lib/chat";
import type { Done } from "@/lib/types";
import { TurnView } from "./TurnView";

const turn = {
  ...newTurn("What is a deep fake?", "small"),
  id: "t1",
  status: "done" as const,
  text: "Synthetic media.",
  done: { cited: [], problems: [], notices: [], model: "small", cost_usd: 0, seconds: 1, input_tokens: 1, cached_tokens: 0, output_tokens: 1 } as unknown as Done,
};
const talk = { ...newConversation(1), serverId: "s1", turns: [turn] };
let calls: string[] = [];
let status = 204;

function Page() {
  return useChat().current.turns.map((item) => (
    <TurnView key={item.id} turn={item} models={[]} onRead={() => {}} />
  ));
}

beforeEach(() => {
  calls = [];
  status = 204;
  const saved = { conversations: [talk], active: talk.id, draft: "" };
  sessionStorage.setItem("ai-act-conversations", JSON.stringify(saved));
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    calls.push(`${init.method} ${path} ${init.body}`);
    return new Response(null, { status: path.endsWith("/keep") ? status : 204 });
  });
  render(
    <ChatProvider>
      <Page />
    </ChatProvider>,
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("an answer is stored only after the user chose to keep it", async () => {
  expect(screen.queryByRole("button", { name: "Keep this answer" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Not helpful" }));
  await userEvent.type(screen.getByLabelText("What is wrong with this answer?"), "No source");
  expect(calls.some((call) => call.includes("/keep"))).toBe(false);

  await userEvent.click(screen.getByRole("button", { name: "Keep this answer" }));

  expect(calls.at(-1)).toBe('POST /api/conversations/s1/turns/t1/keep {"note":"No source"}');
  expect((await screen.findByText(/^Kept/)).textContent).toContain("all kept answers");
});

test("when the server has forgotten the answer, the note stays and the reason is shown", async () => {
  status = 410;
  await userEvent.click(screen.getByRole("button", { name: "Not helpful" }));
  await userEvent.type(screen.getByLabelText("What is wrong with this answer?"), "No source");
  await userEvent.click(screen.getByRole("button", { name: "Keep this answer" }));

  expect((await screen.findByRole("alert")).textContent).toContain("no longer has this answer");
  expect(screen.getByLabelText<HTMLTextAreaElement>(/What is wrong/).value).toBe("No source");
});
