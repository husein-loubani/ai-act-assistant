"use client";

import { Check } from "lucide-react";
import { shortLabel } from "@/lib/citations";
import { STEP_ORDER, type Turn } from "@/lib/chat";
import { formatSeconds, formatUsd } from "@/lib/format";
import type { ModelOption, StepName } from "@/lib/types";
import { targetOf } from "./Answer";
import type { Target } from "./Reader";

const NAMES: Record<StepName, { now: string; past: string }> = {
  guard: { now: "Checking the question", past: "Checked the question" },
  translate: { now: "Putting it in the words of the law", past: "Put it in the words of the law" },
  search: { now: "Searching the law", past: "Searched the law" },
  answer: { now: "Reading and writing", past: "Read and wrote the answer" },
};

/** The steps while they happen. */
export function Progress({ turn }: { turn: Turn }) {
  const running = turn.steps.find((step) => step.status === "running");
  return (
    <div className="progress">
      <p className="visually-hidden" role="status">
        {running ? NAMES[running.name].now : ""}
      </p>
      <ol aria-hidden>
        {STEP_ORDER.map((name) => {
          const step = turn.steps.find((item) => item.name === name);
          return (
            <li key={name} className={step?.status ?? "waiting"}>
              <span className="dot">{step?.status === "done" && <Check />}</span>
              {step?.status === "done" ? NAMES[name].past : NAMES[name].now}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

/** The same steps afterward, with what each of them did, took and cost. */
export function HowItWasMade({
  turn,
  models,
  onRead,
}: {
  turn: Turn;
  models: ModelOption[];
  onRead: (target: Target) => void;
}) {
  const { done } = turn;
  if (!done) return null;
  const cited = new Set(done.cited);
  const model = models.find((item) => item.id === done.model)?.name ?? done.model;
  return (
    <details className="made">
      <summary>
        How this answer was made
        <span>
          {formatSeconds(done.seconds)}, {formatUsd(done.cost_usd)}
        </span>
      </summary>
      <ol className="made-steps">
        {turn.steps.map((step) => (
          <li key={step.name}>
            <p>
              {NAMES[step.name].past}
              {step.seconds !== null && <span>{formatSeconds(step.seconds)}</span>}
            </p>
            {step.details.length > 0 && (
              <ul>
                {step.details.map((detail) => (
                  <li key={detail}>{detail}</li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ol>
      {turn.sources.length > 0 && (
        <div className="scroll">
          <table>
            <caption>What the assistant had in front of it</caption>
            <thead>
              <tr>
                <th scope="col">Source</th>
                <th scope="col">Found by</th>
                <th scope="col">Used</th>
              </tr>
            </thead>
            <tbody>
              {turn.sources.map((source) => (
                <tr key={source.number}>
                  <td>
                    <button type="button" className="link" onClick={() => onRead(targetOf(source))}>
                      {shortLabel(source.label)}
                    </button>
                  </td>
                  <td>{source.found_by.join(", ")}</td>
                  <td>{cited.has(source.number) ? "cited" : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="tokens">
        {model} read {done.input_tokens.toLocaleString("en-US")} tokens
        {done.cached_tokens > 0 && ` (${done.cached_tokens.toLocaleString("en-US")} from the cache)`}{" "}
        and wrote {done.output_tokens.toLocaleString("en-US")}.
      </p>
    </details>
  );
}
