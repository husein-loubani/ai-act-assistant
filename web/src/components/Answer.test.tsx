import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { Source } from "@/lib/types";
import { Answer } from "./Answer";

const source = {
  number: 1,
  label: "Article 50(1)",
  document: "ai_act",
  provision: "art_50",
  refs: ["ai_act/art_50.1"],
  rank: "law",
} as Source;

afterEach(cleanup);

test("a number becomes the name of its source and opens it", async () => {
  const onRead = vi.fn();
  render(<Answer text="Yes [1]." sources={[source]} onRead={onRead} />);
  await userEvent.click(screen.getByRole("button", { name: "Art. 50(1)" }));
  expect(onRead).toHaveBeenCalledWith({
    document: "ai_act",
    key: "art_50",
    refs: ["ai_act/art_50.1"],
  });
});

test("links, images and HTML of a tricked model never reach the page", () => {
  const text =
    "See [here](https://evil.example/?q=secret) ![x](https://evil.example/pixel) <img src=x> [9]";
  const { container } = render(<Answer text={text} sources={[source]} onRead={() => {}} />);
  expect(container.querySelector("a, img")).toBeNull();
  expect(container.textContent).toContain("See here");
});
