"use client";

import Markdown from "react-markdown";
import { linkedNumber, linkNumbers, shortLabel } from "@/lib/citations";
import type { Source } from "@/lib/types";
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

/**
 * The text of an answer. A model can be tricked into writing a link or an image that sends
 * data away when it loads, so the page renders neither: only our own source numbers become
 * buttons, and every other link is shown as its plain text.
 */
export function Answer({
  text,
  sources,
  onRead,
}: {
  text: string;
  sources: Source[];
  onRead: (target: Target) => void;
}) {
  return (
    <div className="answer" dir="auto">
      <Markdown
        disallowedElements={["img"]}
        components={{
          a({ href, children }) {
            const number = linkedNumber(href);
            const source = sources.find((item) => item.number === number);
            return source ? <Citation source={source} onRead={onRead} /> : <>{children}</>;
          },
        }}
      >
        {linkNumbers(text, sources)}
      </Markdown>
    </div>
  );
}
