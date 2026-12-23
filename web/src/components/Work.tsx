"use client";

import { Check } from "lucide-react";
import { useLayoutEffect, useRef } from "react";
import { shortLabel } from "@/lib/citations";
import { STEP_ORDER, type Turn } from "@/lib/chat";
import { formatSeconds, formatUsd } from "@/lib/format";
import { land, leave, takeOff } from "@/lib/motion/flight";
import type { ModelOption, Source, Step, StepName } from "@/lib/types";
import { targetOf } from "./Answer";
import { Drop } from "./glass";
import type { Target } from "./Reader";

const NAMES: Record<StepName, { now: string; past: string }> = {
  guard: { now: "Checking the question", past: "Checked the question" },
  translate: { now: "Putting it in the words of the law", past: "Put it in the words of the law" },
  search: { now: "Searching the law", past: "Searched the law" },
  answer: { now: "Reading and writing", past: "Read and wrote the answer" },
};

const NAMES_SHOWN = 6;

/** What a finished step has to say in one line. The words of the law tell more than the question. */
function outcome({ name, details }: Step): string {
  return name === "translate" ? (details[1] ?? details[0] ?? "") : (details[0] ?? "");
}

const namesOf = (sources: Source[]) => [
  ...new Set(sources.map((source) => shortLabel(source.label))),
];

/** The steps while they happen, with the drop beside the one that runs. */
export function Progress({ turn }: { turn: Turn }) {
  const box = useRef<HTMLDivElement>(null);
  const running = turn.steps.find((step) => step.status === "running");
  const position = running ? STEP_ORDER.indexOf(running.name) : turn.steps.length;
  const found = namesOf(turn.sources);

  // The answer begins: the drop goes on to the line above it, and the list fades behind.
  useLayoutEffect(() => {
    const element = box.current;
    return () => {
      takeOff("drop", element?.querySelector(".seat"));
      leave(element);
    };
  }, []);

  return (
    <div className="progress" ref={box}>
      <p className="visually-hidden" role="status">
        {running ? NAMES[running.name].now : ""}
      </p>
      <div
        className="track"
        style={{ transform: `translateY(${Math.min(position, STEP_ORDER.length - 1) * 100}%)` }}
        aria-hidden
      >
        <span className="seat" key={position}>
          <Drop mood="work" />
        </span>
      </div>
      <ol aria-hidden>
        {STEP_ORDER.map((name) => {
          const step = turn.steps.find((item) => item.name === name);
          const isDone = step?.status === "done";
          return (
            <li key={name} className={step?.status ?? "waiting"}>
              <span className="dot">{isDone && <Check />}</span>
              <span className="step-name">{isDone ? NAMES[name].past : NAMES[name].now}</span>
              {isDone && <small>{outcome(step)}</small>}
              {step?.status === "running" && turn.tools.length > 0 && (
                <small key={turn.tools.length}>{turn.tools.at(-1)!.title}</small>
              )}
            </li>
          );
        })}
      </ol>
      {found.length > 0 && (
        <ul className="found" aria-hidden>
          {found.slice(0, NAMES_SHOWN).map((name) => (
            <li key={name}>{name}</li>
          ))}
          {found.length > NAMES_SHOWN && <li>and {found.length - NAMES_SHOWN} more</li>}
        </ul>
      )}
    </div>
  );
}

/** What the assistant does right now, by the name of its tool while it uses one. */
const activity = ({ tools }: Turn) =>
  tools.find((tool) => !tool.result && !tool.error)?.title ?? NAMES.answer.now;

/** One line above the answer while it is written; the summary of the steps takes its place. */
export function Writing({ turn }: { turn: Turn }) {
  const seat = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => land("drop", seat.current), []);
  return (
    <p className="writing" role="status">
      <span className="seat" ref={seat}>
        <Drop mood="work" />
      </span>
      {activity(turn)}
    </p>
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
