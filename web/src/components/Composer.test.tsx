import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ChatProvider } from "@/lib/ChatProvider";
import type { Options } from "@/lib/types";
import { Composer } from "./Composer";

const options = {
  models: [{ id: "small", name: "Small" }],
  default_model: "small",
  max_question_chars: 20,
  max_description_chars: 100,
} as Options;

type Answer = (path: string, method: string) => [status: number, body: unknown];
let answer: Answer;
const calls: string[] = [];

beforeEach(() => {
  calls.length = 0;
  sessionStorage.clear();
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    calls.push(`${init.method} ${path}`);
    const [status, body] = answer(path, init.method!);
    return new Response(JSON.stringify(body), { status });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function show() {
  render(
    <ChatProvider>
      <Composer options={options} field={createRef()} />
    </ChatProvider>,
  );
}

const open = () => userEvent.click(screen.getByRole("button", { name: "Describe your system" }));
const system = () => screen.getByLabelText<HTMLTextAreaElement>("Your AI system");

test("closing the panel does not lose what was typed about the system", async () => {
  show();
  await open();
  await userEvent.type(system(), "A tool that scores loans");
  await userEvent.keyboard("{Escape}");
  await open();

  expect(system().value).toBe("A tool that scores loans");
});

test("a description that could not be saved stays in the field", async () => {
  answer = () => [500, "down"];
  show();
  await open();
  await userEvent.type(system(), "A chatbot");
  await userEvent.click(screen.getByRole("button", { name: "Save description" }));

  expect(await screen.findByRole("alert")).toBeDefined();
  expect(system().value).toBe("A chatbot");
});

test("a server that forgot the conversation gets a new one and the description", async () => {
  let made = 0;
  answer = (path) => {
    if (path === "/api/conversations") return [200, { id: `c${++made}` }];
    if (path.includes("/c1/")) return [410, { detail: "gone" }];
    return [200, { text: "A chatbot" }];
  };
  show();
  await open();
  await userEvent.type(system(), "A chatbot");
  await userEvent.click(screen.getByRole("button", { name: "Save description" }));

  expect(await screen.findByRole("button", { name: "System described" })).toBeDefined();
  expect(calls.at(-1)).toBe("PUT /api/conversations/c2/description");
});

test("a question that is too long stays, and cannot be sent", async () => {
  show();
  await userEvent.type(screen.getByLabelText(/Your question/), "x".repeat(23));

  expect(screen.getByRole("alert").textContent).toBe("3 characters too long");
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Ask" }).disabled).toBe(true);
});
