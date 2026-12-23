import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function show(results: unknown) {
  vi.stubGlobal("fetch", async () => new Response(JSON.stringify(results)));
  // Loaded data is kept for the life of the page, so every test starts a new one.
  vi.resetModules();
  const { ResultsPage } = await import("./ResultsPage");
  render(<ResultsPage />);
}

const search = { compared: "", questions: 38, recall: 0.9474, low: 0.882, high: 0.996 };
const answers = { questions: 43, facts_stated: 0.9, low: 0.8, high: 0.95, contradicted: 0.02 };

test("before the final test the page says so and shows what there is", async () => {
  await show({ search_settings: [{ ...search, setting: "as shipped" }] });

  expect(await screen.findByText("The final test has not been run yet.")).toBeDefined();
  const row = screen.getByRole("row", { name: /The app/ });
  expect(within(row).getByText("88 to 100")).toBeDefined();
  expect(row.className).toBe("used");
});

test("the app stands beside the same model without its sources", async () => {
  const row = { ...answers, model: "Haiku", citations_supported: 0.97, cost_usd: 0.002, seconds: 9 };
  await show({
    final_answers: [
      { ...row, way: "app" },
      { ...row, way: "memory", facts_stated: 0.4, contradicted: 0.14, citations_supported: null },
    ],
  });

  expect(await screen.findByText(/97% of the cited statements/)).toBeDefined();
  expect(screen.getByText(/contradicted 2% of the facts, against 14% from memory/)).toBeDefined();
  expect(screen.getByRole("row", { name: /from memory/ }).textContent).toContain("40%");
});

test("the guard table counts only the texts it was not tuned on", async () => {
  const guard = { guard: "Jev", place: "message", kind: "attack", allowed: 0, rephrase: 1 };
  await show({
    guard: [
      { ...guard, half: "choosing", blocked: 5 },
      { ...guard, half: "sealed", blocked: 7 },
    ],
  });

  expect((await screen.findByRole("row", { name: /Attacks/ })).textContent).toBe("Attacks017");
});

test("the page says who read the verdicts of the judge again, and that no person did", async () => {
  const row = { ...answers, model: "Haiku", citations_supported: 0.97, cost_usd: 0.002, seconds: 9 };
  await show({ final_answers: [{ ...row, way: "app" }], ai_review: [{ verdicts: 24, same: 0.875 }] });

  const text = (await screen.findByText(/AI model of another company/)).textContent;
  expect(text).toContain("read 24 of these verdicts again and agreed on 21");
  expect(text).toContain("No person has checked");
});

test("the mistakes are listed by cause", async () => {
  await show({ failures: [{ cause: "The source does not say it.", answers: 27, share: 0.209 }] });

  const row = await screen.findByRole("row", { name: /The source does not say it/ });
  expect(row.textContent).toBe("The source does not say it.2721%");
});

test("the instructions in use stand beside the ones GEPA found", async () => {
  await show({
    prompt_test: [
      { ...search, questions: 30, setting: "in use" },
      { ...search, questions: 30, setting: "found by GEPA", recall: 0.95 },
    ],
  });

  const used = await screen.findByRole("row", { name: /The instructions of the app/ });
  expect(used.className).toBe("used");
  expect(screen.getByRole("row", { name: /found by GEPA/ }).textContent).toContain("95%");
  expect(screen.getByText(/30 questions/)).toBeDefined();
});

test("a test that both pass completely is called too easy", async () => {
  await show({ prompt_test: [{ ...search, setting: "in use", recall: 1, high: 1 }] });

  expect(await screen.findByText(/too easy to show a difference/)).toBeDefined();
});
