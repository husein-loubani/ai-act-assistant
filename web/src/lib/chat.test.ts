import { expect, test } from "vitest";
import { applyEvent, newTurn, started, type Turn } from "./chat";
import type { TurnEvent } from "./types";

const step = (status: "running" | "done"): TurnEvent => ({
  type: "step",
  name: "search",
  status,
  details: [],
  seconds: null,
});
const play = (turn: Turn, ...events: TurnEvent[]) => events.reduce(applyEvent, turn);

test("a finished step replaces its running one", () => {
  const turn = play(newTurn("Q?", "m"), step("running"), step("done"));
  expect(turn.steps.map((item) => item.status)).toEqual(["done"]);
});

test("text written before the answer began is dropped", () => {
  const turn = play(
    newTurn("Q?", "m"),
    { type: "text", text: "Let me look." },
    { type: "answer_started" },
    { type: "text", text: "Yes" },
    { type: "text", text: ", it does." },
  );
  expect(turn.text).toBe("Yes, it does.");
});

test("a repeated question starts empty under the same id", () => {
  const failed = play(newTurn("Q?", "m"), { type: "text", text: "Half" }, { type: "failed", message: "x" });
  expect(failed.status).toBe("failed");
  expect(started(failed)).toMatchObject({ id: failed.id, status: "running", text: "" });
  expect(started(failed).error).toBeUndefined();
});
