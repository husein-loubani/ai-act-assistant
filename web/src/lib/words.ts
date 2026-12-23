/** Puts each word of an answer in its own element, so that it can fade in when it arrives. */

import type { Element, ElementContent, Root } from "hast";

const WHOLE = new Set(["a", "code"]);

const toWords = (value: string): ElementContent[] =>
  value
    .split(/(\s+)/)
    .filter(Boolean)
    .map((part) =>
      part.trim()
        ? {
            type: "element",
            tagName: "span",
            properties: { className: ["word"] },
            children: [{ type: "text", value: part }],
          }
        : { type: "text", value: part },
    );

function split(node: Root | Element) {
  const children: ElementContent[] = [];
  for (const child of node.children as ElementContent[]) {
    if (child.type === "text" && node.type === "element") {
      children.push(...toWords(child.value));
      continue;
    }
    if (child.type === "element" && !WHOLE.has(child.tagName)) split(child);
    children.push(child);
  }
  node.children = children;
}

export const rehypeWords = () => (tree: Root) => split(tree);
