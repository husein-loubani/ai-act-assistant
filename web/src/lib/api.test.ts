import { afterEach, expect, test, vi } from "vitest";
import { ApiError, OFFLINE, readTurn, request } from "./api";
import type { TurnEvent } from "./types";

const body = { turn_id: "t", question: "Q?", model: "m" };

function answer(chunks: string[]) {
  const stream = new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(new TextEncoder().encode(chunk)));
      controller.close();
    },
  });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(stream)));
}

afterEach(() => vi.unstubAllGlobals());

test("events are read even when a chunk ends in the middle of a line", async () => {
  answer(['{"type":"text","te', 'xt":"Yes"}\n{"type":"failed","message":"x"}']);
  const events: TurnEvent[] = [];
  await readTurn("c", body, (event) => events.push(event));
  expect(events.map((event) => event.type)).toEqual(["text", "failed"]);
});

test("a stream that stops before the end is a lost connection", async () => {
  answer(['{"type":"text","text":"Yes"}\n']);
  await expect(readTurn("c", body, () => {})).rejects.toThrow(OFFLINE);
});

test("the reason of a refused request reaches the page", async () => {
  const gone = new Response('{"detail":"Gone."}', { status: 410 });
  vi.stubGlobal("fetch", vi.fn(async () => gone));
  await expect(request("/x")).rejects.toEqual(new ApiError("Gone.", "gone"));
  await request("/x").catch((error) => expect(error.kind).toBe("gone"));
});
