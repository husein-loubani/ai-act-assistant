"use client";

import { formatDay } from "@/lib/format";
import type { Stage } from "@/lib/types";
import { useLoaded } from "@/lib/useLoaded";
import type { Target } from "./Reader";
import { Problem, Skeleton } from "./ui";

/** The law begins in stages. This is what a visitor sees before the first question. */
export function Stages({ onRead }: { onRead: (target: Target) => void }) {
  const { data, error, retry } = useLoaded<Stage[]>("/stages");
  const next = data?.findIndex((stage) => !stage.has_begun) ?? -1;
  return (
    <section className="stages" aria-labelledby="stages-title">
      <h2 id="stages-title">The AI Act begins in stages</h2>
      {error && <Problem message={error} onRetry={retry} />}
      {!data && !error && <Skeleton lines={6} />}
      <ol>
        {data?.map((stage, index) => (
          <li key={stage.day} className={stage.has_begun ? "begun" : undefined}>
            {index === next && <p className="today">Today</p>}
            <button
              type="button"
              onClick={() => onRead({ document: stage.document, key: stage.provision, refs: [] })}
            >
              <time dateTime={stage.day}>{formatDay(stage.day)}</time>
              <span>{stage.title}</span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}
