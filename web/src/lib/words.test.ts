import type { Element, Root } from "hast";
import { expect, test } from "vitest";
import { rehypeWords } from "./words";

const text = (value: string) => ({ type: "text" as const, value });
const element = (tagName: string, ...children: Element["children"]): Element => ({
  type: "element",
  tagName,
  properties: {},
  children,
});

function split(...children: Element["children"]) {
  const tree: Root = { type: "root", children: [element("p", ...children)] };
  rehypeWords()(tree);
  return (tree.children[0] as Element).children;
}

test("each word stands in its own element and the spaces stay", () => {
  const parts = split(text("Yes, a "), element("strong", text("chatbot")), text(" does."));

  expect(parts.map((part) => ("tagName" in part ? part.tagName : part.value))).toEqual([
    "span",
    " ",
    "span",
    " ",
    "strong",
    " ",
    "span",
  ]);
  expect((parts[4] as Element).children).toMatchObject([{ tagName: "span" }]);
});

test("the names of sources and code are left alone", () => {
  const link = element("a", text("1"));
  const code = element("code", text("a b"));

  expect(split(link, code)).toEqual([element("a", text("1")), element("code", text("a b"))]);
});
