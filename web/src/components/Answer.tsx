"use client";

import { useMemo } from "react";
import Markdown, { type Components } from "react-markdown";
import { linkedNumber, linkNumbers, shortLabel } from "@/lib/citations";
import type { Source } from "@/lib/types";
import { rehypeWords } from "@/lib/words";
import type { Target } from "./Reader";

export const targetOf = (source: Source): Target => ({
  document: source.document,
  key: source.provision,
  refs: source.refs,
});

/** The name of a source, which opens it: filled for the law, outlined for a guideline. */
export function Citation({
  source,
  onRead,
}: {
  source: Source;
  onRead: (target: Target) => void;
}) {
  return (
    <button
      type="button"
      className={source.rank === "law" ? "cite" : "cite guideline"}
      title={source.heading}
      onClick={() => onRead(targetOf(source))}
    >
      {shortLabel(source.label)}
    </button>
  );
}

const ARRIVING = [rehypeWords];
const NONE: [] = [];
const HALF_A_NUMBER = /\[\d*$/;

/**
 * The text of an answer. A model can be tricked into writing a link or an image that sends
 * data away when it loads, so the page renders neither: only our own source numbers become
 * buttons, and every other link is shown as its plain text.
 */
export function Answer({
  text,
  sources,
  onRead,
  isArriving = false,
}: {
  text: string;
  sources: Source[];
  onRead: (target: Target) => void;
  /** The text still grows, so each new word fades in. */
  isArriving?: boolean;
}) {
  // The same component as long as the sources are the same. A new one would replace the buttons
  // with each render, and the page of the law could not go back to the one it came from.
  const components = useMemo<Components>(
    () => ({
      a({ href, children }) {
        const number = linkedNumber(href);
        const source = sources.find((item) => item.number === number);
        return source ? <Citation source={source} onRead={onRead} /> : <>{children}</>;
      },
    }),
    [sources, onRead],
  );
  return (
    <div className="answer" dir="auto">
      <Markdown
        rehypePlugins={isArriving ? ARRIVING : NONE}
        disallowedElements={["img"]}
        components={components}
      >
        {linkNumbers(isArriving ? text.replace(HALF_A_NUMBER, "") : text, sources)}
      </Markdown>
    </div>
  );
}
