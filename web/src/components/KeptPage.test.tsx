import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Kept, KeptAnswer } from "@/lib/types";
import { countCauses, KeptPage } from "./KeptPage";

const answer: KeptAnswer = {
  id: "a1",
  kept_at: "2026-12-23T12:00:00Z",
  note: "",
  cause: "",
  question: "What is a deep fake?",
  description: "",
  answer: "Synthetic media (Art. 3(60)).",
  model: "small",
  problems: [],
  searches: ["definition of deep fake"],
  tools: [],
  sources: [{ label: "Art. 3(60)", ref: "ai_act/art_3.60", cited: true }],
};
const causes = { search: "The search missed a provision.", wrong: "A statement is wrong." };
const calls: [string, RequestInit][] = [];
let fails = false;

beforeEach(() => {
  calls.length = 0;
  fails = false;
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    calls.push([`${init.method} ${path}`, init]);
    if (init.method === "GET") {
      return Response.json({ causes, max_note_chars: 1000, answers: [answer] } satisfies Kept);
    }
    if (fails) return Response.json({ detail: "The database is not running." }, { status: 503 });
    return new Response(null, { status: 204 });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a note and a cause are saved and counted", async () => {
  render(<KeptPage />);
  await userEvent.type(await screen.findByLabelText("What went wrong"), "Too short");
  await userEvent.selectOptions(screen.getByLabelText("Cause"), "wrong");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  const [path, init] = calls.at(-1)!;
  expect(path).toBe("PUT /api/kept/a1");
  expect(JSON.parse(init.body as string)).toEqual({ note: "Too short", cause: "wrong" });
  expect(await screen.findByText("Saved")).toBeDefined();
  expect(screen.getByText("1").parentElement!.textContent).toBe("1 A statement is wrong.");
});

test("a note that could not be saved stays in its field", async () => {
  render(<KeptPage />);
  fails = true;
  const field = await screen.findByLabelText<HTMLTextAreaElement>("What went wrong");
  await userEvent.type(field, "Too short");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect((await screen.findByRole("alert")).textContent).toContain("not running");
  expect(field.value).toBe("Too short");
});

test("a deleted answer leaves the page", async () => {
  render(<KeptPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Delete" }));

  expect(calls.at(-1)![0]).toBe("DELETE /api/kept/a1");
  expect(await screen.findByText(/Nothing is kept/)).toBeDefined();
});

test("the most common cause comes first", () => {
  const answers = ["search", "wrong", "wrong", ""].map((cause) => ({ ...answer, cause }));

  expect(countCauses(answers, causes)[0]).toEqual({ name: "A statement is wrong.", count: 2 });
});
