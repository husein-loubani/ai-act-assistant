import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { newConversation, newTurn } from "./chat";
import { ChatProvider, useChat } from "./ChatProvider";
import { save } from "./storage";

const DONE = { type: "done", text: "Yes.", cited: [], problems: [], notices: [] };
/** What the server answers to the next turns, and what it was sent. */
let answers: (() => Response)[];
let sent: { path: string; body: Record<string, string> }[];

const stream = (...events: object[]) => () =>
  new Response(events.map((event) => JSON.stringify(event) + "\n").join(""));
const gone = () => new Response('{"detail":"Gone."}', { status: 410 });

beforeEach(() => {
  sessionStorage.clear();
  localStorage.clear();
  sent = [];
  let count = 0;
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    sent.push({ path, body: JSON.parse((init.body as string) ?? "{}") });
    if (path === "/api/conversations") return Response.json({ id: `server-${++count}` });
    if (path.endsWith("/turns")) return answers.shift()!();
    return Response.json({ text: "described" });
  });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function Page() {
  const { current, ask, retry } = useChat();
  return (
    <>
      <button onClick={() => ask("Must it?", "m")}>Ask</button>
      {current.turns.map((turn) => (
        <p key={turn.id}>
          {turn.status}: {turn.text || turn.error}
          <button onClick={() => retry(turn)}>Again</button>
        </p>
      ))}
    </>
  );
}
const open = () =>
  render(
    <ChatProvider>
      <Page />
    </ChatProvider>,
  );
const turnsSent = () => sent.filter((item) => item.path.endsWith("/turns"));

test("a failed question is sent again under the same id", async () => {
  answers = [stream({ type: "failed", message: "Busy." }), stream(DONE)];
  open();
  await userEvent.click(screen.getByText("Ask"));
  await screen.findByText(/failed: Busy/);
  await userEvent.click(screen.getByText("Again"));
  await screen.findByText(/done: Yes/);
  expect(turnsSent()[0]!.body.turn_id).toBe(turnsSent()[1]!.body.turn_id);
});

test("a conversation the server forgot goes on in a new one with its description", async () => {
  const old = { ...newConversation(), serverId: "old", description: "A bank" };
  save({ conversations: [old], active: old.id, draft: "" });
  answers = [gone, stream(DONE)];
  open();
  await userEvent.click(screen.getByText("Ask"));
  await screen.findByText(/done: Yes/);
  expect(sent.map((item) => item.path)).toEqual([
    "/api/conversations/old/turns",
    "/api/conversations",
    "/api/conversations/server-1/description",
    "/api/conversations/server-1/turns",
  ]);
});

test("an answer that a reload interrupted is picked up again", async () => {
  const turn = newTurn("Must it?", "m");
  const old = { ...newConversation(), serverId: "old", turns: [turn] };
  save({ conversations: [old], active: old.id, draft: "" });
  answers = [stream(DONE)];
  open();
  await screen.findByText(/done: Yes/);
  await waitFor(() => expect(turnsSent()[0]!.body.turn_id).toBe(turn.id));
});
