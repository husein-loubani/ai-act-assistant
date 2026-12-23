"use client";

import { ChevronLeft, ChevronRight, ExternalLink, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { isCited } from "@/lib/citations";
import type { ProvisionText } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import { useGlass } from "./glass";
import { Problem, Skeleton } from "./ui";

/** A provision to open, and the parts of it that were cited. */
export interface Target {
  document: string;
  key: string;
  refs: string[];
}

function Lines({ text, refs }: { text: ProvisionText; refs: string[] }) {
  const first = text.lines.findIndex((line) => isCited(line.ref, refs));
  const cited = useRef<HTMLDivElement>(null);
  useEffect(() => {
    cited.current?.scrollIntoView({ block: "center" });
  }, [text.key, refs]);
  return text.lines.map((line, index) => {
    const Tag = line.heading ? "h3" : "p";
    const marks = [isCited(line.ref, refs) && "cited", line.amended && "amended"];
    return (
      <div
        key={index}
        ref={index === first ? cited : undefined}
        className={["line", ...marks.filter(Boolean)].join(" ")}
        style={{ "--depth": line.depth } as React.CSSProperties}
      >
        {line.label && <span className="number">{line.label}</span>}
        <Tag>
          {line.text}
          {line.amended && <span className="visually-hidden"> (changed in July 2026)</span>}
        </Tag>
      </div>
    );
  });
}

/** One article, annex or paragraph as it stands in the source, with the cited part marked. */
export function Reader({
  target,
  onRead,
  onClose,
}: {
  target: Target;
  onRead: (target: Target) => void;
  /** Given where the law stands beside something else; adds a bar that stays in view. */
  onClose?: () => void;
}) {
  const path = `/documents/${target.document}/${target.key}`;
  const { data, error, retry } = useLoaded<ProvisionText>(path);
  const heading = useRef<HTMLHeadingElement>(null);
  const bar = useGlass<HTMLDivElement>();
  useEffect(() => {
    if (data) heading.current?.focus({ preventScroll: true });
  }, [data]);

  const go = (key: string) => onRead({ document: target.document, key, refs: [] });
  const provision = data && (
    <div className="provision" key={path}>
      <header>
        <p className="place">{[data.document_title, ...data.division].join(", ")}</p>
        <h2 ref={heading} tabIndex={-1}>
          {data.name}
          {data.title && <span>{data.title}</span>}
        </h2>
        {data.rank !== "law" && <p className="rank">This is a {data.rank}, not the law itself.</p>}
        {data.applies.length > 0 && <p>Applies from {data.applies.join(" and ")}</p>}
        {data.lines.some((line) => line.amended) && (
          <p className="amended-key">Marked in the margin: changed or added in July 2026</p>
        )}
      </header>
      <div className="law-text">
        <Lines text={data} refs={target.refs} />
      </div>
      <footer>
        <button
          type="button"
          className="quiet"
          disabled={!data.previous}
          onClick={() => go(data.previous!)}
        >
          <ChevronLeft aria-hidden /> Previous
        </button>
        <a href={data.url} target="_blank" rel="noreferrer">
          Official source <ExternalLink aria-hidden />
        </a>
        <button type="button" className="quiet" disabled={!data.next} onClick={() => go(data.next!)}>
          Next <ChevronRight aria-hidden />
        </button>
      </footer>
    </div>
  );
  return (
    <article className="reader">
      {onClose && (
        <div className="reader-bar glass" ref={bar}>
          <p>{data?.name}</p>
          <button type="button" className="quiet" onClick={onClose}>
            <X aria-hidden /> Close
          </button>
        </div>
      )}
      {error && <Problem message={error} onRetry={retry} />}
      {!data && !error && <Skeleton lines={10} />}
      {provision}
    </article>
  );
}
